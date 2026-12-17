import difflib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, StateGraph

TEST_TIMEOUT = 60


class State(TypedDict, total=False):
    name: str
    source: str
    requirements: list
    candidate: str
    feedback: str
    tries: int
    passed: bool
    runtime_before: float
    runtime_after: float


def _copy_samples(samples_dir, tmp, name, code):
    shutil.copytree(samples_dir, tmp, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    (Path(tmp) / f"{name}.py").write_text(code)


def run_tests(samples_dir, name, code):
    """Write `code` over the module in a temp copy and run its tests. Returns (ok, output)."""
    with tempfile.TemporaryDirectory() as tmp:
        _copy_samples(samples_dir, tmp, name, code)
        try:
            out = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-x", f"test_{name}.py"],
                cwd=tmp, capture_output=True, text=True, timeout=TEST_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            return False, "Tests timed out."
        return out.returncode == 0, out.stdout + out.stderr


def measure_runtime(samples_dir, name, code):
    """Best of three runs of the module's benchmark(), in seconds."""
    script = (
        "import time, importlib\n"
        f"m = importlib.import_module({name!r})\n"
        "best = 1e9\n"
        "for _ in range(3):\n"
        "    t = time.perf_counter(); m.benchmark(); best = min(best, time.perf_counter() - t)\n"
        "print(best)\n"
    )
    with tempfile.TemporaryDirectory() as tmp:
        _copy_samples(samples_dir, tmp, name, code)
        out = subprocess.run([sys.executable, "-c", script], cwd=tmp, capture_output=True,
                             text=True, timeout=TEST_TIMEOUT)
        if out.returncode != 0:
            raise RuntimeError(out.stderr[-500:])
        return float(out.stdout.strip().splitlines()[-1])


def extract_code(text):
    match = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
    return (match.group(1) if match else text).strip() + "\n"


def parse_requirements(text):
    fallback = [{"id": "REQ-1", "issue": "General modernization and performance review"}]
    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        return fallback
    try:
        items = json.loads(match.group(0))
        return [{"id": f"REQ-{i}", "issue": str(x.get("issue", x) if isinstance(x, dict) else x)}
                for i, x in enumerate(items, 1)] or fallback
    except (json.JSONDecodeError, AttributeError):
        return fallback


def build_graph(llm, samples_dir, use_analysis=True, max_tries=2):
    def analyze(state):
        prompt = (
            "You review legacy Python code. List up to 4 concrete modernization or performance "
            'issues as a JSON array like [{"issue": "..."}]. Return JSON only.\n\n'
            f"File: {state['name']}.py\n```python\n{state['source']}\n```"
        )
        return {"requirements": parse_requirements(llm.invoke(prompt).content)}

    def refactor(state):
        reqs = "\n".join(f"{r['id']}: {r['issue']}" for r in state.get("requirements", [])) or "None given."
        feedback = state.get("feedback", "")
        prompt = (
            "Refactor this Python file to address the requirements. Keep every public function name, "
            "signature and behavior identical. Do not add dependencies. Return the complete file in "
            "one ```python block.\n\n"
            f"File: {state['name']}.py\nRequirements:\n{reqs}\n"
            + (f"\nYour previous attempt failed these tests:\n{feedback}\n" if feedback else "")
            + f"\n```python\n{state['source']}\n```"
        )
        return {"candidate": extract_code(llm.invoke(prompt).content), "tries": state.get("tries", 0) + 1}

    def verify(state):
        ok, output = run_tests(samples_dir, state["name"], state["candidate"])
        if not ok:
            return {"passed": False, "feedback": output[-1500:]}
        return {"passed": True, "feedback": "",
                "runtime_after": measure_runtime(samples_dir, state["name"], state["candidate"])}

    def route(state):
        return END if state["passed"] or state["tries"] >= max_tries else "refactor"

    graph = StateGraph(State)
    graph.add_node("refactor", refactor)
    graph.add_node("verify", verify)
    graph.add_edge("refactor", "verify")
    graph.add_conditional_edges("verify", route, {END: END, "refactor": "refactor"})
    if use_analysis:
        graph.add_node("analyze", analyze)
        graph.add_edge("analyze", "refactor")
        graph.set_entry_point("analyze")
    else:
        graph.set_entry_point("refactor")
    return graph.compile()


def process(graph, samples_dir, name):
    source = (Path(samples_dir) / f"{name}.py").read_text()
    state = graph.invoke({
        "name": name, "source": source, "tries": 0,
        "runtime_before": measure_runtime(samples_dir, name, source),
    })
    state["diff"] = "".join(difflib.unified_diff(
        source.splitlines(True), state.get("candidate", "").splitlines(True), "before", "after"))
    return state


def make_report(mode, results):
    done = [r for r in results if r["passed"]]
    speedups = [r["runtime_before"] / r["runtime_after"] for r in done if r["runtime_after"] > 0]
    lines = [f"# Results ({mode})", "",
             f"Tests still passing after refactor: {len(done)} of {len(results)} files",
             f"Average speedup on passing files: {sum(speedups) / len(speedups):.1f}x" if speedups
             else "Average speedup: n/a", "",
             "| File | Passed | Tries | Before (s) | After (s) |", "|---|---|---|---|---|"]
    for r in results:
        after = f"{r['runtime_after']:.4f}" if r["passed"] else "-"
        lines.append(f"| {r['name']}.py | {'yes' if r['passed'] else 'no'} | {r['tries']} | "
                     f"{r['runtime_before']:.4f} | {after} |")
    for r in results:
        lines += ["", f"## {r['name']}.py", ""]
        lines += [f"- {q['id']}: {q['issue']}" for q in r.get("requirements", [])] or ["- (no analysis step)"]
        lines += ["", "```diff", r["diff"] or "(no changes)", "```"]
    return "\n".join(lines) + "\n"

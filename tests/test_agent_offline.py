"""Tests the graph logic with a scripted fake LLM, so no API key is needed."""
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agent import build_graph, process  # noqa: E402

SAMPLES = str(ROOT / "samples")

GOOD = {
    "dedupe": (
        "from collections import Counter\n\n"
        "def find_duplicates(items):\n"
        "    return sorted(k for k, v in Counter(items).items() if v > 1)\n\n"
        "def benchmark():\n"
        "    data = [i % 1000 for i in range(2000)]\n"
        "    return find_duplicates(data)\n"
    ),
    "stats_legacy": (
        "import random\n\n"
        "def mean(values):\n    return sum(values) / len(values)\n\n"
        "def median(values):\n"
        "    data = sorted(values)\n    mid = len(data) // 2\n"
        "    return data[mid] if len(data) % 2 else (data[mid - 1] + data[mid]) / 2\n\n"
        "def stdev(values):\n"
        "    m = mean(values)\n    return (sum((v - m) ** 2 for v in values) / len(values)) ** 0.5\n\n"
        "def benchmark():\n"
        "    rnd = random.Random(1)\n    data = [rnd.random() for _ in range(2000)]\n"
        "    return mean(data), median(data), stdev(data)\n"
    ),
}


class FakeLLM:
    """Returns broken code on the first refactor call for `dedupe`, then the good version."""

    def __init__(self):
        self.refactor_calls = {}

    def invoke(self, prompt):
        if "Return JSON only" in prompt:
            return SimpleNamespace(content='[{"issue": "Nested loops are slow"}]')
        name = re.search(r"File: (\w+)\.py", prompt).group(1)
        n = self.refactor_calls[name] = self.refactor_calls.get(name, 0) + 1
        if name == "dedupe" and n == 1:
            code = "def find_duplicates(items):\n    return []\n\ndef benchmark():\n    return []\n"
        else:
            code = GOOD[name]
        return SimpleNamespace(content=f"```python\n{code}```")


def test_retry_then_pass_and_faster():
    graph = build_graph(FakeLLM(), SAMPLES, use_analysis=True, max_tries=2)
    result = process(graph, SAMPLES, "dedupe")
    assert result["tries"] == 2
    assert result["passed"] is True
    assert result["runtime_after"] < result["runtime_before"]
    assert result["requirements"][0]["id"] == "REQ-1"


def test_baseline_has_no_retry():
    graph = build_graph(FakeLLM(), SAMPLES, use_analysis=False, max_tries=1)
    result = process(graph, SAMPLES, "dedupe")
    assert result["tries"] == 1
    assert result["passed"] is False


def test_stats_refactor_passes():
    graph = build_graph(FakeLLM(), SAMPLES, use_analysis=True, max_tries=2)
    result = process(graph, SAMPLES, "stats_legacy")
    assert result["passed"] is True
    assert result["runtime_after"] < result["runtime_before"]

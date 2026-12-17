import argparse
import json
import os
from pathlib import Path

from agent import build_graph, make_report, process


def get_llm(model):
    from langchain_groq import ChatGroq  # needs GROQ_API_KEY in the environment

    return ChatGroq(model=model, temperature=0)


def main():
    ap = argparse.ArgumentParser(description="Code modernization agent")
    ap.add_argument("--samples", default="samples")
    ap.add_argument("--model", default=os.getenv("MODEL", "llama-3.3-70b-versatile"))
    ap.add_argument("--baseline", action="store_true",
                    help="single LLM call per file: no analysis step, no retry")
    args = ap.parse_args()

    mode = "baseline" if args.baseline else "agent"
    graph = build_graph(get_llm(args.model), args.samples,
                        use_analysis=not args.baseline, max_tries=1 if args.baseline else 2)
    names = sorted(p.stem for p in Path(args.samples).glob("*.py") if not p.name.startswith("test_"))
    results = []
    for name in names:
        print(f"[{mode}] {name} ...", flush=True)
        results.append(process(graph, args.samples, name))
    Path(f"report_{mode}.md").write_text(make_report(mode, results))
    Path(f"results_{mode}.json").write_text(json.dumps(
        [{k: v for k, v in r.items() if k not in ("source", "candidate", "diff")} for r in results], indent=2))
    print(f"Wrote report_{mode}.md")


if __name__ == "__main__":
    main()

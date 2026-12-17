# Code modernization agent

A small project to try an agent workflow on legacy code. It takes an old Python file, asks an LLM what's wrong with it, asks the LLM to rewrite it, and keeps the rewrite only if the file's existing tests still pass. If the tests fail, the error goes back to the model for one more try.

Built with LangGraph and Groq (I used `openai/gpt-oss-120b`).

## How it works

For each file:

1. The model lists up to four problems (REQ-1, REQ-2, ...).
2. The model rewrites the file.
3. I run the file's pytest tests on the new version. If they pass, I time a small `benchmark()` function before and after. If they fail, the output goes back to step 2.

`python run.py --baseline` skips step 1 and the retry. It's a single model call per file, so I could compare against the full agent.

## Samples

Three small files in `samples/`, each with tests: a duplicate finder with nested loops, a report formatter with old string concatenation, and a stats module with a bubble sort.

## Results

Both modes passed all three files on the first try, so the retry never ran. Times are the best of three runs, in seconds.

| File | Agent before | Agent after | Baseline before | Baseline after |
|---|---|---|---|---|
| dedupe.py | 0.0809 | 0.0002 | 0.1456 | 0.0002 |
| report_fmt.py | 0.5972 | 0.0442 | 0.6997 | 0.0305 |
| stats_legacy.py | 0.1655 | 0.0014 | 0.2126 | 0.0007 |

The "before" times differ between runs because my machine was busy differently each time. Two of the "after" times are under a millisecond, so the speedup ratios are rough. Treat them as "much faster", not as exact numbers.

## Run it

```
pip install -r requirements.txt
```

Set `GROQ_API_KEY` in your environment, then:

```
python run.py
python run.py --baseline
```

Groq retires models now and then. If it rejects the model name, pick another with `--model`.

The tests in `tests/` use a fake model, so they run without a key: `pytest tests`.

## Safety

The agent runs whatever code the model writes. There's a Dockerfile for running it in a container. I ran it directly on my laptop, which is fine for three small files but not something I'd do with real code.

## What's missing

- Only three samples, and only Python.
- The existing tests decide what counts as correct, so weak tests could let a bad rewrite through.
- The retry was never needed in my real runs, so I only tested it with the fake model.
"""Measure reference-finding selection on the actual CPU runtime, in batches of one and two."""

import json
import math
import os
import platform
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from reporting_system_inference.runtime import InvalidSelection, select

# The three approved H1 report findings are kept in source order. Each case rotates that order.
QUESTIONS = [
    ("How much did net revenue change?", 0),
    ("Which product made the largest contribution to the change in sales?", 1),
    ("Do the sources establish an operational cause?", 2),
    ("What was the warehouse street address?", None),
]


def read_rss(pid):
    status = Path(f"/proc/{pid}/status").read_text()
    return int(next(line.split()[1] for line in status.splitlines() if line.startswith("VmRSS:"))) / 1024


def evaluate(base, findings, concurrency, pid):
    samples = [read_rss(pid)]
    stop = threading.Event()

    def sample():
        while not stop.wait(0.05):
            samples.append(read_rss(pid))

    def invoke(case):
        question, gold, rotation = case
        options = findings[rotation:] + findings[:rotation]
        expected = 0 if gold is None else options.index(findings[gold]) + 1
        start = time.monotonic()
        try:
            actual = select(base, question, options)["index"]
        except InvalidSelection:
            actual = None
        return {
            "question": question,
            "rotation": rotation,
            "expected": expected,
            "actual": actual,
            "latency_seconds": round(time.monotonic() - start, 3),
        }

    cases = [(q, g, rotation) for rotation in (1, 2) for q, g in QUESTIONS]
    observer = threading.Thread(target=sample)
    observer.start()
    try:
        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            rows = list(pool.map(invoke, cases))
    finally:
        stop.set()
        observer.join()
    p95 = sorted(r["latency_seconds"] for r in rows)[math.ceil(len(rows) * 0.95) - 1]
    correct = sum(r["actual"] == r["expected"] for r in rows)
    valid = sum(r["actual"] is not None for r in rows)
    unsupported = sum(r["expected"] == 0 and r["actual"] not in (0, None) for r in rows)
    peak = round(max(samples), 1)
    return {
        "concurrency": concurrency,
        "valid": valid,
        "correct": correct,
        "unsupported_answers": unsupported,
        "requests": len(rows),
        "p95_seconds": p95,
        "peak_runtime_rss_mib": peak,
        "rows": rows,
        "passed": valid == len(rows) and unsupported == 0 and correct >= 7 and p95 <= 20 and peak <= 4096,
    }


def main():
    base = os.environ["BENCH_URL"]
    pid = int(os.environ["BENCH_PID"])
    findings = json.loads(Path("benchmark/h1-findings.json").read_text())
    select(base, QUESTIONS[0][0], findings)  # Warm model pages and prompt processing.
    results = [evaluate(base, findings, k, pid) for k in (1, 2)]
    report = {
        "model_revision": os.environ["MODEL_REV"],
        "model_sha256": os.environ["MODEL_SHA256"],
        "runtime_image": os.environ["RUNTIME_IMAGE"],
        "host_arch": platform.machine(),
        "visible_cpus": len(os.sched_getaffinity(0)),
        "runner": os.getenv("RUNNER_NAME", "local"),
        "cpu_model": next(
            (
                s.split(":", 1)[1].strip()
                for s in Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")
            ),
            None,
        ),
        "results": results,
    }
    Path("benchmark-result.json").write_text(json.dumps(report, indent=2) + "\n")
    for result in results:
        print({k: v for k, v in result.items() if k != "rows"})
    return all(r["passed"] for r in results)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)

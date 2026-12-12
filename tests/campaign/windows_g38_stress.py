# SPDX-License-Identifier: Apache-2.0
"""Repeat the G38 `cmd` echo under a guard binary and count its exit codes.

Each launch runs `GUARD --timeout 20 --shell cmd --command-b64 <echo guard-ok>`
with piped standard streams and the stage trace on. The launch is started with
CREATE_NO_WINDOW or DETACHED_PROCESS. Subjects alternate within a batch, and a
pause separates batches. Every launch has its own finite deadline.

Usage:
    windows_g38_stress.py --out DIR --runs N [--batch N] [--pause SECONDS]
        NAME=GUARD_PATH [NAME=GUARD_PATH ...]

Writes DIR/launches.jsonl (one record per launch, in execution order) and
DIR/summary.json. Exits 1 when any launch of the subject named by --require
returns anything but 0 with the marker, 0 otherwise.
"""
import argparse
import base64
import collections
import json
import os
import subprocess
import sys
import time

CONTEXTS = {"NO_WINDOW": 0x08000000, "DETACHED": 0x00000008}
MARKER = "guard-ok"
LAUNCH_DEADLINE_SECONDS = 60


def launch(guard, flags):
    payload = base64.b64encode(b"echo " + MARKER.encode()).decode()
    environment = dict(os.environ, PROCESS_TREE_GUARD_TRACE="1")
    started = time.perf_counter()
    try:
        done = subprocess.run(
            [guard, "--timeout", "20", "--shell", "cmd", "--command-b64", payload],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=flags, env=environment, timeout=LAUNCH_DEADLINE_SECONDS)
        code, out, err = done.returncode, done.stdout, done.stderr
    except subprocess.TimeoutExpired as expired:
        code, out, err = "launch-deadline", expired.stdout or b"", expired.stderr or b""
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    err_text = err.decode("utf-8", "replace")
    return {
        "exit": code,
        "marker": MARKER in out.decode("utf-8", "replace"),
        "elapsed_ms": round(elapsed_ms, 3),
        "settled_empty": "job list settled empty" in err_text,
        "settled_complete": "job list settled complete" in err_text,
        "unconfirmed": "cleanup could not be confirmed" in err_text,
        # Keep the full text only for launches that need reading.
        "stderr": err_text if code != 0 or "settled" in err_text else "",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--runs", type=int, required=True)
    parser.add_argument("--batch", type=int, default=50)
    parser.add_argument("--pause", type=float, default=3.0)
    parser.add_argument("--require", default=None)
    parser.add_argument("subjects", nargs="+")
    options = parser.parse_args()
    subjects = [(name, os.path.abspath(path)) for name, path in (item.split("=", 1) for item in options.subjects)]
    for name, path in subjects:
        if not os.path.isfile(path):
            parser.error(f"{name}: no such file {path}")
    os.makedirs(options.out, exist_ok=True)
    counts = collections.defaultdict(collections.Counter)
    settled = collections.defaultdict(collections.Counter)
    with open(os.path.join(options.out, "launches.jsonl"), "w", encoding="utf-8") as log:
        for index in range(options.runs):
            if index and index % options.batch == 0:
                time.sleep(options.pause)
            for context, flags in CONTEXTS.items():
                # Alternate which subject goes first.
                order = subjects if index % 2 == 0 else subjects[::-1]
                for name, path in order:
                    record = launch(path, flags)
                    record.update(subject=name, context=context, index=index)
                    log.write(json.dumps(record) + "\n")
                    key = f"{name}/{context}"
                    outcome = str(record["exit"]) if record["marker"] else f"{record['exit']} without marker"
                    counts[key][outcome] += 1
                    for field in ("settled_empty", "settled_complete", "unconfirmed"):
                        settled[key][field] += int(record[field])
    summary = {
        "runs_per_subject_and_context": options.runs,
        "exit_counts": {key: dict(value) for key, value in sorted(counts.items())},
        "trace_counts": {key: dict(value) for key, value in sorted(settled.items())},
    }
    with open(os.path.join(options.out, "summary.json"), "w", encoding="utf-8") as out:
        json.dump(summary, out, indent=2)
    print(json.dumps(summary, indent=2))
    if options.require:
        for context in CONTEXTS:
            if counts[f"{options.require}/{context}"] != {"0": options.runs}:
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

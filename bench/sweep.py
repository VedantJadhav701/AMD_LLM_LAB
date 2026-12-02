"""Run a benchmark sweep from a JSON spec, resumably, one isolated process per model config.

    python -m bench.sweep run bench/sweeps/mi300x_vllm_core.json --out results/mi300x.jsonl
    python -m bench.sweep run SPEC --out FILE --dry-run          # list what would run
    python -m bench.sweep summary results/mi300x.jsonl --csv results/mi300x.csv

Every measured point is appended to the JSONL file as soon as it exists, so a crash or a
killed job loses nothing. Re-running the same command skips finished points. If a process
dies (for example an out-of-memory crash at load), the point it was on is recorded as
oom/error and the sweep moves on; the remaining points of that config run next time.
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Iterable

from .schema import ROW_PREFIX, SCHEMA_VERSION, classify_error, point_key, row_key

ROOT = Path(__file__).resolve().parent.parent
FINAL = {"ok", "oom", "error", "timeout", "skipped"}
GROUP_DEFAULTS = {"output_tokens": 128, "repeats": 3, "warmups": 1, "kv_cache_dtype": ["auto"],
                  "batch_sizes": [1], "engine_args": {}}


# ------------------------------------------------------------------ spec -> groups
def _commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def expand(spec: dict[str, Any], commit: str | None = None) -> list[dict[str, Any]]:
    """One group per (model, weights, kv cache dtype). A group is one engine process."""
    engine = spec["engine"]
    groups = []
    for m in spec["models"]:
        merged = {**GROUP_DEFAULTS, **{k: v for k, v in spec.items() if k not in ("models", "name")}, **m}
        merged["env"] = {**spec.get("env", {}), **m.get("env", {})}
        merged["engine_args"] = (
            [*spec.get("engine_args", []), *m.get("engine_args", [])] if engine == "llama.cpp"
            else {**spec.get("engine_args", {}), **m.get("engine_args", {})}
        )
        contexts = [c for c in merged["contexts"] if c <= m.get("max_context", 10**9)]
        if engine == "llama.cpp":
            if "path" not in m:
                raise ValueError(f"llama.cpp model {m['id']!r} needs a 'path' to a .gguf file")
            if merged["batch_sizes"] != [1]:
                raise ValueError("llama-bench measures one sequence; use batch_sizes [1] for llama.cpp")
        weights_list = merged["weights"] if isinstance(merged["weights"], list) else [merged["weights"]]
        kv_list = merged["kv_cache_dtype"] if isinstance(merged["kv_cache_dtype"], list) else [merged["kv_cache_dtype"]]
        for weights in weights_list:
            for kv in kv_list:
                g = {k: merged[k] for k in ("output_tokens", "repeats", "warmups", "batch_sizes", "engine_args", "env")}
                g.update(engine=engine, model=m["id"], weights=weights, kv_cache_dtype=kv, contexts=contexts)
                for opt in ("path", "binary", "timeout_s", "max_tokens_in_flight"):
                    if opt in merged:
                        g[opt] = merged[opt]
                g["point_base"] = {
                    "schema_version": SCHEMA_VERSION, "spec": spec.get("name"), "engine": engine,
                    "model": m["id"], "weights": weights, "kv_cache_dtype": kv,
                    "output_tokens": g["output_tokens"], "harness_commit": commit, "env": g["env"],
                }
                groups.append(g)
    return groups


def group_keys(g: dict[str, Any]) -> list[str]:
    return [point_key(g["engine"], g["model"], g["weights"], g["kv_cache_dtype"], c, b, g["output_tokens"])
            for c in g["contexts"] for b in g["batch_sizes"]]


def load_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass  # a line cut off by a hard kill
    return rows


def finished(rows: Iterable[dict[str, Any]], retry_errors: bool) -> set[str]:
    done = set()
    for r in rows:
        if r.get("outcome") in FINAL and not (retry_errors and r["outcome"] in ("error", "timeout")):
            done.add(row_key(r))
        else:
            done.discard(row_key(r))
    return done


def pending_group(g: dict[str, Any], done: set[str]) -> dict[str, Any] | None:
    todo = [k for k in group_keys(g) if k not in done]
    if not todo:
        return None
    ctxs = {int(k.split("|")[4]) for k in todo}
    batches = {int(k.split("|")[5]) for k in todo}
    return {**g, "contexts": [c for c in g["contexts"] if c in ctxs],
            "batch_sizes": [b for b in g["batch_sizes"] if b in batches]}


# ------------------------------------------------------------------ parent
def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def run_group_process(g: dict[str, Any], out: Path, done: set[str], timeout_s: float, verbose: bool) -> int:
    """Runs one group in a child process. Returns the number of rows written."""
    proc = subprocess.Popen([sys.executable, "-m", "bench.sweep", "_child"], cwd=ROOT, text=True,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace",
                            env={**os.environ, **{k: str(v) for k, v in g.get("env", {}).items()}})
    timed_out = threading.Event()

    def kill():
        timed_out.set()
        proc.kill()

    timer = threading.Timer(timeout_s, kill)
    timer.start()
    tail: collections.deque[str] = collections.deque(maxlen=40)
    written: set[str] = set()
    try:
        proc.stdin.write(json.dumps(g))
        proc.stdin.close()
        with out.open("a", encoding="utf-8") as f:
            for line in proc.stdout:
                if line.startswith(ROW_PREFIX):
                    row = {**json.loads(line[len(ROW_PREFIX):]), "measured_at": _now()}
                    k = row_key(row)
                    if k in done:
                        continue
                    f.write(json.dumps(row, sort_keys=True) + "\n")
                    f.flush()
                    written.add(k)
                    if verbose or row["outcome"] != "ok":
                        print(f"  {row['outcome']:7} ctx={row['context_tokens']:>6} batch={row['batch_size']:>3} "
                              f"decode={row.get('decode_tok_s')} tok/s")
                else:
                    tail.append(line.rstrip())
                    if verbose:
                        print("    | " + line.rstrip())
            proc.wait()
            missing = [k for k in group_keys(g) if k not in done and k not in written]
            if missing and (proc.returncode != 0 or timed_out.is_set()):
                log = "\n".join(tail)[-800:]
                status = "timeout" if timed_out.is_set() else classify_error(log)
                # Record the point the process died on; the rest stay pending for the next run.
                first = missing[0].split("|")
                row = {**g["point_base"], "context_tokens": int(first[4]), "batch_size": int(first[5]),
                       "outcome": status, "error": log or f"process exited with {proc.returncode}",
                       "measured_at": _now()}
                f.write(json.dumps(row, sort_keys=True) + "\n")
                written.add(missing[0])
                print(f"  {status:7} process died at ctx={first[4]} batch={first[5]}; "
                      f"{len(missing) - 1} point(s) left for the next run")
    finally:
        timer.cancel()
    return len(written)


def cmd_run(args) -> int:
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    groups = expand(spec, _commit())
    if args.only:
        groups = [g for g in groups if args.only.lower() in g["model"].lower()]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = finished(load_rows(out), args.retry_errors)
    plan = [(g, p) for g in groups if (p := pending_group(g, done))]
    total = sum(len(group_keys(p)) for _, p in plan)
    print(f"{spec.get('name', args.spec)}: {len(plan)} config(s), about {total} point(s) to measure "
          f"({len(done)} already done)")
    for g, p in plan:
        print(f"- {g['model']}  weights={g['weights']}  kv={g['kv_cache_dtype']}  "
              f"contexts={p['contexts']}  batches={p['batch_sizes']}")
        if not args.dry_run:
            run_group_process(p, out, done, args.timeout, args.verbose)
            done = finished(load_rows(out), args.retry_errors)
    return 0


# ------------------------------------------------------------------ child
def cmd_child() -> int:
    from .engines import get_runner
    from .schema import emit

    group = json.loads(sys.stdin.read())
    get_runner(group["engine"])(group, emit)
    return 0


# ------------------------------------------------------------------ summary
COLUMNS = ["engine", "engine_version", "model", "weights", "kv_cache_dtype", "context_tokens", "batch_size",
           "output_tokens", "outcome", "ttft_s", "prefill_tok_s", "decode_tok_s", "decode_tok_s_per_seq",
           "e2e_latency_s", "reserved_vram_gb", "weights_gb", "gpu", "gfx_arch", "rocm_version", "torch_version",
           "repeats", "harness_commit", "measured_at", "error"]


def latest(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_key: dict[str, dict] = {}
    for r in rows:
        by_key[row_key(r)] = r
    return sorted(by_key.values(), key=lambda r: (r["engine"], r["model"], r["weights"], r["kv_cache_dtype"],
                                                  r["context_tokens"], r["batch_size"]))


def _fmt(v: Any) -> str:
    return "" if v is None else f"{v:,.1f}" if isinstance(v, float) else str(v)


def cmd_summary(args) -> int:
    rows = latest(load_rows(Path(args.results)))
    if not rows:
        print("no rows")
        return 1
    print("| model | weights | kv | ctx | batch | prefill tok/s | decode tok/s | per seq | TTFT s | outcome |")
    print("|---|---|---|---:|---:|---:|---:|---:|---:|---|")
    for r in rows:
        ttft = r.get("ttft_s")
        print(f"| {r['model']} | {r['weights']} | {r['kv_cache_dtype']} | {r['context_tokens']} | {r['batch_size']} | "
              f"{_fmt(r.get('prefill_tok_s'))} | {_fmt(r.get('decode_tok_s'))} | {_fmt(r.get('decode_tok_s_per_seq'))} | "
              f"{'' if ttft is None else f'{ttft:.3f}'} | {r['outcome']} |")
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
        print(f"\nwrote {len(rows)} rows to {args.csv}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m bench.sweep", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run (or resume) a sweep")
    r.add_argument("spec")
    r.add_argument("--out", required=True, help="JSONL results file (appended to)")
    r.add_argument("--only", help="only models whose id contains this text")
    r.add_argument("--dry-run", action="store_true", help="print the plan without running")
    r.add_argument("--retry-errors", action="store_true", help="re-measure points recorded as error/timeout")
    r.add_argument("--timeout", type=float, default=4 * 3600, help="seconds per model config (default 4h)")
    r.add_argument("-v", "--verbose", action="store_true", help="stream engine logs")
    s = sub.add_parser("summary", help="markdown table (and optional CSV) of the latest result per point")
    s.add_argument("results")
    s.add_argument("--csv")
    sub.add_parser("_child", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "summary":
        return cmd_summary(args)
    return cmd_child()


if __name__ == "__main__":
    sys.exit(main())

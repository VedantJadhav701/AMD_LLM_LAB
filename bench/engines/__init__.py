"""Engine runners. Each exposes run_group(group, emit). Imported lazily so the harness
(and its tests) work on machines without vLLM or llama.cpp."""

from __future__ import annotations

import importlib
import os
import sys
from typing import Any, Callable

ENGINES = {
    "vllm": "bench.engines.vllm_engine",
    "llama.cpp": "bench.engines.llamacpp_engine",
}


def _fake_run_group(group: dict[str, Any], emit: Callable[[dict], None]) -> None:
    """Deterministic stand-in used by tests and --dry-run plumbing checks.

    group["engine_args"] may hold {"crash_after": n} (exit the process after n rows) or
    {"oom_batch": b} (report out of memory for that batch size).
    """
    args = group.get("engine_args", {})
    done = 0
    for ctx in group["contexts"]:
        for batch in group["batch_sizes"]:
            if args.get("crash_after") is not None and done >= args["crash_after"]:
                print("RuntimeError: HIP out of memory (simulated)", file=sys.stderr, flush=True)
                os._exit(3)
            base = {**group["point_base"], "context_tokens": ctx, "batch_size": batch, "engine_version": "fake"}
            if args.get("oom_batch") == batch:
                emit({**base, "outcome": "oom", "error": "simulated"})
            else:
                emit({**base, "outcome": "ok", "decode_tok_s": 100.0 * batch / (1 + ctx / 8192),
                      "prefill_tok_s": 10000.0, "ttft_s": ctx / 10000.0})
            done += 1


def get_runner(engine: str) -> Callable[[dict[str, Any], Callable[[dict], None]], None]:
    if engine == "fake":
        return _fake_run_group
    if engine not in ENGINES:
        raise ValueError(f"unknown engine {engine!r}; choose from {sorted(ENGINES)}")
    return importlib.import_module(ENGINES[engine]).run_group

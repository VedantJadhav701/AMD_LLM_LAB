"""llama.cpp (HIP) runner: wraps `llama-bench -o json`.

Two llama-bench calls per model file:
- prefill: `-p <contexts> -n 0`            -> prompt-processing tok/s at each context
- decode:  `-p 0 -n <out> -d <contexts>`   -> generation tok/s with <context> tokens already in
           the KV cache (needs a llama.cpp build with --n-depth / -d, mid-2025 or newer)

llama-bench runs one sequence at a time, so batch_sizes other than 1 are rejected by sweep.py.
"""

from __future__ import annotations

import json
import subprocess
from typing import Any, Callable

from ..schema import classify_error, provenance

KV_TYPES = {"auto": None, "f16": "f16", "q8_0": "q8_0", "q4_0": "q4_0"}


def commands(group: dict[str, Any]) -> list[list[str]]:
    binary = group.get("binary", "llama-bench")
    ctxs = ",".join(str(c) for c in group["contexts"])
    common = ["-m", group["path"], "-r", str(group["repeats"]), "-ngl", "999", "-o", "json"]
    kv = KV_TYPES[group["kv_cache_dtype"]]
    if kv:
        common += ["-ctk", kv, "-ctv", kv, "-fa", "1"]  # a quantized V cache needs flash attention
    common += [str(a) for a in group.get("engine_args", [])]
    return [
        [binary, "-p", ctxs, "-n", "0", *common],
        [binary, "-p", "0", "-n", str(group["output_tokens"]), "-d", ctxs, *common],
    ]


def parse(entries: list[dict[str, Any]], group: dict[str, Any]) -> list[dict[str, Any]]:
    """Joins llama-bench prefill and decode entries into one row per context."""
    prefill: dict[int, dict] = {}
    decode: dict[int, dict] = {}
    meta: dict[str, Any] = {}
    for e in entries:
        meta = meta or e
        if e.get("n_prompt", 0) > 0 and e.get("n_gen", 0) == 0:
            prefill[int(e["n_prompt"])] = e
        elif e.get("n_gen", 0) > 0:
            decode[int(e.get("n_depth", 0))] = e
    rows = []
    for ctx in group["contexts"]:
        p, d = prefill.get(ctx), decode.get(ctx)
        row = {
            **group["point_base"], "context_tokens": ctx, "batch_size": 1,
            "outcome": "ok" if p and d else "error",
            "prefill_tok_s": round(p["avg_ts"], 3) if p else None,
            "decode_tok_s": round(d["avg_ts"], 3) if d else None,
            "decode_tok_s_per_seq": round(d["avg_ts"], 3) if d else None,
            "prefill_stdev_tok_s": round(p.get("stddev_ts", 0), 3) if p else None,
            "decode_stdev_tok_s": round(d.get("stddev_ts", 0), 3) if d else None,
            "ttft_s": round(ctx / p["avg_ts"], 6) if p and p["avg_ts"] else None,
            "repeats": group["repeats"],
            "weights_gb": round(meta["model_size"] / 1e9, 3) if meta.get("model_size") else None,
            "params_b": round(meta["model_n_params"] / 1e9, 3) if meta.get("model_n_params") else None,
            "model_type": meta.get("model_type"),
            "llamacpp_backends": meta.get("backends"),
        }
        if not (p and d):
            row["error"] = "llama-bench returned no " + ("prefill" if not p else "decode") + " entry for this context"
        rows.append(row)
    return rows


def run_group(group: dict[str, Any], emit: Callable[[dict], None]) -> None:
    entries: list[dict] = []
    version = None
    for cmd in commands(group):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=group.get("timeout_s", 3600))
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout)[-500:]
            for ctx in group["contexts"]:
                emit({**group["point_base"], "context_tokens": ctx, "batch_size": 1,
                      "outcome": classify_error(err), "error": err, **provenance("llama.cpp", version)})
            return
        batch = json.loads(proc.stdout)
        entries += batch
        if batch and not version:
            version = f"b{batch[0].get('build_number')}-{batch[0].get('build_commit')}"
    prov = provenance("llama.cpp", version)
    for row in parse(entries, group):
        emit({**row, **prov})

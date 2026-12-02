"""Turns wall-clock timings into throughput numbers.

Prefill is timed as a run that generates exactly one token, so it includes one decode step
and the engine's scheduling overhead. Decode speed is therefore measured as the *difference*
between a full run and a prefill-only run, which cancels the shared prompt work:

    decode_tok_s = (output_tokens - 1) * batch / (t_full - t_prefill)

Medians are used so one slow repeat (a page fault, a clock ramp) does not move the result.
"""

from __future__ import annotations

import statistics


def _spread(values: list[float]) -> float | None:
    return round(statistics.stdev(values), 6) if len(values) > 1 else None


def summarize(t_prefill: list[float], t_full: list[float], *, ctx: int, batch: int, out: int) -> dict:
    if not t_prefill or not t_full:
        raise ValueError("need at least one prefill and one full timing")
    pre = statistics.median(t_prefill)
    full = statistics.median(t_full)
    decode_s = full - pre
    decode = (out - 1) * batch / decode_s if out > 1 and decode_s > 0 else None
    return {
        "ttft_s": round(pre, 6),
        "e2e_latency_s": round(full, 6),
        "prefill_tok_s": round(ctx * batch / pre, 3) if pre > 0 else None,
        "decode_tok_s": round(decode, 3) if decode else None,
        "decode_tok_s_per_seq": round(decode / batch, 3) if decode else None,
        "ttft_stdev_s": _spread(t_prefill),
        "e2e_stdev_s": _spread(t_full),
        "repeats": min(len(t_prefill), len(t_full)),
    }

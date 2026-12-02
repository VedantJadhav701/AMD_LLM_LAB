"""vLLM (ROCm) runner: loads one model configuration, then sweeps context x batch.

Design choices that matter for correct numbers:
- Prefix caching is OFF and every request gets fresh random token ids, so no run is
  served from cache.
- Prompts are token ids, not text, so the context length is exact.
- ignore_eos=True so every sequence generates exactly `output_tokens`.
- One process per model configuration (see sweep.py), so GPU memory starts clean.
"""

from __future__ import annotations

import random
import time
from typing import Any, Callable

from ..metrics import summarize
from ..schema import classify_error, provenance

WEIGHT_DTYPES = {"bf16": "bfloat16", "fp16": "float16"}


def engine_kwargs(group: dict[str, Any]) -> dict[str, Any]:
    """vLLM LLM(...) arguments for one group. Pure, so it is unit-tested without vLLM."""
    weights = group["weights"]
    max_ctx = max(group["contexts"])
    kwargs: dict[str, Any] = {
        "model": group["model"],
        "dtype": WEIGHT_DTYPES.get(weights, "bfloat16"),
        "max_model_len": max_ctx + group["output_tokens"] + 8,
        "enable_prefix_caching": False,
        "seed": 0,
        "max_num_seqs": max(256, max(group["batch_sizes"])),
    }
    if weights not in WEIGHT_DTYPES:
        # "fp8" quantizes BF16 weights on load; "awq", "gptq", "ptpc_fp8" etc. expect a matching repo.
        kwargs["quantization"] = weights
    if group["kv_cache_dtype"] != "auto":
        kwargs["kv_cache_dtype"] = group["kv_cache_dtype"]
    kwargs.update(group.get("engine_args", {}))
    return kwargs


def kv_capacity_tokens(llm: Any) -> int | None:
    """Tokens the pre-allocated KV cache holds. Internal vLLM attributes, so best effort."""
    try:
        cache = llm.llm_engine.vllm_config.cache_config
        return int(cache.num_gpu_blocks * cache.block_size)
    except Exception:
        return None


def run_group(group: dict[str, Any], emit: Callable[[dict], None]) -> None:
    import torch  # noqa: PLC0415
    import vllm  # noqa: PLC0415
    from vllm import LLM, SamplingParams  # noqa: PLC0415

    kwargs = engine_kwargs(group)
    llm = LLM(**kwargs)
    free, total = torch.cuda.mem_get_info()
    reserved_gb = round((total - free) / 1e9, 2)
    prov = provenance("vllm", vllm.__version__)
    capacity = kv_capacity_tokens(llm) or group.get("max_tokens_in_flight")

    vocab = llm.get_tokenizer().vocab_size
    rng = random.Random(0)
    lo, hi = 100, max(101, min(vocab - 1, 30000))
    out = group["output_tokens"]

    def timed(ctx: int, batch: int, n: int) -> float:
        prompts = [{"prompt_token_ids": [rng.randrange(lo, hi) for _ in range(ctx)]} for _ in range(batch)]
        params = SamplingParams(temperature=0.0, max_tokens=n, ignore_eos=True)
        torch.cuda.synchronize()
        start = time.perf_counter()
        results = llm.generate(prompts, params, use_tqdm=False)
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        produced = sum(len(r.outputs[0].token_ids) for r in results)
        if produced != n * batch:
            raise RuntimeError(f"expected {n * batch} generated tokens, got {produced}")
        return elapsed

    for ctx in group["contexts"]:
        for batch in group["batch_sizes"]:
            base = {**group["point_base"], "context_tokens": ctx, "batch_size": batch, **prov,
                    # vLLM pre-allocates KV cache, so this is reserved memory, not what the model needs.
                    "reserved_vram_gb": reserved_gb,
                    "gpu_memory_utilization": kwargs.get("gpu_memory_utilization", 0.9),
                    "kv_capacity_tokens": capacity}
            if capacity and (ctx + out) * batch > capacity:
                # vLLM would preempt and recompute requests, so the timing would not mean anything.
                emit({**base, "outcome": "skipped",
                      "error": f"{(ctx + out) * batch} tokens in flight exceed KV cache capacity ({capacity})"})
                continue
            try:
                for _ in range(group["warmups"]):
                    timed(ctx, batch, out)
                pre = [timed(ctx, batch, 1) for _ in range(group["repeats"])]
                full = [timed(ctx, batch, out) for _ in range(group["repeats"])]
                emit({**base, "outcome": "ok", **summarize(pre, full, ctx=ctx, batch=batch, out=out)})
            except Exception as exc:  # one bad point must not end the group
                emit({**base, "outcome": classify_error(str(exc)), "error": str(exc)[:500]})

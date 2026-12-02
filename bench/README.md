# bench: engine-level LLM inference benchmarks

Measures what people actually run on AMD GPUs (**vLLM** on ROCm and **llama.cpp** with HIP) and records every number with the full context needed to trust or reproduce it: engine version, ROCm version, GPU and gfx architecture, environment flags (for example `VLLM_ROCM_USE_AITER`), harness commit, and timestamp.

The v1 dataset in `backend/data` was measured with Hugging Face Transformers and Optimum Quanto, which is not how anyone serves models on an MI300X. This harness replaces it with serving-engine numbers.

## What a run measures

For each point (model, weight format, KV-cache dtype, context length, batch size):

| Field | Meaning |
|---|---|
| `ttft_s` | Time to first token for the whole batch (prefill + one decode step) |
| `prefill_tok_s` | Prompt tokens processed per second, `context × batch / ttft` |
| `decode_tok_s` | Aggregate generated tokens per second across the batch |
| `decode_tok_s_per_seq` | The same, per sequence: what one chat user feels |
| `e2e_latency_s` | Time for the full request |
| `kv_capacity_tokens` | Tokens vLLM's pre-allocated KV cache holds at this config |
| `reserved_vram_gb` | GPU memory in use after load. vLLM pre-allocates, so this is reserved memory, not what the model needs |
| `outcome` | `ok`, `oom`, `error`, `timeout`, or `skipped` (tokens in flight exceed the KV cache, so vLLM would preempt and the timing would be meaningless) |

Decode speed is the difference between a full run and a one-token run, which cancels the prompt work: `(out − 1) × batch / (t_full − t_prefill)`. Medians over `repeats`. Prefix caching is off and every request uses fresh random token ids, so nothing is served from cache.

## Run on an MI300X (or any ROCm GPU)

```bash
# 1. ROCm vLLM container, with the scratch disk mounted for model weights
docker run -it --rm --device=/dev/kfd --device=/dev/dri --group-add video \
  --ipc=host --shm-size 16G --security-opt seccomp=unconfined \
  -v /scratch:/scratch -v "$PWD":/work -w /work \
  -e HF_HOME=/scratch/hf -e HF_TOKEN \
  rocm/vllm:latest bash

# 2. Two-minute smoke test: proves vLLM, ROCm and the harness work
python -m bench.sweep run bench/sweeps/smoke_vllm.json --out bench/results/smoke.jsonl -v
python -m bench.sweep summary bench/results/smoke.jsonl

# 3. The full matrix (hours). Run inside tmux; if anything dies, run the same command again
#    and it continues where it stopped.
python -m bench.sweep run bench/sweeps/mi300x_vllm_core.json --out bench/results/mi300x_vllm_core.jsonl
python -m bench.sweep summary bench/results/mi300x_vllm_core.jsonl --csv bench/results/mi300x_vllm_core.csv
```

Useful flags: `--dry-run` prints the plan, `--only 7B` limits to matching models, `--retry-errors` re-measures failed points, `--timeout` sets seconds per model config.

### llama.cpp

Build llama.cpp with HIP (`cmake -B build -DGGML_HIP=ON -DAMDGPU_TARGETS=gfx942 && cmake --build build -j`), download the GGUF files to the scratch disk, set `binary` and each model `path` in `bench/sweeps/mi300x_llamacpp.json`, then run it the same way. llama-bench measures one sequence at a time, so llama.cpp specs use `batch_sizes: [1]`.

## Writing a sweep spec

```json
{
  "name": "my-sweep",
  "engine": "vllm",
  "env": {"VLLM_ROCM_USE_AITER": "1"},
  "output_tokens": 128, "repeats": 3, "warmups": 1,
  "contexts": [512, 2048, 8192], "batch_sizes": [1, 8, 32],
  "weights": ["bf16", "fp8"], "kv_cache_dtype": ["auto", "fp8"],
  "engine_args": {"gpu_memory_utilization": 0.9},
  "models": [{"id": "Qwen/Qwen2.5-7B-Instruct", "max_context": 32768}]
}
```

Any top-level key can be overridden per model. `weights` is `bf16`, `fp16`, or a vLLM quantization method (`fp8` quantizes on load; `awq`/`gptq` need a pre-quantized repo). `engine_args` go straight to `vllm.LLM(...)`. Use a separate `--out` file for each `env` setting, because env is recorded but is not part of a point's identity.

## Sharing results

Commit the JSONL to `bench/results/<gpu>_<spec>_<yyyy-mm-dd>.jsonl` in a pull request. Raw rows are the source of truth; CSVs and tables are generated from them.

## Tests

```bash
python -m pytest bench/tests -q   # no GPU needed: uses a fake engine and llama-bench fixtures
```

# Engineering Notes: Repository Overhaul and the Engine-Level Benchmark Harness

*December 2026 · branches `chore/repo-cleanup-and-ci` and `feat/engine-bench`*

This document records what changed in AMD LLM Lab in December 2026, why, and how each piece works technically. It is written for contributors and reviewers who want to understand the reasoning, check the method, or extend the work.

---

## 1. Summary

| Area | Before | After |
|---|---|---|
| Repository layout | 4 copies of overlapping code (`main/`, `amd-llm-lab-desktop-ios/`, `research/data/`, plus the canonical trees), already drifting apart | One canonical copy of each component |
| Continuous integration | Tests ran only when a release tag was pushed, desktop app only | Every pull request and push to `main` runs the desktop app, backend, dashboard and benchmark harness checks |
| Benchmark data | 57 rows measured with Hugging Face Transformers + Optimum Quanto | A harness that measures **vLLM** and **llama.cpp**, the engines actually used on AMD GPUs, with full provenance on every row |
| Contributor docs | File tree listed files that did not exist; backend setup assumed one developer's Conda environment | Accurate tree, a per-area test table, environment-neutral setup |
| Affiliation | Disclaimer only at the bottom of the README; README described the design as modeled on amd.com | "Not affiliated with AMD" notice under the tagline; brand-copy claim removed |

---

## 2. Starting point: the audit

Before changing anything we audited the whole repository: 322 tracked files, 47 commits, one author.

**Strengths found**
- The memory-fit physics (`weights + KV cache + runtime overhead`) is careful in both implementations: TypeScript in `amd-llm-lab-desktop/desktop/src/core/` and Python in `backend/src/fit.py`. It handles Mixture-of-Experts models and labels each speed estimate as a guess, spec-based, measured, or calibrated.
- The Electron app is configured securely: `contextIsolation: true`, `sandbox: true`, `nodeIntegration: false`, and external links are checked against an allowlist.
- The API validates requests with Pydantic, uses parameterized SQL, rate-limits submissions, and compares the admin token in constant time.
- Community health files were complete: CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, SUPPORT, ROADMAP, CITATION.cff, and issue/PR templates.

**Problems found**, in order of impact on contributors:

1. **Duplicated code trees.** A contributor could not tell which copy was real, and a PR could land in a dead copy.
2. **No pull-request CI.** `release.yml` ran tests only on `v*` tags, and never ran the Python tests or dashboard lint.
3. **Unrepresentative benchmark data.** All 57 rows came from Transformers + Optimum Quanto. Quanto INT4 decoding at ~19 tok/s against ~67 tok/s for BF16 on the same model reflects a slow quantization path, not the hardware. The project's own error file showed a VRAM mean absolute error of ~19 GB at 32B parameters for the ML predictor.
4. **Inaccurate docs.** The CONTRIBUTING file tree listed `memory.ts`, `speed.ts` and `detect.ts`, none of which exist.
5. **Branding risk.** Using a company's name and visual identity in an independent project's name and design invites trademark problems and misleads users about affiliation.

---

## 3. Phase 1: removing duplicate trees

### Method

No folder was deleted on the assumption that it was a copy. Each one was compared against its canonical counterpart first:

| Removed | Compared against | Result |
|---|---|---|
| `amd-llm-lab-desktop-ios/` | `amd-llm-lab-desktop/` | `diff -rq`: 7+ files differ. The canonical tree is a **superset**: it has the newer model catalog (DeepSeek R1, Llama 3.1 70B, Code Llama) and the theme components. Last change: an earlier commit. |
| `main/backend`, `main/dashboard` | `backend/`, `dashboard/` | `cmp` per module: `fit.py`, `hub.py`, `predictor.py`, `advisor.py`, `schemas.py` differ. The `main/` copies are **older**: missing `prefill_chunk_tokens`, `flash_attention`, `activation_buffer_gb`, with a stale `DEFAULT_OVERHEAD_GB = 3.0`. |
| `research/data/` | `backend/data/` | `cmp` on every CSV: byte-identical. |
| `research/archives/AMD_LLM_LAB_v1.zip` | n/a | A 384 KB archive of v1; git history already preserves it. |
| `amd-llm-lab-desktop/.github/workflows/desktop.yml` | `.github/workflows/release.yml` | GitHub only runs workflows in the repository-root `.github/`, so this file never ran. |
| `amd-llm-lab-desktop/desktop/AGENT_PROMPT.md` | n/a | Development scaffolding, not project documentation. |

Before removal, a repository-wide search confirmed that no tracked file referenced any of these paths. Everything removed is still in git history.

Result: 118 files and about 16,800 lines removed, with no functional change.

### Ignore rules

`.gitignore` gained `*.mp4`, `*.mp3`, `*.mov`, `*.wav` (launch media belongs on Releases or a video host, not in git) and `*.tsbuildinfo` (TypeScript build cache).

---

## 4. Phase 2: continuous integration

`.github/workflows/ci.yml` runs on every `pull_request`, every push to `main`, and on manual dispatch. Superseded runs on the same branch are cancelled.

| Job | Runs on | Steps |
|---|---|---|
| `desktop` | Ubuntu and Windows | `npm ci` → `npm run typecheck` → `npm test` (Vitest) |
| `backend` | Ubuntu, Python 3.11 | `pip install -r requirements.txt` → `python -m pytest -q` |
| `bench` | Ubuntu, Python 3.11 | `pip install pytest` → `python -m pytest bench/tests -q` (no GPU) |
| `dashboard` | Ubuntu | `npm ci` → `npm run lint` → `npx tsc --noEmit` → `npm run build` |

Windows is in the desktop matrix because most of the app's users and its installer target Windows, and its hardware-detection parsers have Windows-specific paths.

### Local verification before CI existed

| Check | Result |
|---|---|
| Desktop Vitest | 64 / 64 passed |
| Desktop typecheck | clean |
| Backend pytest (Python 3.11, scikit-learn 1.9.1) | 16 / 16 passed |
| Dashboard lint | 0 errors, 4 warnings (`<img>` instead of `next/image`) |
| Dashboard typecheck | clean |
| Benchmark harness tests | 16 / 16 passed |

The dashboard production build was not run locally because it downloads Google Fonts at build time. The first CI run verifies it.

The README's static "Tests 64 Passing" badge was replaced with the live CI status badge, so the claim is always current.

---

## 5. Phase 3: affiliation notice, and why the rename was deferred

The README now states, directly under the tagline, that this is an independent community project not affiliated with, sponsored or endorsed by Advanced Micro Devices, Inc. The line describing the design as "modeled on amd.com … signature AMD corner marks" was replaced with a neutral description.

A full rename was considered and deliberately **deferred**. The desktop app stores downloaded models under `%AppData%\Roaming\AMD LLM Lab\models`, a path derived from Electron's `productName`. Changing the name without a migration step would silently disconnect every existing user from their downloaded models, which are often several gigabytes each. A rename therefore needs its own PR that moves or re-links the old folder on first launch.

---

## 6. Phase 4: the engine-level benchmark harness (`bench/`)

### 6.1 Why it was needed

A predictor is only as good as the data it is calibrated against. On an MI300X, models are served with vLLM (and sometimes SGLang). On consumer and workstation Radeon GPUs, people use llama.cpp. Numbers from Transformers + Quanto describe neither. Beyond accuracy, data from the engines people actually use is useful to others, can be cited, and turns up real engine and ROCm bugs that can be reported upstream.

### 6.2 Architecture

```mermaid
flowchart LR
    S[Sweep spec JSON] --> E[expand: one group per<br/>model × weights × KV dtype]
    E --> R{Resume check:<br/>points already in JSONL?}
    R -->|pending| P[Parent: spawn child process<br/>per group, with env + timeout]
    P --> C[Child: load engine once,<br/>sweep context × batch]
    C -->|"@@ROW {json}" lines| P
    P --> J[(results.jsonl<br/>append + flush per row)]
    J --> SUM[summary: Markdown table + CSV]
    J --> R
```

| Module | Responsibility |
|---|---|
| `bench/sweep.py` | CLI (`run`, `summary`), spec expansion, resume logic, child-process management |
| `bench/engines/vllm_engine.py` | Loads a vLLM `LLM` once per group and times every context × batch point |
| `bench/engines/llamacpp_engine.py` | Wraps `llama-bench -o json` and joins its prefill and decode entries |
| `bench/engines/__init__.py` | Lazy engine registry, plus a deterministic fake engine used by tests |
| `bench/metrics.py` | Converts timings into throughput (the core formulas, kept pure for testing) |
| `bench/schema.py` | Row identity, error classification, provenance collection, the child output protocol |
| `bench/sweeps/*.json` | Ready-to-run specs: smoke test, MI300X core matrix, llama.cpp GGUF |

### 6.3 Design decisions

**One process per group.** A *group* is one (model, weight format, KV-cache dtype) combination. Loading a model is expensive, so each group loads once and then sweeps all contexts and batch sizes. Isolating each group in its own process means GPU memory starts clean for every configuration, and an out-of-memory crash or driver fault kills one group, not the whole sweep.

**Streaming, crash-safe output.** The child prints each result as a single line prefixed with `@@ROW `. The parent appends it to the JSONL file and flushes immediately, so a hard kill loses at most the point being measured. The prefix means engine log lines can never be mistaken for data. Child stderr is merged into stdout and the last 40 non-row lines are kept for diagnosis.

**Resume semantics.** A point's identity is `engine|model|weights|kv_cache_dtype|context|batch|output_tokens`. On start, the parent reads the existing JSONL, and the last row for each key wins. Points with a final outcome (`ok`, `oom`, `error`, `timeout`, `skipped`) are not run again; `--retry-errors` reopens `error` and `timeout`.

**Guaranteed progress after crashes.** If a child dies before reporting every point, the parent writes a row for the *first* missing point (the one it was on) with outcome `oom`, `error` or `timeout`, taken from the log tail. The remaining points stay pending. Each run therefore resolves at least one point, so a configuration that always crashes cannot loop forever, and points after a crash still get measured on the next run.

**Environment is data.** On MI300X, `VLLM_ROCM_USE_AITER=1` (AMD's AITER kernel library) changes results substantially. Specs carry an `env` block that is applied to the child process and recorded on every row. Because env is not part of a point's identity, different env settings must use different output files.

### 6.4 Measurement methodology (vLLM)

**Exact, uncached inputs.**
- Prompts are lists of token ids, not text, so the context length is exact rather than tokenizer-dependent.
- Token ids are drawn at random (seeded) from `[100, min(vocab − 1, 30000))`, which avoids special tokens at the low end of the vocabulary.
- Every request gets fresh ids, and prefix caching is disabled (`enable_prefix_caching=False`), so no measurement is served from cache.
- `ignore_eos=True` with greedy sampling forces exactly `output_tokens` per sequence. The runner checks the count produced and raises an error on any mismatch.

**Timing.** Each timed call is bracketed by `torch.cuda.synchronize()` (which maps to HIP on ROCm) and `time.perf_counter()`. Each point runs `warmups` untimed passes, then `repeats` prefill-only runs (`max_tokens=1`) and `repeats` full runs. Medians are used, so one slow repeat (a page fault, a clock ramp) does not move the result.

**Formulas** (`bench/metrics.py`), with $t_p$ = median one-token run, $t_f$ = median full run, $C$ = context, $B$ = batch, $N$ = output tokens:

$$\text{TTFT} = t_p \qquad \text{prefill tok/s} = \frac{C \cdot B}{t_p} \qquad \text{decode tok/s} = \frac{(N-1)\cdot B}{t_f - t_p} \qquad \text{per-sequence} = \frac{\text{decode tok/s}}{B}$$

Subtracting the one-token run cancels the shared prompt-processing work, leaving the time spent generating the remaining $N-1$ tokens. If $t_f \le t_p$ (noise on a very short run), decode is reported as missing rather than as a nonsense number.

The one-token run includes one decode step and scheduler overhead, so TTFT here is slightly pessimistic, and the same for every engine and configuration. This approach matches the existing `backend/rocm_bench.py`, so old and new data are comparable.

**The KV-capacity guard.** vLLM pre-allocates a KV cache of fixed size. If the tokens in flight, $(C + N)\cdot B$, exceed that capacity, vLLM preempts requests and recomputes them later, and the timing then measures scheduler thrashing rather than the hardware. After loading, the runner reads the capacity (`num_gpu_blocks × block_size` from vLLM's cache config; a spec-provided `max_tokens_in_flight` is the fallback). Any point that would exceed it is recorded as `skipped` with the reason, not timed. Capacity is also stored on every row. It is the measured counterpart of what the project's memory-fit model predicts, so it doubles as validation data for that model.

**Memory.** `reserved_vram_gb` is device memory in use after load, read with `torch.cuda.mem_get_info()`. Because vLLM pre-allocates to `gpu_memory_utilization`, this is reserved memory, not what the model needs, and the docs say so explicitly. The model's actual memory requirement is better validated through `kv_capacity_tokens` together with the analytic weight size.

### 6.5 Measurement methodology (llama.cpp)

Two `llama-bench` calls per GGUF file, both with `-o json -ngl 999` (all layers on the GPU):

- **Prefill:** `-p <contexts> -n 0` gives prompt-processing tok/s at each context length.
- **Decode at depth:** `-p 0 -n <out> -d <contexts>` gives generation tok/s with `<context>` tokens already in the KV cache. This is the number a chat user experiences at that conversation length. It requires a llama.cpp build with `-d` (`--n-depth`).

For a quantized KV cache (`q8_0`, `q4_0`) the runner adds `-ctk`/`-ctv` and `-fa 1`, because llama.cpp needs flash attention for a quantized V cache. Entries are joined per context. A context missing either half is recorded as `error` with a specific message instead of being silently dropped. Model size, parameter count, model type, backend and build number come from llama-bench's own output. `llama-bench` measures a single sequence, so specs are validated to use `batch_sizes: [1]`.

### 6.6 Provenance on every row

| Field | Source |
|---|---|
| `engine`, `engine_version` | `vllm.__version__`; llama.cpp `b<build_number>-<commit>` |
| `gpu`, `gfx_arch`, `gpu_vram_gb` | `torch.cuda.get_device_properties` (`gcnArchName`), falling back to parsing `rocminfo` |
| `rocm_version` | `/opt/rocm/.info/version` |
| `torch_version`, `hip_version` | `torch.__version__`, `torch.version.hip` |
| `env` | The spec's environment block |
| `harness_commit` | `git rev-parse --short HEAD` |
| `measured_at` | UTC timestamp written by the parent |
| `os`, `python` | `platform` module |

Out-of-memory classification matches `out of memory`, `hipErrorOutOfMemory`, or `oom` as a whole word. The word-boundary check prevents false positives such as "room".

### 6.7 The MI300X core matrix

`bench/sweeps/mi300x_vllm_core.json`:

| Dimension | Values | Why |
|---|---|---|
| Models | Qwen2.5 0.5B, 1.5B, 3B, 7B, 14B, 32B, 72B; Qwen3-30B-A3B | Continuity with the v1 dataset (same Qwen2.5 family), a size ladder for scaling laws, and one Mixture-of-Experts model. All ungated, so no access token is needed. |
| Weights | BF16, FP8 (quantized on load) | FP8 is MI300X's headline inference format |
| KV cache | auto (BF16), FP8 | KV precision decides long-context capacity |
| Context | 512, 2048, 8192, 32768 | Short chat through long-document workloads |
| Batch | 1, 8, 32, 64 | Single-user latency through serving throughput |
| Engine env | `VLLM_ROCM_USE_AITER=1` | Representative of tuned MI300X deployments |

This comes to 32 groups and up to 512 points; `--dry-run` prints the full plan. A 72B BF16 model (~145 GB of weights) fits on one 192 GB MI300X with a small KV cache. The capacity guard records which large-batch, long-context points do not fit instead of producing misleading timings.

### 6.8 Testing strategy

All 16 tests in `bench/tests/test_bench.py` run without a GPU:

- **Formulas:** the decode rate cancels prefill time; a degenerate run yields no decode number; error classification has no false positives.
- **Spec expansion:** group count, context capping by `max_context`, per-model overrides, env and engine-arg merging, llama.cpp validation errors.
- **Resume:** only missing points form the pending group; `--retry-errors` reopens failed points; the last row per key wins.
- **Engine adapters:** the vLLM `engine_kwargs` mapping, the llama-bench command lines, and parsing a llama-bench JSON fixture, including a missing-context case.
- **End-to-end with real child processes** using the fake engine: a full run followed by a no-op resume; a simulated crash mid-group that records the crash point, after which a second run finishes the rest; out-of-memory points recorded and not retried; `--dry-run` writes nothing; summary CSV output.

### 6.9 Known limitations

- **Not yet run on real hardware.** The harness has been tested against the fake engine and llama-bench fixtures only. vLLM's Python API changes often, so the first MI300X smoke run (`bench/sweeps/smoke_vllm.json`) is the real validation. Expected friction points: the `prompt_token_ids` prompt format, `use_tqdm`, and the internal path to the cache config. The last is wrapped in a best-effort fallback.
- **Offline engine mode.** The vLLM runner measures the offline `LLM.generate` path with all requests submitted at once. It does not measure online serving with request arrival patterns; that would need a server-mode runner.
- **TTFT includes one decode step**, as described in §6.4.
- **Single GPU.** Tensor-parallel configurations are possible through `engine_args` but are not part of the core matrix.

---

## 7. Research survey: where new inference work can matter on AMD hardware

We surveyed recent (2026) papers to decide where to aim research beyond benchmarking. Findings were taken from the papers' abstracts and summaries and still need full-text verification.

| Direction | Key papers | Assessment |
|---|---|---|
| NPU + iGPU co-execution on Ryzen AI | [HeteroMosaic](https://arxiv.org/abs/2607.12839): up to 2.05× over llama.cpp and 45% less energy on Ryzen AI 350 / HX 370 / Max+ 395, using a heterogeneous roofline scheduler. [TileFuse](https://arxiv.org/html/2606.11357): the NPU beats the iGPU on some chips and loses on others. | Strong fit for this project's roofline model and hardware detection, but needs Ryzen AI hardware |
| Hardware-aware speculative decoding | [SpecSearch](https://arxiv.org/html/2611.22296), [quantized draft KV cache](https://arxiv.org/abs/2611.20565), [Lossless but Not Free](https://arxiv.org/pdf/2607.17283) | Promising on MI300X: 192 GB holds the draft model, target model and a large KV cache on one GPU. Measurable with this harness. |
| Instinct kernel optimization | [AsmEvo](https://arxiv.org/html/2608.20711v1), [AMDKernelVault](https://arxiv.org/html/2609.12471), [Architecture-Aware Inference on AMD Instinct](https://arxiv.org/html/2603.10031v1) | Active area with well-resourced teams; harder for an independent project to add something new |

**Decision:** do not write a new inference engine. Adoption comes from adding the missing piece to engines people already run. The chosen order:

1. **Measure:** run the core matrix on MI300X and publish it as an open dataset.
2. **Recalibrate:** retrain and validate the predictor against engine-level data, using `kv_capacity_tokens` to check the memory model.
3. **Report upstream:** turn crashes and anomalies found during sweeps into reproducible bug reports and fixes for vLLM and ROCm.
4. **Extract:** publish the fit and speed engine as a standalone npm/pip library that other local-LLM tools can call.
5. **Research:** speculative decoding tuned for MI300X inside vLLM, evaluated with this harness.

---

## 8. Reproducing the work

```bash
# CI-equivalent checks, from the repository root
(cd amd-llm-lab-desktop/desktop && npm ci && npm run typecheck && npm test)
(cd backend && pip install -r requirements.txt && python -m pytest -q)
(cd dashboard && npm ci && npm run lint && npx tsc --noEmit)
python -m pytest bench/tests -q

# Benchmarks on a ROCm GPU: see bench/README.md for the container command
python -m bench.sweep run bench/sweeps/smoke_vllm.json --out bench/results/smoke.jsonl -v
python -m bench.sweep run bench/sweeps/mi300x_vllm_core.json --out bench/results/mi300x_vllm_core.jsonl
python -m bench.sweep summary bench/results/mi300x_vllm_core.jsonl --csv bench/results/mi300x_vllm_core.csv
```

---

## 9. Change log

| Commit | Branch | Change |
|---|---|---|
| `4d715e2` | `chore/repo-cleanup-and-ci` | Remove duplicate trees, add PR CI, fix contributor docs, ignore media, add affiliation notice |
| `f40404d` | `feat/engine-bench` (stacked on the above) | Add the `bench/` harness, sweep specs, 16 tests, and a CI job |
| — | `feat/engine-bench` | This document |

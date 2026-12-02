import csv
import json

import pytest

from bench import sweep
from bench.engines import llamacpp_engine, vllm_engine
from bench.metrics import summarize
from bench.schema import classify_error


def spec(**over):
    base = {"name": "t", "engine": "fake", "output_tokens": 16, "repeats": 1, "warmups": 0,
            "contexts": [512, 2048, 8192], "batch_sizes": [1, 8], "weights": ["bf16"],
            "kv_cache_dtype": ["auto"], "models": [{"id": "org/a", "max_context": 4096}]}
    base.update(over)
    return base


# ---------------------------------------------------------------- metrics
def test_decode_rate_cancels_prefill_time():
    m = summarize([1.0, 1.2, 1.1], [3.1, 3.0, 3.2], ctx=1000, batch=4, out=101)
    assert m["ttft_s"] == 1.1
    assert m["e2e_latency_s"] == 3.1
    assert m["decode_tok_s"] == pytest.approx(100 * 4 / 2.0)
    assert m["decode_tok_s_per_seq"] == pytest.approx(50.0)
    assert m["prefill_tok_s"] == pytest.approx(4000 / 1.1, rel=1e-3)


def test_no_decode_rate_when_full_run_is_not_slower():
    assert summarize([2.0], [1.9], ctx=10, batch=1, out=50)["decode_tok_s"] is None


def test_classify_error():
    assert classify_error("torch.OutOfMemoryError: HIP out of memory. Tried to allocate") == "oom"
    assert classify_error("hipErrorOutOfMemory") == "oom"
    assert classify_error("KeyError: 'rope_scaling'") == "error"
    assert classify_error("loading room config") == "error"


# ---------------------------------------------------------------- spec expansion
def test_expand_groups_and_context_cap():
    groups = sweep.expand(spec(weights=["bf16", "fp8"], kv_cache_dtype=["auto", "fp8"]), "abc123")
    assert len(groups) == 4
    assert all(g["contexts"] == [512, 2048] for g in groups)  # 8192 > max_context
    assert groups[0]["point_base"]["harness_commit"] == "abc123"
    assert len(sweep.group_keys(groups[0])) == 4


def test_model_overrides_and_env_merge():
    s = spec(env={"A": "1"}, engine_args={"x": 1},
             models=[{"id": "org/a", "weights": ["fp8"], "env": {"B": "2"}, "engine_args": {"y": 2}}])
    (g,) = sweep.expand(s)
    assert g["weights"] == "fp8"
    assert g["env"] == {"A": "1", "B": "2"} and g["point_base"]["env"] == {"A": "1", "B": "2"}
    assert g["engine_args"] == {"x": 1, "y": 2}


def test_llamacpp_spec_validation():
    with pytest.raises(ValueError, match="path"):
        sweep.expand(spec(engine="llama.cpp", batch_sizes=[1]))
    with pytest.raises(ValueError, match="one sequence"):
        sweep.expand(spec(engine="llama.cpp", models=[{"id": "m", "path": "/m.gguf"}]))


def test_resume_only_runs_missing_points():
    (g,) = sweep.expand(spec())
    keys = sweep.group_keys(g)
    rows = [dict(zip(["engine", "model", "weights", "kv_cache_dtype", "context_tokens", "batch_size",
                      "output_tokens"], k.split("|")), outcome="ok") for k in keys[:3]]
    for r in rows:
        r["context_tokens"], r["batch_size"], r["output_tokens"] = int(r["context_tokens"]), int(r["batch_size"]), 16
    done = sweep.finished(rows, retry_errors=False)
    p = sweep.pending_group(g, done)
    assert p["contexts"] == [2048] and p["batch_sizes"] == [8]
    assert sweep.pending_group(g, set(keys)) is None


def test_retry_errors_reopens_failed_points():
    row = {"engine": "fake", "model": "m", "weights": "bf16", "kv_cache_dtype": "auto",
           "context_tokens": 1, "batch_size": 1, "output_tokens": 1, "outcome": "error"}
    assert sweep.finished([row], retry_errors=False)
    assert not sweep.finished([row], retry_errors=True)
    assert sweep.finished([row, {**row, "outcome": "ok"}], retry_errors=True)


# ---------------------------------------------------------------- engines (no GPU needed)
def test_vllm_engine_kwargs():
    (g,) = sweep.expand(spec(engine="vllm", weights=["fp8"], kv_cache_dtype=["fp8"],
                             engine_args={"gpu_memory_utilization": 0.85}))
    kw = vllm_engine.engine_kwargs(g)
    assert kw["quantization"] == "fp8" and kw["kv_cache_dtype"] == "fp8"
    assert kw["dtype"] == "bfloat16" and kw["enable_prefix_caching"] is False
    assert kw["max_model_len"] == 2048 + 16 + 8 and kw["gpu_memory_utilization"] == 0.85
    (g16,) = sweep.expand(spec(engine="vllm", weights=["fp16"]))
    assert "quantization" not in vllm_engine.engine_kwargs(g16) and "kv_cache_dtype" not in vllm_engine.engine_kwargs(g16)


def llama_group(**over):
    (g,) = sweep.expand(spec(engine="llama.cpp", batch_sizes=[1], kv_cache_dtype=["q8_0"],
                             models=[{"id": "m-GGUF", "weights": "Q4_K_M", "path": "/m.gguf"}], **over))
    return g


def test_llamacpp_commands():
    pre, dec = llamacpp_engine.commands(llama_group())
    assert pre[:5] == ["llama-bench", "-p", "512,2048,8192", "-n", "0"]
    assert dec[:7] == ["llama-bench", "-p", "0", "-n", "16", "-d", "512,2048,8192"]
    assert "-ctk" in pre and "q8_0" in pre and "-fa" in pre


FIXTURE = [
    {"build_commit": "abc", "build_number": 6000, "model_type": "qwen2 7B Q4_K - Medium", "model_size": 4683000000,
     "model_n_params": 7615616512, "backends": "ROCm", "n_prompt": 512, "n_gen": 0, "n_depth": 0,
     "avg_ts": 9000.0, "stddev_ts": 50.0},
    {"n_prompt": 2048, "n_gen": 0, "n_depth": 0, "avg_ts": 8000.0, "stddev_ts": 40.0},
    {"n_prompt": 0, "n_gen": 16, "n_depth": 512, "avg_ts": 120.0, "stddev_ts": 1.0},
    {"n_prompt": 0, "n_gen": 16, "n_depth": 2048, "avg_ts": 110.0, "stddev_ts": 1.0},
]


def test_llamacpp_parse_joins_prefill_and_decode():
    rows = llamacpp_engine.parse(FIXTURE, llama_group())
    by_ctx = {r["context_tokens"]: r for r in rows}
    assert by_ctx[512]["prefill_tok_s"] == 9000.0 and by_ctx[512]["decode_tok_s"] == 120.0
    assert by_ctx[2048]["ttft_s"] == pytest.approx(2048 / 8000)
    assert by_ctx[512]["params_b"] == pytest.approx(7.616, abs=1e-3)
    assert by_ctx[8192]["outcome"] == "error" and "prefill" in by_ctx[8192]["error"]


# ---------------------------------------------------------------- end to end with real child processes
def run(tmp_path, s, *extra):
    spec_file = tmp_path / "spec.json"
    spec_file.write_text(json.dumps(s))
    out = tmp_path / "out.jsonl"
    assert sweep.main(["run", str(spec_file), "--out", str(out), *extra]) == 0
    return out, sweep.load_rows(out)


def test_end_to_end_run_then_resume_is_a_no_op(tmp_path):
    out, rows = run(tmp_path, spec())
    assert [r["outcome"] for r in rows] == ["ok"] * 4
    assert all(r["measured_at"] and r["spec"] == "t" for r in rows)
    _, again = run(tmp_path, spec())
    assert len(again) == 4


def test_crash_records_the_point_and_resume_finishes_the_rest(tmp_path):
    crashing = spec(engine_args={"crash_after": 1})
    _, rows = run(tmp_path, crashing)
    assert [r["outcome"] for r in rows] == ["ok", "oom"]
    assert "simulated" in rows[1]["error"]
    _, rows = run(tmp_path, spec())  # same points, no crash this time
    assert sorted(r["outcome"] for r in rows) == ["ok", "ok", "ok", "oom"]


def test_oom_point_is_recorded_and_not_retried(tmp_path):
    _, rows = run(tmp_path, spec(engine_args={"oom_batch": 8}))
    assert sorted(r["outcome"] for r in rows) == ["ok", "ok", "oom", "oom"]


def test_dry_run_writes_nothing(tmp_path):
    out, rows = run(tmp_path, spec(), "--dry-run")
    assert rows == []


def test_summary_csv(tmp_path, capsys):
    out, _ = run(tmp_path, spec())
    csv_path = tmp_path / "s.csv"
    assert sweep.main(["summary", str(out), "--csv", str(csv_path)]) == 0
    assert "| org/a | bf16 | auto | 512 | 1 |" in capsys.readouterr().out
    with open(csv_path, newline="", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 4

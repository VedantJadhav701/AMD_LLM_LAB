"""Result rows and provenance for engine-level benchmarks.

One row = one (engine, model, weights, kv cache dtype, context, batch, output tokens) point.
Rows are written as JSON lines so a crashed sweep keeps everything measured before the crash.
"""

from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
ROW_PREFIX = "@@ROW "  # child processes print rows with this prefix so engine logs never parse as data


def point_key(engine: str, model: str, weights: str, kv: str, ctx: int, batch: int, out: int) -> str:
    return f"{engine}|{model}|{weights}|{kv}|{ctx}|{batch}|{out}"


def row_key(row: dict[str, Any]) -> str:
    return point_key(row["engine"], row["model"], row["weights"], row["kv_cache_dtype"],
                     row["context_tokens"], row["batch_size"], row["output_tokens"])


def classify_error(text: str) -> str:
    t = text.lower()
    if "out of memory" in t or "hiperroroutofmemory" in t or re.search(r"\boom\b", t):
        return "oom"
    return "error"


def _run(cmd: list[str]) -> str:
    if not shutil.which(cmd[0]):
        return ""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def rocm_version() -> str | None:
    for p in ("/opt/rocm/.info/version", "/opt/rocm/.info/version-dev"):
        f = Path(p)
        if f.exists():
            return f.read_text().strip()
    return None


def gpu_info() -> dict[str, Any]:
    """GPU name, gfx architecture and VRAM. Tries torch first, then rocminfo."""
    info: dict[str, Any] = {}
    try:
        import torch  # noqa: PLC0415

        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            info["gpu"] = props.name
            info["gpu_vram_gb"] = round(props.total_memory / 1e9, 1)
            arch = getattr(props, "gcnArchName", None)
            if arch:
                info["gfx_arch"] = arch.split(":")[0]
            info["torch"] = torch.__version__
            info["hip"] = getattr(torch.version, "hip", None)
    except Exception:  # torch missing or broken: fall back to rocminfo
        pass
    if "gfx_arch" not in info or "gpu" not in info:
        text = _run(["rocminfo"])
        if text:
            name = re.search(r"Marketing Name:\s*(AMD .+)", text)
            arch = re.search(r"Name:\s*(gfx\d+\w*)", text)
            if name and "gpu" not in info:
                info["gpu"] = name.group(1).strip()
            if arch and "gfx_arch" not in info:
                info["gfx_arch"] = arch.group(1)
    return info


def provenance(engine: str, engine_version: str | None) -> dict[str, Any]:
    hw = gpu_info()
    return {
        "engine": engine,
        "engine_version": engine_version,
        "gpu": hw.get("gpu"),
        "gfx_arch": hw.get("gfx_arch"),
        "gpu_vram_gb": hw.get("gpu_vram_gb"),
        "rocm_version": rocm_version(),
        "torch_version": hw.get("torch"),
        "hip_version": hw.get("hip"),
        "os": platform.platform(),
        "python": platform.python_version(),
    }


def emit(row: dict[str, Any]) -> None:
    print(ROW_PREFIX + json.dumps(row, sort_keys=True), flush=True)

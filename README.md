# ⚡ AMD LLM Lab

<p align="center">
  <img src="dashboard/public/favicon.svg" width="96" height="96" alt="AMD LLM Lab Logo" />
</p>

<h3 align="center">Understand LLM Inference Performance Before You Run The Model.</h3>

<p align="center">
  <strong>An open-source research platform, physics-based memory calculator, model advisor, and community benchmark hub for AMD Instinct™ MI300X, Radeon™ GPUs, and hardware optimization.</strong>
</p>

<p align="center"><sub><em>Independent community project. Not affiliated with, sponsored or endorsed by Advanced Micro Devices, Inc.</em></sub></p>

<p align="center">
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB"><img src="https://img.shields.io/github/stars/VedantJadhav701/AMD_LLM_LAB?style=social" alt="GitHub Stars"></a>
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB/network/members"><img src="https://img.shields.io/github/forks/VedantJadhav701/AMD_LLM_LAB?style=social" alt="GitHub Forks"></a>
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB/releases/latest"><img src="https://img.shields.io/github/v/release/VedantJadhav701/AMD_LLM_LAB?color=00c2de&style=flat-square" alt="Latest Release"></a>
  <a href="https://amd-llm-lab.vercel.app/"><img src="https://img.shields.io/badge/Live%20Demo-amd--llm--lab.vercel.app-00c2de?logo=vercel&style=flat-square" alt="Live Demo"></a>
  <a href="https://vedantjadhav.hashnode.dev/amd-llm-lab"><img src="https://img.shields.io/badge/Article-Hashnode-2962ff?logo=hashnode&style=flat-square" alt="Technical Breakdown"></a>
  <a href="https://rocm.docs.amd.com/"><img src="https://img.shields.io/badge/Hardware-AMD%20ROCm%20%7C%20MI300X-ed1c24?logo=amd&style=flat-square" alt="AMD ROCm"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square" alt="MIT License"></a>
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB/actions/workflows/ci.yml"><img src="https://github.com/VedantJadhav701/AMD_LLM_LAB/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
</p>

<p align="center">
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB/releases/latest"><strong>⚡ Download Desktop App (v0.2.0)</strong></a> &nbsp;|&nbsp;
  <a href="https://amd-llm-lab.vercel.app/"><strong>🌐 Live Web Demo</strong></a> &nbsp;|&nbsp;
  <a href="https://vedantjadhav.hashnode.dev/amd-llm-lab"><strong>📝 Technical Breakdown</strong></a> &nbsp;|&nbsp;
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB"><strong>💻 GitHub Repository</strong></a>
</p>

---

## 🚀 Desktop Application (Windows & macOS)

<p align="center">
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB/releases/latest"><img src="https://img.shields.io/badge/Download-Windows%20Installer%20(.exe)-blue?logo=windows&style=for-the-badge" alt="Download Windows"></a>
  &nbsp;&nbsp;
  <a href="https://github.com/VedantJadhav701/AMD_LLM_LAB/releases/latest"><img src="https://img.shields.io/badge/Download-macOS%20DMG%20(M1--M4%20%26%20Intel)-black?logo=apple&style=for-the-badge" alt="Download macOS"></a>
</p>

AMD LLM Lab includes a native cross-platform desktop application built with Electron 44, React 19, TypeScript, and Vite:

- 📥 **In-App Hugging Face GGUF Downloader**: Download any quantized model directly with automatic Hugging Face discovery, disk space verification, real-time speed metrics, and atomic file saves.
- 🎛️ **Fit Studio & Ladder Comparison**: Compare bit levels (FP16 down to 1-bit / `IQ1_S`), memory fit levels (*Fits, Fits Slowly, or Not on this laptop*), and tok/s speed predictions before downloading.
- 💾 **Local Model Library**: Automatically inspects and lists all downloaded models from `AppData\Roaming\AMD LLM Lab\models` with one-click folder reveal.
- 💬 **One-Click Engine Bridge & Chat**: Directly import any downloaded GGUF file into Ollama in seconds (`FROM "path/to/model.gguf"`) or connect to LM Studio, llama.cpp server, and AMD Lemonade.
- 🔍 **Native Hardware Probing**: Accurately detects AMD Ryzen APUs, Radeon discrete GPUs, Ryzen AI NPUs, Apple Silicon M1–M4 Unified Memory, and NVIDIA hardware.

### 📸 Desktop Application Tour

<p align="center">
  <img src="public/app_overview.png" width="92%" alt="App Overview" />
</p>
<p align="center">
  <em>Overview Dashboard: Hardware profiling, memory bandwidth metrics, and top model recommendations.</em>
</p>

<br />

| Fit Studio & In-App Downloader | Can I Run It? Budget Diagnostics |
| :---: | :---: |
| <img src="public/fitstudio.png" width="100%" alt="Fit Studio" /> | <img src="public/can_i_run_it.png" width="100%" alt="Can I Run It" /> |
| *Fit Studio: Compare quants from FP16 down to 1-bit and stream directly.* | *Can I Run It: Deep VRAM budget breakdown and token throughput.* |

| Local Chat & Ollama / LM Studio | Benchmark History & Calibration |
| :---: | :---: |
| <img src="public/chat_interface.png" width="100%" alt="Chat Interface" /> | <img src="public/history.png" width="100%" alt="Benchmark History" /> |
| *Chat Interface: Formatted responses, live tok/s stats, and model library.* | *History: Track past local runs and calibrated performance.* |

---

## 🌟 Overview

**AMD LLM Lab** is an open-source, independent research project designed to help AI developers, machine learning engineers, and system architects optimize Large Language Model (LLM) inference.

Model parameter size is only the beginning—**precision (FP16, INT8, INT4), context length, batch size, and inference backend (`vLLM`, `TGI`, `TRT-LLM`)** completely shift the operating envelope. 

AMD LLM Lab answers critical infrastructure questions before executing costly runs:
- 💡 *"I have a 4GB, 8GB, 24GB, or 192GB GPU. Which model and quantization precision should I run?"*
- 📐 *"Will a 70B parameter model at 16,384 context tokens fit inside my VRAM budget?"*
- 📊 *"What generation speed (tokens/sec) and peak memory footprint can I expect on AMD Instinct MI300X or Radeon GPUs?"*

---

## ✨ Key Features

### 🔮 1. Model Advisor (*"What Should I Run?"*)
Input your GPU VRAM size (from 4GB consumer cards to 192GB+ accelerators), memory bandwidth, and primary goal:
- **Run the Biggest Model**: Maximizes parameter count while keeping VRAM footprint within safety thresholds.
- **Fastest Decode Throughput**: Prioritizes high generation tokens/second using bandwidth roofline models and measured community benchmarks.
- **Maximum Context Window**: Optimizes KV-cache allocation for long-context applications (up to 131k tokens).

### 📐 2. Memory Fit Calculator (*"Will It Fit?"*)
An analytic physics engine that calculates exact memory requirements for any Hugging Face model repository or custom model spec:
$$\text{Total VRAM} = \text{Weights GB} + \text{KV Cache GB} + \text{Runtime Overhead GB}$$
- Calculates weight size across **BF16, FP16, INT8, INT4, and INT2** precisions.
- Dynamically scales runtime allocator overhead (`0.4 GB` for 4GB GPUs up to `2.5 GB` for enterprise accelerators).
- Evaluates maximum sequence context ceiling and memory bandwidth roofs.

### 🏆 3. Community Benchmark Hub & Leaderboard
- A public, open benchmark repository ranking real LLM runs from AMD GPUs.
- Measures memory in three distinct phases: **load peak VRAM**, **steady-state VRAM**, and **run peak VRAM**.
- Includes the `rocm_bench.py` CLI tool so anyone running an AMD GPU can measure and submit performance runs.

### 📊 4. Empirical MI300X Benchmark Dataset
- 57+ direct observations on **AMD Instinct MI300X (192 GB HBM3)**.
- Covers parameter sizes from 0.5B to 70B+, context lengths up to 32,768 tokens, and multiple inference stacks.
- Retains full provenance: observations are explicitly labeled `MEASURED`, while machine learning regressors provide `ESTIMATED` predictions with held-out MAE error metrics.

### 💻 5. Local System Hardware Probe
- Automatically detects local GPU VRAM, system RAM, CPU cores, ROCm drivers, and OS platform details via FastAPI.
- All hardware probes run strictly locally; no system telemetry leaves your machine.

### 🎨 6. Responsive Design System
- High-contrast dark canvas, white typography, electric cyan accents (`#00c2de`), square 1px rules, and multiple themes.
- Features a **Three.js 3D glass refraction cube** hero visualization, embedded vintage **Meridian** video stage, bright cream mode toggle (`data-theme="light"`), and responsive mobile layout.

---

## 📂 Repository Layout

```text
AMD_LLM_LAB/
├── backend/                  # FastAPI Application & Machine Learning Engine
│   ├── api/
│   │   └── main.py           # REST API routes (/health, /benchmarks, /predict, /recommend, /fit, /advise, /hub)
│   ├── src/
│   │   ├── advisor.py        # Model recommendation engine & goal-based sorter
│   │   ├── fit.py            # Physics memory fit calculator (weights + KV cache)
│   │   ├── hub.py            # SQLite community benchmark hub & leaderboard router
│   │   ├── predictor.py      # Ridge & Random Forest ML performance regressors
│   │   ├── recommender.py    # Constraint-driven hardware allocation logic
│   │   ├── estimator.py      # System feasibility probe & GPU fit classifier
│   │   └── schemas.py        # Pydantic validation contracts
│   ├── data/
│   │   ├── amd_llm_lab_master.csv  # 57 empirical MI300X direct observations
│   │   └── hub.sqlite        # SQLite community benchmark database
│   ├── tests/                # Pytest test suite (run in CI)
│   └── rocm_bench.py         # Standalone ROCm GPU benchmarking CLI tool
├── bench/                    # vLLM / llama.cpp benchmark harness for ROCm GPUs (see bench/README.md)
├── dashboard/                # Next.js 16 App Router Interface
│   ├── app/
│   │   ├── page.tsx          # Public Landing Page with video background & setup guide
│   │   ├── lab/              # Interactive Research Workspace
│   │   ├── advisor/          # Model Advisor ("What should I run?")
│   │   ├── fit/              # Memory Fit Calculator ("Will it fit?")
│   │   ├── hub/              # Community Leaderboard & Benchmark Submissions
│   │   ├── benchmarks/       # Master Benchmark Dataset Explorer
│   │   ├── device/           # Local Hardware Probe
│   │   ├── predictor/        # ML Predictor Tool
│   │   ├── recommender/      # Hardware Budget Recommender
│   │   ├── quantization/     # Precision Format Analysis
│   │   ├── analytics/        # Model Scaling Charts
│   │   └── globals.css       # Master responsive CSS & theme design tokens
│   ├── components/           # UI primitives (Panel, StatTile, Badges, Shell)
│   ├── lib/
│   │   ├── hub-api.ts        # Typed API client with client-side fallback engine
│   │   ├── gpus.ts           # GPU specification database (AMD & NVIDIA)
│   │   └── api.ts            # Core API client & endpoint bindings
│   └── public/               # Three.js scripts, SVG icons, and static dataset snapshots
└── index.html                # Standalone single-file Meridian vintage landing section
```

---

## 🚀 Quick Start Guide

### 1. Clone the Repository
```bash
git clone https://github.com/VedantJadhav701/AMD_LLM_LAB.git
cd AMD_LLM_LAB
```

### 2. Start the Backend API (FastAPI)
```bash
cd backend

# Create and activate a Python virtual environment (Python 3.11 recommended)
python -m venv .venv

# On Windows:
.venv\Scripts\Activate.ps1
# On macOS/Linux:
source .venv/bin/activate

# Install requirements
pip install -r requirements.txt

# Start FastAPI server on port 8000
uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```
> 💡 Interactive API documentation will be available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### 3. Start the Frontend Dashboard (Next.js)
In a second terminal window from the repository root:

```bash
cd dashboard

# Install Node dependencies
npm install

# Start Next.js development server
npm run dev
```
> 🌐 Open [http://localhost:3000](http://localhost:3000) in your browser. The dashboard automatically connects to the FastAPI backend service.

---

## 🏎️ Benchmark Your Own AMD GPU

You can run benchmarks on your own machine using the standalone CLI benchmark script:

```bash
# Install PyTorch for ROCm and Transformers
pip install torch transformers

# Run a benchmark for Qwen 2.5 1.5B
python backend/rocm_bench.py --model Qwen/Qwen2.5-1.5B-Instruct --contexts 512,2048

# Inspect the generated result JSON, then share it with the community hub:
python backend/rocm_bench.py --model Qwen/Qwen2.5-1.5B-Instruct --contexts 512,2048 --submit --api http://127.0.0.1:8000
```

---

## 🌐 Deploying to Vercel

To host the public landing page, model advisor, and static benchmark views on Vercel:

1. Push your repository to GitHub (`VedantJadhav701/AMD_LLM_LAB`).
2. Import the repository into [Vercel](https://vercel.com).
3. Set **Root Directory** to `dashboard`.
4. In **Project Settings** $\rightarrow$ **Build & Development Settings**, turn **ON**: `Include source files outside of Root Directory in the Build Step`.
5. Click **Deploy**.
> ℹ️ *The frontend features built-in client-side physics fallbacks for `/fit` and `/advisor`, ensuring full functionality even on static serverless deployments.*

---

## ⚙️ Environment Variables

| Variable | Description | Default |
| :--- | :--- | :--- |
| `NEXT_PUBLIC_API_URL` | Frontend URL pointing to FastAPI backend | `http://127.0.0.1:8000` |
| `AMD_LLM_LAB_DB` | SQLite path for the community hub database | `backend/data/hub.sqlite` |
| `AMD_LLM_LAB_CORS_ORIGINS` | Allowed CORS origins | `*` |
| `AMD_LLM_LAB_SUBMIT_LIMIT` | Max benchmark submissions per IP per hour | `60` |
| `AMD_LLM_LAB_ADMIN_TOKEN` | Admin token for maintainer verification | `None` |
| `HF_TOKEN` | Hugging Face token for accessing gated repositories | `None` |

---

## 🧪 Testing & Verification

Run the backend test suite:
```bash
cd backend
pytest -q
```

Build the Next.js production bundle:
```bash
cd dashboard
npm run build
```

---

## 📚 Documentation & Community Health

We maintain a complete, transparent open-source governance suite:

| Document | Purpose |
| :--- | :--- |
| [🏛️ **ARCHITECTURE.md**](ARCHITECTURE.md) | Technical architecture, user journey flow, and closed-form physics engine math |
| [🤝 **CONTRIBUTING.md**](CONTRIBUTING.md) | Dev setup, testing workflows, PR guidelines, and adding new models |
| [🗺️ **ROADMAP.md**](ROADMAP.md) | Upcoming features, ROCm 6.x native probing, and multi-GPU tensor parallel plans |
| [📜 **CODE_OF_CONDUCT.md**](CODE_OF_CONDUCT.md) | Community standards and pledge (Contributor Covenant 2.1) |
| [🔒 **SECURITY.md**](SECURITY.md) | Local loopback isolation, vulnerability disclosure, and privacy architecture |
| [💬 **SUPPORT.md**](SUPPORT.md) | Frequently asked questions, hardware calibration guide, and discussion channels |
| [📄 **LICENSE**](LICENSE) | Permissive open-source MIT License |
| [🔖 **CITATION.cff**](CITATION.cff) | Citation file for academic papers and machine learning publications |

---

## ⭐ Show Your Support

If you find AMD LLM Lab useful, please consider giving it a **Star on GitHub**! It helps the project gain visibility, attract open-source contributors, and expand AMD hardware inference support.

<p align="center">
  <a href="https://star-history.com/#VedantJadhav701/AMD_LLM_LAB&Date">
    <img src="https://api.star-history.com/svg?repos=VedantJadhav701/AMD_LLM_LAB&type=Date" width="750" alt="Star History Chart" />
  </a>
</p>

---

## 🔗 Links & Resources

- 🌐 **Live Demo Platform**: [amd-llm-lab.vercel.app](https://amd-llm-lab.vercel.app/)
- 📝 **Technical Breakdown Article**: [vedantjadhav.hashnode.dev/amd-llm-lab](https://vedantjadhav.hashnode.dev/amd-llm-lab)
- 💻 **GitHub Repository**: [github.com/VedantJadhav701/AMD_LLM_LAB](https://github.com/VedantJadhav701/AMD_LLM_LAB)
- 📦 **Latest Desktop Releases**: [Releases Page](https://github.com/VedantJadhav701/AMD_LLM_LAB/releases/latest)

---

## ⚖️ Disclaimer & License

- **License**: Distributed under the **MIT License**. See [LICENSE](LICENSE) for details.
- **Disclaimer**: *AMD LLM Lab is an independent open-source research project and is not an official product of Advanced Micro Devices, Inc. AMD, Instinct, ROCm, Radeon, and the AMD logo are trademarks of Advanced Micro Devices, Inc.*

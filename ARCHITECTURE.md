# 🏛️ AMD LLM Lab — Architecture & Execution Guide

This document provides a comprehensive technical overview of **AMD LLM Lab**: its internal system architecture, the user journey flow, and the mathematical and physics-based models that power its memory and speed predictions.

---

## 📑 Table of Contents
1. [High-Level Architecture](#1-high-level-architecture)
2. [Core Subsystems](#2-core-subsystems)
   - [A. Presentation & UI Layer (Renderer)](#a-presentation--ui-layer-renderer)
   - [B. Secure IPC & Preload Isolation](#b-secure-ipc--preload-isolation)
   - [C. Desktop Backend (Electron Main Process)](#c-desktop-backend-electron-main-process)
   - [D. Core Analytical Engine (Pure Math & Physics)](#d-core-analytical-engine-pure-math--physics)
   - [E. Runtime Adapters (Inference Layer)](#e-runtime-adapters-inference-layer)
3. [User Flow & Lifecycle Journey](#3-user-flow--lifecycle-journey)
4. [How It Works Under the Hood](#4-how-it-works-under-the-hood)
   - [Analytical VRAM Equation](#analytical-vram-equation)
   - [KV Cache Sizing by Precision](#kv-cache-sizing-by-precision)
   - [Roofline Throughput Prediction (tok/s)](#roofline-throughput-prediction-toks)
   - [GPU vs. System RAM Split Modeling](#gpu-vs-system-ram-split-modeling)
   - [Safe Hugging Face Probing](#safe-hugging-face-probing)
   - [Dynamic Engine Import (Ollama Bridge)](#dynamic-engine-import-ollama-bridge)
5. [Security & Isolation Model](#5-security--isolation-model)
6. [Codebase Map](#6-codebase-map)

---

## 1. High-Level Architecture

AMD LLM Lab is built as a modular, layered desktop system with clear boundaries between the **presentation UI**, the **secure desktop process**, and a **pure TypeScript analytical physics engine**.

```mermaid
graph TD
    subgraph UI ["Presentation Layer (React 19 + TypeScript)"]
        CanRun["Can I Run It?"]
        FitStudio["Fit Studio & Downloader"]
        Lab["Lab & Interactive Chat"]
        Machine["Hardware & Diagnostics"]
        History["Benchmark History"]
        Theme["Theme Engine (Cream / White / Dark / Radeon)"]
    end

    subgraph IPC ["Security Boundary (Preload / contextBridge)"]
        ContextBridge["Typed IPC Bridge (InvokeMap & EventMap)"]
        LoopbackLock["Strict Loopback-Only Policy (127.0.0.1)"]
    end

    subgraph Main ["Electron Main Process (Node.js)"]
        HardwareProbe["Native Hardware Detector (GPU, VRAM, RAM, CPU)"]
        HFDownloader["Hugging Face Stream Downloader & Verifier"]
        RuntimeDiscover["Runtime Auto-Discovery (Ollama, LM Studio, etc.)"]
        Store["Local JSON Store (Settings, Calibrations, History)"]
    end

    subgraph Core ["Pure Analytical Engine (Zero External Dependencies)"]
        MemoryMath["Analytical VRAM & KV Cache Calculator"]
        SpeedMath["Roofline tok/s Throughput Predictor"]
        SplitPlanner["GPU / System RAM Layer Splitter"]
        Catalog["45+ Model Spec Catalog (DeepSeek, Llama, Qwen...)"]
    end

    subgraph Runtimes ["Local Model Runtimes (Loopback Ports)"]
        Ollama["Ollama (:11434)"]
        LMStudio["LM Studio (:1234)"]
        LlamaCpp["llama.cpp server (:8080)"]
    end

    UI --> ContextBridge
    ContextBridge --> LoopbackLock
    LoopbackLock --> Main
    Main --> Core
    Main --> Runtimes
```

---

## 2. Core Subsystems

### A. Presentation & UI Layer (Renderer)
- **Framework**: React 19 with Vite HMR and TypeScript.
- **Components**:
  - `CanRun.tsx`: Immediate diagnostic assessment for any model before downloading.
  - `FitStudio.tsx`: Precision quantization comparison ladder (`FP16` down to `IQ1_S`), streaming vs. local conversion selector, and live download progress bar.
  - `Lab.tsx`: Interactive benchmark suite, live token streaming chat, and local `.gguf` file manager with disk reclamation.
  - `Machine.tsx`: Real-time hardware telemetry, memory bandwidth probe readout, and Markdown/JSON profile exporter.
  - `History.tsx`: Historical benchmark tracker with 1-click **CSV** and **Markdown** table exports.
- **Theming**: Dynamic CSS custom-properties architecture supporting **Warm Cream**, **Studio White**, **Obsidian Dark**, and **AMD Radeon Red**.

### B. Secure IPC & Preload Isolation
- Strictly separates the renderer process from OS-level operations.
- `contextIsolation: true`, `nodeIntegration: false`.
- Defined entirely through bidirectional TypeScript contracts:
  - `InvokeMap`: Request/response methods (`decide:evaluate`, `download:start`, `models:delete`, etc.).
  - `EventMap`: Asynchronous streaming events (`chat:token`, `bench:progress`, `download:progress`).

### C. Desktop Backend (Electron Main Process)
- **Hardware Detection (`detect.ts`)**: Probes CPU topology, total/available RAM, memory read speed via micro-benchmarks, and dedicated GPU VRAM across AMD, Apple Silicon, and NVIDIA architectures.
- **Hugging Face Downloader (`hf.ts`)**: Resolves target GGUF quant branches, verifies disk capacity before starting, tracks byte chunks, and streams to `userData/models`.
- **Runtime Discovery (`runtime/`)**: Polls local loopback ports for Ollama, LM Studio, and llama.cpp instances.

### D. Core Analytical Engine (Pure Math & Physics)
Located in `src/core/`:
- Completely decoupled from Electron and Node APIs (runs anywhere: browser, node, tests).
- Computes closed-form arithmetic for weight sizes, KV cache allocation, memory bandwidth ceilings, and prompt/decode speeds.

### E. Runtime Adapters (Inference Layer)
- **Ollama Adapter**: Connects via HTTP REST, reads stream chunks, issues Modelfile creation from local GGUF paths (`FROM "..."`), and tracks TTFT (time-to-first-token) and generation tokens/sec.
- **OpenAI-Compatible Adapter**: Connects to LM Studio, llama.cpp server, and local inference gateways.

---

## 3. User Flow & Lifecycle Journey

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Desktop UI
    participant Main as Electron Main Process
    participant Core as Physics Engine
    participant HF as Hugging Face Hub
    participant Runtime as Local Runtime (Ollama/LM Studio)

    User->>UI: Launch AMD LLM Lab
    UI->>Main: Request Hardware Spec (machine:get)
    Main->>Main: Detect GPU, VRAM, RAM & Probe RAM Speed
    Main-->>UI: Return Hardware Profile
    
    User->>UI: Select Model & Target Context (e.g. Qwen2.5 7B @ 4k ctx)
    UI->>Core: Evaluate Quantization Options (decide:evaluate)
    Core-->>UI: Return Memory Breakdown & Verdicts (Fits / Splits / OOM)
    
    alt Strategy A: Fast Stream Ready-Made GGUF
        User->>UI: Click "Stream Ready-Made (Q4_K_M)"
        UI->>Main: Start Download (download:start)
        Main->>HF: Fetch Quantized GGUF File
        HF-->>Main: Stream Bytes with Progress Updates
        Main-->>UI: Emit download:progress (MB/s, %, ETA)
        Main->>Main: Save atomic file to models/ directory
    else Strategy B: Local Quantization Pipeline
        User->>UI: Choose "Download & Convert Locally"
        UI-->>User: Generate customized PowerShell / Bash conversion commands
    end

    User->>UI: Open in Lab
    UI->>Runtime: Import local GGUF into Ollama
    Runtime-->>UI: Model ready for inference
    
    User->>UI: Chat / Run Benchmark
    UI->>Runtime: Send prompt
    Runtime-->>UI: Stream tokens & generation timing metrics
    UI->>Main: Record calibration & save benchmark run
    
    User->>UI: Click "Export Markdown / CSV"
    UI-->>User: Formatted table copied to clipboard for GitHub/Reddit
```

---

## 4. How It Works Under the Hood

### Analytical VRAM Equation
Before touching any model file, AMD LLM Lab calculates the exact VRAM envelope using the physical closed-form formula:

$$\text{Total VRAM Budget (GiB)} = M_{\text{weights}} + M_{\text{kv}} + M_{\text{allocator\_overhead}}$$

Where:
- $M_{\text{weights}} = \text{Parameters} \times \frac{\text{Bits Per Weight}}{8} \times 1.05 \text{ (GGUF tensor metadata overhead)}$
- $M_{\text{kv}} = 2 \times n_{\text{layers}} \times n_{\text{kv\_heads}} \times d_{\text{head}} \times \text{Context Length} \times \text{Bytes Per Element}$
- $M_{\text{allocator\_overhead}}$ scales dynamically from $0.4\text{ GiB}$ on entry-level GPUs up to $2.5\text{ GiB}$ on enterprise accelerators (handling CUDA/HIP context, workspace buffers, and KV paging tables).

---

### KV Cache Sizing by Precision
The memory required by the attention Key-Value cache depends directly on chosen precision:

| KV Cache Precision | Bytes per Value | Savings vs FP16 |
| :--- | :---: | :---: |
| **FP16 / BF16** | $2.0\text{ bytes}$ | Baseline ($1.0\times$) |
| **Q8_0** | $1.0625\text{ bytes}$ | **~47% smaller cache** |
| **Q4_0** | $0.5625\text{ bytes}$ | **~72% smaller cache** |

This explains why a 70B model that cannot run at 16k context in FP16 can comfortably fit in memory when KV cache quantization (`Q8_0`) is enabled.

---

### Roofline Throughput Prediction (tok/s)
Generation (decode phase) is strictly memory-bandwidth bound because weights are streamed from memory once per token:

$$\text{Predicted tok/s} = \frac{\text{Memory Bandwidth (GB/s)}}{M_{\text{weights (GB)}} + M_{\text{kv (GB)}}}$$

When benchmark results are recorded in the Lab, the engine computes **effective achieved bandwidth** ($\text{GB/s}_{\text{eff}}$), replacing factory specifications with calibrated local hardware measurements.

---

### GPU vs. System RAM Split Modeling
When a model exceeds dedicated VRAM:
1. **Full VRAM Phase**: Layers fitting into dedicated VRAM execute at GPU memory bandwidth ($\sim 250 - 1000+\text{ GB/s}$).
2. **System RAM Split**: Overflow layers run on CPU/System RAM over the PCIe bus ($\sim 30 - 80\text{ GB/s}$).
3. **Pacing Penalty**: The combined throughput is determined by harmonic weighting of the layers, applying a bus synchronization penalty to reflect PCIe latency.

---

### Safe Hugging Face Probing
When a user pastes any custom Hugging Face model repository (e.g. `owner/model-name`):
- The app fetches only the remote `config.json` file ($\approx 2\text{ KB}$).
- It parses layer count, head count, hidden dimensions, and vocabulary size.
- **Model weights are never downloaded for inspection**, providing instant memory calculations with negligible bandwidth.

---

### Dynamic Engine Import (Ollama Bridge)
Once a `.gguf` file is saved to the local model library:
1. AMD LLM Lab generates an in-memory `Modelfile`:
   ```dockerfile
   FROM "C:\Users\...\AppData\Roaming\AMD LLM Lab\models\qwen2.5-7b-instruct-q4_k_m.gguf"
   TEMPLATE """..."""
   ```
2. Sends a `POST /api/create` request directly to Ollama over `http://127.0.0.1:11434`.
3. The model is registered immediately in Ollama and ready for live chat.

---

## 5. Security & Isolation Model

| Security Layer | Implementation |
| :--- | :--- |
| **Network Boundary** | Strict loopback-only communication (`127.0.0.1` / `::1`). Any outbound network call to unverified external runtime hosts is blocked. |
| **Context Isolation** | Electron `contextIsolation: true`, `nodeIntegration: false`. Preload exposes only explicitly typed IPC methods. |
| **File Sandbox** | File deletion and downloads are strictly restricted to `app.getPath("userData")/models`. Attempts to navigate parent paths (`../`) are rejected. |
| **Zero Silent Telemetry** | Hardware metrics and benchmarks are kept locally in `userData/lab-data.json`. Zero telemetry is dispatched without user initiation. |

---

## 6. Codebase Map

```
AMD_LLM_Lab/
├── ARCHITECTURE.md                  # System architecture & math documentation (this file)
├── CONTRIBUTING.md                  # Contributor workflow & guidelines
├── ROADMAP.md                       # Product vision & upcoming milestones
├── LICENSE                          # MIT open-source license
├── CITATION.cff                     # Academic citation specification
│
└── amd-llm-lab-desktop/desktop/
    ├── src/
    │   ├── core/                    # Pure TypeScript calculation engine
    │   │   ├── catalog.ts           # 45+ model specifications
    │   │   ├── decide.ts            # Recommendation & fit evaluation engine
    │   │   ├── memory.ts            # VRAM & KV equations
    │   │   ├── quants.ts            # Quantization schemes (bits, quality score)
    │   │   └── speed.ts             # Roofline throughput equations
    │   │
    │   ├── main/                    # Electron main process (Node.js)
    │   │   ├── detect.ts            # Native OS & GPU detection
    │   │   ├── hf.ts                # Hugging Face downloader & validator
    │   │   ├── ipc.ts               # Secure IPC channel dispatchers
    │   │   └── runtime/             # Adapters for Ollama, LM Studio, llama.cpp
    │   │
    │   ├── preload/                 # contextBridge isolation layer
    │   │   └── index.ts             # Exposed window.api interface
    │   │
    │   └── renderer/                # React 19 UI
    │       ├── pages/               # CanRun, FitStudio, Lab, Machine, History, Settings
    │       └── components/          # Visualizers, theme switcher, charts
    │
    └── tests/                       # Vitest unit & integration test suite (64+ tests)
```

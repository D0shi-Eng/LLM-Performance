<p align="center">
  <img src="docs/assets/banner.png" alt="LLM Performance Studio" width="100%">
</p>

<p align="center">
  <b>English</b> · <a href="README.ar.md">العربية</a>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Apache%202.0-blue"></a>
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6">
  <img alt="GPU" src="https://img.shields.io/badge/GPU-NVIDIA-76B900">
  <img alt="Python" src="https://img.shields.io/badge/python-3.13-3776AB">
  <img alt="UI" src="https://img.shields.io/badge/UI-React%2018%20%2B%20TypeScript-61DAFB">
  <img alt="Tests" src="https://img.shields.io/badge/tests-641%20py%20%C2%B7%2075%20unit%20%C2%B7%2023%20e2e-2ea44f">
  <img alt="Coverage" src="https://img.shields.io/badge/coverage-92%25-2ea44f">
</p>

# LLM Performance Studio

**A Windows desktop studio for people who run large language models locally on an NVIDIA GPU and also play games on the same machine.**

It launches and supervises `llama-server` (llama.cpp), watches every model server on the machine (llama.cpp, Ollama, LM Studio, any OpenAI-compatible server), measures performance with a method that refuses to call noise an improvement, tunes the launch options automatically, and gives you reversible control over the Windows and GPU settings that matter, plus a gaming mode that hands the GPU back while you play.

Everything runs on your machine. The app listens only on `127.0.0.1` and never sends your data anywhere. The one optional network feature is searching and downloading models from Hugging Face, and only when you ask for it.

---

## Contents

- [Highlights](#highlights)
- [Screenshots](#screenshots)
- [How it works](#how-it-works)
- [Download and install](#download-and-install)
- [First run](#first-run)
- [Security model](#security-model)
- [Testing](#testing)
- [Project layout](#project-layout)
- [Roadmap](#roadmap)
- [License](#license)

---

## Highlights

| Area | What you get |
|---|---|
| **Live telemetry** | Generation speed (tok/s), GPU memory, temperature, power, clocks, CPU and RAM, updated live; the bottleneck is named in plain words (for example, "GPU held at its power limit"). |
| **Model profiles** | Versioned launch profiles for `llama-server`. You can import one from a server that is already running, and the GPU memory needed is estimated before loading (weights + KV cache + compute buffers). |
| **Server supervision** | Start and stop inside a Windows Job Object, so a crash of the studio never leaves an orphan server. Only one model is loaded at a time, crashes are detected, and logs stream live. |
| **Fair benchmark lab** | Cooling gate, one uncounted warm-up, temperature 0, fixed seed and repeated runs. A verdict needs **non-overlapping ranges and at least a 2 % practical effect**, otherwise it reports "no real difference". |
| **Auto-tuning** | Candidates that each change exactly one thing (`-ub`, KV `q8_0`, context, MoE expert placement `--n-cpu-moe`, speculative decoding with a draft model). Every candidate is really started and measured. The baseline is measured again at the end, and no advice is given if it drifted. |
| **Thermal guard** | Warns at 75 °C and stops the managed server at 80 °C (configurable). Running benchmarks and tuning are cancelled as well. |
| **Smart advisor** | Evidence-based advice (power plan, RAM below its rated XMP speed, other servers holding VRAM), with a one-click fix where one is safe. |
| **Control center** | Power plan, Game Mode, HAGS, GPU power limit (NVML), startup apps, per-program priority, 12 privacy and performance settings, and a short list of services that are safe to change. **Every change is read back, journaled and can be undone with one click.** |
| **One-click presets** | Gaming, AI work and Privacy. Each preset applies as one batch and undoes as one batch, keeping any change you made by hand afterwards. |
| **Gaming mode** | When a watched game starts, the managed model is stopped to free the GPU, then reloaded with the same profile when the game closes. Optional automatic boost while playing. Games are suggested from processes that are actually using the GPU. |
| **Frame-time capture** | Intel PresentMon capture for a chosen game: average FPS, 1 % and 0.1 % lows, p99, stutter count, and a side-by-side comparison of two sessions with GPU sensor data. There is no overlay and no injection, so it is safe with anti-cheat. |
| **Built-in chat** | Streaming chat with the running model, showing tokens per second live. |
| **Model library** | Search GGUF models on Hugging Face, see whether each file fits your VRAM and RAM, and download with resume and **sha256 verification**. A ready-to-run profile is created at the end. |
| **Bilingual UI** | Arabic (RTL, the default) and English (LTR), light and dark glass themes, Latin digits everywhere. |

## Screenshots

<p align="center"><img src="docs/assets/overview-dark-en.png" alt="Overview, dark theme" width="90%"></p>

<table>
  <tr>
    <td><img src="docs/assets/models-dark-en.png" alt="Model profiles and VRAM estimate"></td>
    <td><img src="docs/assets/lab-dark-en.png" alt="Benchmark lab and auto-tuning"></td>
  </tr>
  <tr>
    <td><img src="docs/assets/control-dark-en.png" alt="Control center and presets"></td>
    <td><img src="docs/assets/games-dark-en.png" alt="Gaming mode and frame-time capture"></td>
  </tr>
  <tr>
    <td><img src="docs/assets/overview-light-ar.png" alt="Arabic RTL, light theme"></td>
    <td><img src="docs/assets/control-light-ar.png" alt="Control center in Arabic"></td>
  </tr>
</table>

<sub>Screenshots come from the built-in demo mode (`LLMPERF_FAKE=1`), which uses simulated hardware.</sub>

---

## How it works

### System architecture

```mermaid
flowchart LR
    subgraph Desktop["Desktop window - pywebview / WebView2"]
        UI["React + TypeScript UI<br/>Arabic RTL / English LTR"]
    end

    subgraph Core["llmperf core - Python 3.13, user rights"]
        API["FastAPI on 127.0.0.1:random port<br/>session token, Host and Origin checks, CSP"]
        SVC["Services<br/>telemetry hub, supervisor, bench lab,<br/>tuner, thermal guard, advisor,<br/>tweaks, games, chat, library"]
        DOM["Domain<br/>pure rules, no I/O"]
        ADP["Adapters<br/>NVML, psutil, llama.cpp HTTP,<br/>Job Object, registry, SQLite, GGUF"]
    end

    subgraph Elevated["Elevated helper - Program Files, admin-only write"]
        HLP["Closed command list<br/>registry writes, GPU power limit,<br/>restore point, PresentMon"]
    end

    LLM["llama-server<br/>(llama.cpp)"]
    OTHER["Ollama / LM Studio /<br/>OpenAI-compatible servers"]
    GPU[("NVIDIA GPU<br/>NVML")]
    HF["huggingface.co<br/>(only when you search or download)"]

    UI -- "REST + one WebSocket" --> API
    API --> SVC --> DOM
    SVC --> ADP
    ADP -- "argv, no shell" --> LLM
    ADP -- "probe" --> OTHER
    ADP --> GPU
    ADP -- "HTTPS" --> HF
    ADP -- "per-user named pipe<br/>one JSON message each way" --> HLP
```

### Clean architecture layers

The dependency rule points inwards: `domain` has no I/O at all, `services` depend only on `domain` through the protocols in `llmperf/domain/ports.py`, and `shell/composition.py` is the only place where real or fake adapters are wired in.

```mermaid
flowchart TB
    shell["shell - entry point, window, composition root"] --> api
    api["api - FastAPI routes, guard, WebSocket"] --> services
    services["services - use cases"] --> domain
    adapters["adapters - NVML, Windows, llama.cpp, SQLite, HF"] -. "implements ports" .-> domain
    shell --> adapters
    domain["domain - rules and ports, no I/O"]
```

### Fair benchmark verdict

```mermaid
flowchart TD
    A["Start benchmark"] --> B{"Server ready, idle<br/>and GPU below 50 °C?"}
    B -- no --> W["Wait for cooling or refuse"]
    B -- yes --> C["1 warm-up run, not counted"]
    C --> D["N repeats: temperature 0, fixed seed,<br/>same prompt"]
    D --> E["Environment fingerprint<br/>driver, power plan, clocks"]
    E --> F{"Compare two runs:<br/>same environment?"}
    F -- no --> X["Invalid comparison"]
    F -- yes --> G{"Ranges do not overlap<br/>and effect of at least 2 %?"}
    G -- yes --> H["Verdict: better or worse"]
    G -- no --> I["Verdict: no real difference"]
```

### Reversible system changes

```mermaid
sequenceDiagram
    autonumber
    participant UI
    participant API as Tweak service
    participant J as Change journal (JSONL)
    participant H as Elevated helper
    participant OS as Windows / GPU
    UI->>API: apply(setting, target, value)
    API->>API: validate against the closed catalog
    API->>OS: read the original value
    alt needs administrator rights
        API->>H: write (named pipe, validated again)
        H->>OS: write
    else user scope
        API->>OS: write
    end
    API->>OS: read back to verify
    alt verified
        API->>J: record original and new value
        API-->>UI: applied, undo available
    else mismatch
        API->>OS: restore the original value
        API-->>UI: refused, nothing changed
    end
```

### Gaming mode

```mermaid
stateDiagram-v2
    [*] --> Watching
    Watching --> GameRunning: a watched game starts
    GameRunning --> Watching: game closes
    state GameRunning {
        [*] --> FreeGPU
        FreeGPU: stop the managed model, external servers untouched
        FreeGPU --> Boost
        Boost: optional Gaming preset as one batch
        Boost --> Capture
        Capture: optional PresentMon frame-time capture
    }
    Watching --> Restore: after the game
    Restore: undo the boost, reload the same profile and version
    Restore --> Watching
```

---

## Download and install

> A signed one-click installer is planned. For now the studio is installed from source; the steps below take a few minutes.

### Requirements

| | |
|---|---|
| OS | Windows 10 or 11, 64-bit (developed and tested on Windows 11) |
| GPU | NVIDIA with a recent driver (NVML is used for sensors and the power limit) |
| Python tools | [uv](https://docs.astral.sh/uv/). It installs Python 3.13 by itself. |
| UI build | [Node.js](https://nodejs.org/) 20 or newer (only to build the UI once) |
| Model server | `llama-server.exe` from [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases), CUDA build. Ollama and LM Studio are detected and monitored too. |
| Optional | [Intel PresentMon](https://github.com/GameTechDev/PresentMon/releases) 2.x console build, for frame-time capture |

### Steps (PowerShell)

```powershell
# 1. Get the code (or use Code -> Download ZIP on GitHub and extract it)
git clone https://github.com/D0shi-Eng/LLM-Performance.git
cd LLM-Performance

# 2. Python environment (creates .venv with Python 3.13 and all dependencies)
uv sync

# 3. Build the user interface once
cd ui
npm ci
npm run build
cd ..

# 4. Optional: desktop and Start menu shortcuts (no console window)
uv run python -m llmperf --install-shortcuts

# 5. Start the studio
.\llmperf.cmd
```

To try the interface without a GPU or a model, use the demo mode with simulated hardware:

```powershell
$env:LLMPERF_FAKE = "1"; .\llmperf.cmd
```

### Optional: frame-time capture

Download the PresentMon **console** executable (`PresentMon-2.x.x-x64.exe`) from Intel's official releases and place it in:

```
%LOCALAPPDATA%\LLMPerf\tools\presentmon\
```

Before every capture, the helper copies the file into its protected folder and checks that it carries a valid **Intel Corporation** signature. A file without that signature is never run.

### Where your data lives

| Path | Content |
|---|---|
| `%LOCALAPPDATA%\LLMPerf\settings.json` | Settings (language, theme, thermal limits, watched games) |
| `%LOCALAPPDATA%\LLMPerf\profiles\` | Versioned model launch profiles (TOML) |
| `%LOCALAPPDATA%\LLMPerf\results.db` | Benchmark results (SQLite) |
| `%LOCALAPPDATA%\LLMPerf\changes.jsonl` | Journal of every system change, used for undo |
| `%LOCALAPPDATA%\LLMPerf\logs\` | Application logs |
| `%ProgramFiles%\LLMPerf\Helper\` | The elevated helper, its logs and frame-time captures (only if deep control is enabled) |

---

## First run

1. **Models**: choose *Import running server* or create a profile that points at your `llama-server.exe` and a `.gguf` file. Check the VRAM estimate, then press **Start**.
2. **Overview**: watch speed, memory, temperature and power live. The bar at the top names the current bottleneck.
3. **Lab**: run a benchmark, change one thing, run again, then compare the two. Or run **Auto-tuning** and apply the recommendation if it is a real gain.
4. **Control**: apply a preset or single settings. Settings that need administrator rights become available after **Enable deep control** (one Windows UAC prompt).
5. **Gaming**: add your game executables (`cs2.exe`, for example). The model makes room for the game and comes back when you finish.

---

## Security model

The studio changes system settings, so it was designed so that nothing else on the machine can use it to do the same.

- **Local only.** The API binds to `127.0.0.1` on a random port. Each run creates a new random session token, which is handed to the window through the pywebview bridge (never in a URL or in storage).
- **Browser attacks blocked.** The `Host` and `Origin` checks stop DNS rebinding and calls from web pages. A strict Content-Security-Policy, `nosniff`, `X-Frame-Options: DENY` and `no-referrer` are sent on every response.
- **No shell.** Every process is started with an argument list, and system tools are called by their absolute `System32` path.
- **Closed command list.** The elevated helper accepts four operations only (`ping`, `write`, `restore_point`, `capture_frames`). Every value and target is validated against a fixed catalog on both sides of the pipe. Messages are limited to 4 KB.
- **Protected helper.** Enabling deep control copies the helper into `%ProgramFiles%\LLMPerf\Helper` with an explicit access list: SYSTEM and Administrators can write, Users can only read and run. The scheduled task runs `pythonw -I -B` from there, and the helper refuses to serve from any other location. The named pipe is per user, admits only SYSTEM, Administrators and the current user, and accepts the first instance only.
- **Verified downloads.** Model files come only from `huggingface.co`, repository and file names are validated, and the sha256 is checked before a file is accepted.

The full write-up and how to report a vulnerability are in [SECURITY.md](SECURITY.md).

---

## Testing

| Suite | Command | Result |
|---|---|---|
| Python unit and integration (pytest) | `uv run pytest` | 641 passed, 92 % line coverage, warnings treated as errors |
| UI unit (vitest) | `cd ui; npm test` | 75 passed |
| End-to-end (Playwright, real backend in demo mode) | `cd ui; npm run e2e` | 23 passed, including visual snapshots in both languages |
| Lint and types | `uv run ruff check .`, `cd ui; npm run lint; npx tsc -b` | clean |
| Hardware (manual, real GPU and model) | `uv run pytest -m hardware` | skipped automatically when the local model files are missing |
| Dependency audit | `npm audit`, `pip-audit` | 0 known vulnerabilities |

---

## Project layout

```
llmperf/
  domain/     pure rules: telemetry, profiles, VRAM estimate, benchmark statistics,
              tuning, thermal policy, tweak catalog, helper protocol, games, library
  services/   use cases: telemetry hub, server supervisor, bench lab, tuner,
              thermal guard, advisor, tweaks, presets, games, capture, chat, library
  adapters/   NVML, psutil, llama.cpp HTTP, Job Object, registry drivers, SQLite,
              GGUF reader, Hugging Face, PresentMon, named pipe, helper install
  api/        FastAPI app, security guard, routes, single WebSocket
  helper/     elevated helper entry point and dispatcher
  shell/      entry point, window, tray, shortcuts, composition root
  dev/        simulated hardware for demo mode and end-to-end tests
ui/           React + TypeScript (Vite), i18n ar/en, vitest, Playwright
tests/        pytest suites mirroring the package; tests/hardware is manual
docs/         design specs, implementation plans, images
```

## Roadmap

- Signed installer under Program Files, with automatic updates
- Support for more GPU vendors behind the existing GPU port
- Contributions are welcome: open an issue to discuss a change before a pull request

## License

Open source under the [Apache License 2.0](LICENSE). Copyright 2026 D0shi-Eng. See [NOTICE](NOTICE) for attribution and third-party components.

llama.cpp, Ollama, LM Studio and Intel PresentMon are separate projects under their own licenses; the studio works with them but does not include them.

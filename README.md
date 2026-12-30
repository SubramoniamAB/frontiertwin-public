# FrontierTwin

Frontier-to-local model matching for NVIDIA DGX Spark.

Developer: **Subramoniam AB (SAB)** · Version 1.3.2

![FrontierTwin 1.2.0 dashboard: GPT-6.3 Astra matched to the closest models on one DGX Spark](docs/screenshot.png)

Pick the paid model you rely on (Claude, GPT, Gemini, Grok, Nemotron, any version). FrontierTwin ranks the open models that run on **one DGX Spark** (128 GB, ~119 GB usable, 273 GB/s) by how closely they match it, shows the gap per capability, speed and memory, marks models with an **official NVIDIA DGX Spark playbook**, and gives copy-ready deploy commands.

Self-contained: Python 3.8+ standard library only. No pip install, database, CDN or internet needed to run.

**Set up on a new computer (prerequisites, service, autostart for Ubuntu / Windows / macOS): [INSTALL.md](INSTALL.md)**

**Daily use, every command option: [HOW_TO_RUN.md](HOW_TO_RUN.md)**

## What's new in 1.3.0 (30 Dec 2026)

**Install models tab** (1.3.1: all 31 open models, filters by vendor/family/version, batch install): pick any open model, your machine (DGX Spark, Linux + NVIDIA GPU, macOS, Windows) and a runtime (Ollama, llama.cpp, vLLM in Docker, LM Studio, MLX) and get current, OS-specific install steps with Copy buttons and a full bash/PowerShell script. In the self-hosted app, **Install on this computer** runs the download and start steps for you with a live log. Details: [Installing models](#installing-models).

## What's new in 1.2.0 (30 Dec 2026)

**Catalog:** 33 frontier models, 19 scored Spark models, 11 pending (63 entries).

| New frontier model | BenchLM overall | Released |
|---|---|---|
| GPT-6.3 Astra (new #1, effort levels) | 95.4 | 11 Dec 2026 |
| Gemini 4 Neon | 92.7 | 18 Nov 2026 |
| GPT-6.2 Astra | 91.2 | 17 Nov 2026 |
| Gemini Helium (replaces Gemini 4 Hydrogen) | 85.4 | 18 Dec 2026 |
| GPT-6.2 Sol | 85.3 | 17 Nov 2026 |
| Claude Opus 5.6 | 83.9 (EST) | 21 Dec 2026 |
| Claude Sonnet 5.6 | 78.2 (EST) | 21 Dec 2026 |
| Muse Ember 1.1 (Meta) | 68.2 | 8 Dec 2026 |

| New Spark model | Score / status | Spark speed |
|---|---|---|
| Qwen4-35B-A3B (MoE 35B / 3B active) | 58.3, top scored model on one Spark | 64 tok/s measured (llama.cpp Q4 + MTP) |
| Inkling 2 Mini (MoE 26.4B / 5.4B) | 56.2 | ~55 tok/s est. |
| Mistral 5 Nano, Ling 3.2 Air, Muse Glimmer 1.5, Nemotron-Labs Cascade-3 | Pending (no scores yet) | estimated |

- BenchLM rescoring applied to Fable 5.2, Gemini 4 Carbon, Grok 4.7, Qwen3.8 27B, Qwen3.6-27B, gpt-oss-20b.
- Gemini 4 Argon tagged **retired** (requests route to Carbon); Gemini 4 Hydrogen tagged **replaced**.
- **Automatic model updates:** built-in timer checks OpenRouter, Hugging Face and (optionally) Artificial Analysis; Settings → Automatic updates.
- **NEW / EST / retired badges**, What's new panel, "New in last 45 days" tile.

**Current picture (balanced weights):** closest twin to Claude Opus 5.5 is Qwen3.8 27B at ~64%; to GPT-6.3 Astra ~57%. Small paid models (Claude Haiku 5.5, GPT-6 Luna) remain the ones a single Spark can replace (~88–91%).

---

## Screenshots (version 1.3.1)

| Screen | Image |
|---|---|
| Dashboard: target picker with NEW badges, effort level, closest twin (GPT-6.3 Astra) | [docs/screenshot.png](docs/screenshot.png) |
| Install models: model list, machine, runtime, OS-specific steps | [docs/install.png](docs/install.png) |
| One-click install with live log (self-hosted) | [docs/install-oneclick.png](docs/install-oneclick.png) |
| Batch install: filters, multi-select, per-model runtime and script | [docs/install-batch.png](docs/install-batch.png) |
| What's new: models added in the last 45 days and the changelog | [docs/whats-new.png](docs/whats-new.png) |
| Effort mapping: Claude Opus 5.5 effort levels vs local reasoning modes | [docs/effort-mapping.png](docs/effort-mapping.png) |
| Deploy on DGX Spark: runtime tabs and copy-ready commands | [docs/deploy.png](docs/deploy.png) |
| Match matrix: every frontier model × every Spark model, best twin per row | [docs/match-matrix.png](docs/match-matrix.png) |
| Settings: server port and automatic updates | [docs/settings.png](docs/settings.png) |
| Help: Effort levels & MoE topic | [docs/help.png](docs/help.png) |

### What's new panel

![What's new panel listing new frontier and Spark models](docs/whats-new.png)

### Settings: port and automatic updates

![Settings dialog with server port and automatic update sources](docs/settings.png)

### Effort mapping

![Effort mapping table: Claude Opus 5.5 effort levels against Qwen3.8 27B reasoning modes](docs/effort-mapping.png)

### Match matrix

![Match matrix of frontier models against Spark models](docs/match-matrix.png)

### Deploy commands

![Deploy panel with vLLM, SGLang, TRT-LLM and chat UI tabs](docs/deploy.png)

## Features

| Area | What you get |
|---|---|
| Target picker | 33 frontier models in 17 families, version dropdown per family (e.g. Opus 5.5 / 5 / 4.8) |
| Priorities | Presets (Balanced, Coding, Agents, Research, Vision) and six weight sliders with live share % and explanation |
| Effort levels | Frontier effort selector (low → max) and local reasoning mode (low / medium / high); effort mapping table per twin |
| Constraints | Vision, NVIDIA playbook only, tight fits, min context, min speed, architecture (MoE / dense), local reasoning mode, local version and family |
| Closest twin | Match %, verdict, capability bars, gaps, architecture, quant, memory, tok/s, context, runtime, other versions, effort mapping |
| Deploy | vLLM, SGLang, TRT-LLM, llama.cpp, Ollama, NIM and Open WebUI commands; ✓ = NVIDIA playbook |
| Install models tab | All open models with filters (vendor, family, versions, status, architecture, fit); OS-specific install steps (DGX Spark, Linux, macOS, Windows) for Ollama, llama.cpp, vLLM, LM Studio, MLX; batch install of selected models; one-click install in the self-hosted app |
| Ranking | All Spark-ready models against the selected target |
| Match matrix | Every frontier model × every local model, best twin per row |
| Pending | Models that run on a Spark but have no published scores yet (excluded from ranking) |
| Header tools | Settings (port, automatic updates), Refresh data, Help (`?` key) |
| Badges | **NEW** (added in last 45 days), **EST** (estimated score), **retired / replaced** |
| What's new | Recently added models (frontier, scored, pending) and the changelog |
| Live data | Page re-reads `data/models.json` every 60 s and on tab focus |
| Automatic model updates | Server checks OpenRouter (new frontier releases), Hugging Face (new open models that fit one Spark) and optionally Artificial Analysis (scores) on a timer; new models get a NEW badge and appear under What's new |

## Quick start

| System | Start |
|---|---|
| DGX OS / Ubuntu / Linux | `./start.sh` |
| macOS | `./start.sh` |
| Windows | double-click `start.bat` |
| Docker | `docker compose up -d --build` |
| No server | double-click `index.html` (offline, no auto-refresh) |

Open `http://localhost:8080`, or `http://<spark-ip>:8080` from another machine.

**Port busy?**

- At start-up the script asks for another port; Enter accepts the suggested free one. Unattended runs pick the next free port.
- While running: **gear icon → Settings** → enter a port → **Check port** → **Apply and move**. The server moves, saves the port to `config.json` and the page opens the new address.
- Or start on a fixed port: `./start.sh --port 9000` (Windows `start.bat --port 9000`).

### Run as a service / autostart

| OS | Command (from the `frontiertwin` folder) | Starts |
|---|---|---|
| Ubuntu / Debian / DGX OS | `./service/linux-service.sh` | at boot (systemd) |
| Windows | `powershell -ExecutionPolicy Bypass -File service\windows-service.ps1` (add `-AtStartup` as Administrator for boot) | at logon / boot (Task Scheduler) |
| macOS | `./service/macos-service.sh` | at login (LaunchAgent) |

Each script also takes `--status` / `--remove` (`-Status` / `-Remove` on Windows). Full prerequisites and steps: [INSTALL.md](INSTALL.md).

## Command summary

Windows: replace `python3` with `py -3`.

| Command | Purpose |
|---|---|
| `python3 ft.py serve [--host H] [--port P]` | Start the dashboard (asks for another port if busy) |
| `python3 ft.py refresh [--auto] [--openrouter] [--discover] [--aa] [--catalog URL]` | Update data; open pages pick it up within 60 s |
| `python3 ft.py sources` | Show automatic-update interval and sources |
| `python3 ft.py add FILE.json` | Add or correct models (kept across upgrades) |
| `python3 ft.py check-update [--manifest URL]` | Check for a new release |
| `python3 ft.py upgrade --from ZIP\|URL [--replace-data]` | Install a release (automatic backup) |
| `python3 ft.py rollback [BACKUP]` | Restore a backup |
| `python3 ft.py version` | Installed version |

## Installing models

Open the **Install models** tab (top of the page), or click **Install on Spark / PC…** in the twin panel.

![Install models tab: Qwen4-35B-A3B on DGX Spark with Ollama](docs/install.png)

1. **Model:** all 31 open models are listed, grouped: scored (runs on one Spark), pending scores, and open models larger than one Spark. Filters: search, vendor, family, versions (all / latest of each family), status, architecture (MoE / dense), fits the selected machine.
2. **Machine:** DGX Spark, Linux + NVIDIA GPU, macOS (Apple Silicon) or Windows. The self-hosted app detects the computer it runs on (OS, RAM, GPU, free disk, installed runtimes) and marks it "this computer".
3. **Runtime:** availability depends on the machine and on the packages published for the model; the recommended one is marked.
4. **Steps:** install the runtime, download, run, test, remote access, remove. Each step has Copy; the header copies the whole script (bash, or PowerShell on Windows).

| Runtime | DGX Spark | Linux + NVIDIA | macOS | Windows | Install method used |
|---|---|---|---|---|---|
| Ollama | ✓ | ✓ | ✓ | ✓ | `install.sh` (Linux), `brew install ollama` (macOS), `winget install Ollama.Ollama` (Windows); models by tag, or `hf.co/<repo>:<quant>` for GGUF without a tag |
| llama.cpp | ✓ (CUDA build for GB10, sm_121) | ✓ (CUDA build or release binary) | ✓ (`brew install llama.cpp`, Metal) | ✓ (`winget install ggml.llamacpp` or release zip) | `llama-server -hf <repo>:<quant>` |
| vLLM (Docker) | ✓ `nvcr.io/nvidia/vllm:26.10-py3`, 0.7 GPU memory | ✓ `vllm/vllm-openai:v0.33.0` + NVIDIA Container Toolkit | – | – (WSL2 only) | `docker run … vllm serve <hf repo>` |
| LM Studio | – | ✓ (x86 AppImage) | ✓ (`brew install --cask lm-studio`) | ✓ (`winget install ElementLabs.LMStudio`) | `lms get / load / server start` |
| MLX | – | – | ✓ (`pip install mlx-lm`) | – | `mlx_lm.server --model <repo>` |

**Memory check:** model size vs 119 GB on a Spark, GPU memory on Linux/Windows, ~75% of unified memory on a Mac. "Tight" means layers spill to CPU; "does not fit" asks for a second click before a one-click install.

### Install several models at once

![Batch install: latest Alibaba models on DGX Spark](docs/install-batch.png)

1. Tick models, or filter and click **Select all shown** (for example vendor Alibaba + "Latest of each family", or family "Qwen 27B dense" + all versions).
2. Click **Install selected (N)**.
3. Pick the machine and a runtime: **Best per model** (Ollama where a tag exists, otherwise llama.cpp or vLLM) or one runtime for all.
4. Review the table (runtime, package, size, fit per model; models without a package are listed as skipped) and the disk check.
5. Copy the batch script: each runtime is installed once, then every model is downloaded (`ollama pull`, `hf download`, `lms get`).
6. Self-hosted: **Download all on this computer** downloads them one after another with a live log; a failed model does not stop the rest.

### One-click install (self-hosted)

With `python3 ft.py serve` running on the target computer, **Install on this computer** runs the steps there and streams the log:

| Runtime | What it runs | Needs |
|---|---|---|
| Ollama | `ollama pull <tag>` | Ollama installed |
| llama.cpp | `llama-server -hf <repo>:<quant> --port 30000` (downloads, then serves until Stop) | `llama-server` on PATH |
| vLLM | `docker pull`, `docker run -d --name ft-<model> …`, `docker logs -f` | Linux/DGX OS, Docker with NVIDIA runtime |

- Installing the runtime itself needs admin rights and stays a copy-and-run step; the panel shows whether each runtime is already installed (**Recheck computer** after installing).
- Commands are built from the catalog on the server, never from text sent by the browser.
- Safety: works only from a browser on the same computer (`http://localhost`) unless `allow_remote_install` is `true`; turn it off entirely with `allow_install: false`.
- A Hugging Face token typed for vLLM is used for that run only and not saved.
- Package names marked "not yet confirmed" should be checked on Hugging Face / Ollama before downloading.

## Automatic model updates

While `ft.py serve` runs, a built-in timer re-checks for new models (default every 24 h). No cron needed.

| Source | Finds | Key |
|---|---|---|
| OpenRouter | New frontier releases (Anthropic, OpenAI, Google, xAI, Meta, Amazon, Mistral, NVIDIA) | none |
| Hugging Face | New open-weight models that fit ~119 GB at 4-bit | none |
| Artificial Analysis | Intelligence Index scores; unscored models get an estimated score (AA converted to BenchLM scale) | free API key |

- **Settings (gear icon) → Automatic updates:** interval (off, 6 h … weekly), sources, API key, **Check now**.
- **Command line:** `python3 ft.py refresh --auto` (all enabled sources), `--openrouter`, `--discover` (Hugging Face), `--aa`; `python3 ft.py sources` shows the settings.
- New models carry a **NEW** badge for 45 days and are listed under **What's new**. Frontier models found without a score wait there and join the picker once scored. **EST** marks an estimated score.
- Sources need internet access from the machine running FrontierTwin; if a source is unreachable it is skipped and logged.

## Refreshing data

| How | What happens |
|---|---|
| Page polling | Open pages re-read data every 60 s and on tab focus |
| Automatic timer | Server runs the enabled sources every `auto_refresh_hours` |
| Refresh icon (header) | Server runs the enabled sources now (and `catalog_url` if set); the page reloads the data |
| `python3 ft.py refresh --auto` | Run every enabled source from the command line |
| `python3 ft.py refresh` | Rebuild and apply `data/overrides.json` |
| `python3 ft.py refresh --catalog URL` | Merge a newer shared catalog |
| `python3 ft.py refresh --discover` | Add new Spark-sized models from Hugging Face as pending |
| Scheduled | cron / systemd timer / Task Scheduler (only if the server is not always running) |

```bash
# Ubuntu / DGX OS / macOS (crontab -e): Mondays 10:17
17 10 * * 1 cd /opt/frontiertwin && /usr/bin/python3 ft.py refresh --auto >> refresh.log 2>&1
```

```powershell
# Windows
schtasks /create /tn "FrontierTwin Refresh" /sc weekly /d MON /st 10:17 /tr "py -3 C:\frontiertwin\ft.py refresh --auto"
```

## Configuration (`config.json`)

| Key | Default | Meaning |
|---|---|---|
| `host` | `0.0.0.0` | `127.0.0.1` = this machine only |
| `port` | `8080` | Web port (also set from Settings in the page) |
| `catalog_url` | `""` | Default source for `refresh --catalog` |
| `update_manifest_url` | `""` | Default source for `check-update` |
| `discover_limit` | `60` | Hugging Face models inspected by `--discover` |
| `discover_max_age_days` | `120` | Ignore older models |
| `allow_web_refresh` | `true` | Refresh icon may run a check on the server |
| `auto_refresh_hours` | `24` | Automatic check interval; `0` = off |
| `sources` | OpenRouter on, Hugging Face on, Artificial Analysis off | Sources used by automatic checks and the refresh icon |
| `aa_api_key` | `""` | Artificial Analysis API key (never served to the browser) |
| `allow_install` | `true` | Install tab may run downloads on this computer |
| `allow_remote_install` | `false` | Allow one-click install from browsers on other machines |

## Adding or correcting models

```json
{
  "id": "my-qwen-finetune", "kind": "local", "name": "My Qwen Finetune",
  "vendor": "Me", "family": "Qwen 27B dense", "version": "3.8-ft1",
  "paramsTotal": 27, "paramsActive": 27, "contextK": 128, "vision": false,
  "scores": { "overall": 55, "coding": 50, "agentic": 60 },
  "spark": { "fit": "native", "quant": "NVFP4", "memGB": 21, "tps": { "decode": 36 },
             "tpsSource": "measured", "runtime": "vLLM" },
  "deploy": { "hf": "me/my-qwen-finetune", "verified": ["hf"] },
  "playbooks": [{ "name": "vLLM", "url": "https://build.nvidia.com/spark/vllm" }],
  "modes": { "low": { "factor": 0.85, "tokens": 600 }, "medium": { "factor": 0.94, "tokens": 2500 } },
  "sources": ["https://..."]
}
```

Optional: `modes` = your measured local reasoning modes (score factor vs high, thinking tokens per answer). Frontier entries can carry `"efforts": {"max": 59.1, "medium": 48.2, "low": 34.8}` (AA index per effort).

`python3 ft.py add my-model.json` stores it in `data/overrides.json` (kept across upgrades).

| `kind` | Meaning |
|---|---|
| `frontier` | Paid target model |
| `local` | Runs on a Spark and has capability scores; ranked |
| `pending` | Runs on a Spark, no published capability scores yet; listed with speed, memory and deploy commands but left out of match %, ranking and matrix until scores are added |

Scores use BenchLM's 0–100 categories: overall, coding, agentic, reasoning, multimodal, knowledge, math. Models with the same `family` appear as selectable versions.

## Upgrading

```bash
python3 ft.py check-update                          # needs update_manifest_url
python3 ft.py upgrade --from frontiertwin-1.3.0.zip  # or an https:// URL (from 1.1.x or earlier)
python3 ft.py rollback                              # restore previous version
```

`upgrade` backs up the install to `backups/`, installs the new files, keeps `config.json`, `data/overrides.json` and a newer `models.json`, then re-applies overrides. Restart afterwards (`sudo systemctl restart frontiertwin` or `docker compose up -d --build`).

Release manifest (host anywhere):

```json
{ "version": "1.3.0", "url": "https://example.com/frontiertwin-1.3.0.zip", "notes": "What changed" }
```

## How matching works

1. **Capability ratio:** local score ÷ frontier score per capability, capped at 100%.
2. **Weights:** Match % = Σ (weight × ratio) ÷ Σ weights; sliders set each weight 0–5.
3. **Estimates:** missing local capabilities are estimated from the overall score (hatched bars).
4. **Quantization:** 4-bit ×0.98, 3-bit ×0.93, 2-bit ×0.88; NVFP4, MXFP4, FP8 = native.
5. **Vision gate:** a text-only model scores 0 on Vision against a vision model.
6. **Fit and speed:** "fits" = weights + ~8 GB cache under 119 GB; "est." speed from active parameters and 273 GB/s.
7. **Frontier effort:** scores are at the top published effort; a lower effort scales them by AA index(effort) ÷ AA index(top) (reasoning-heavy capabilities fully, vision ×0.5, knowledge ×0.3). Published for Fable 5.2, Opus 5.5, GPT-6 Astra, Gemini 4 Carbon (AA index) and GPT-6.3 Astra (ARC-AGI-2 per effort).
8. **Local reasoning mode:** published local scores = High; Medium ×0.92 and Low ×0.82 are an estimated profile (thinking tokens 800 / 3,000 / 8,000) until measured. A model's own `modes` data replaces it.
9. **MoE vs dense:** MoE memory uses total params, speed uses active params; filter with Architecture.
10. **Estimated scores (EST):** launch estimates, or Artificial Analysis index converted to the BenchLM scale with a line fitted on models that have both; replaced by measured scores when published.

**Effort mapping** (twin panel): rows = frontier effort, columns = local mode, cells = match %. The outlined cell is the cheapest local mode reaching the best match, e.g. "Opus 5.5 low ≈ Qwen3.8 27B high · 90%". Time per answer = (thinking + 500 answer tokens) ÷ tok/s.

| Verdict | Match % |
|---|---|
| Near-equivalent | ≥ 90 |
| Close | 75–90 |
| Partial | 60–75 |
| Distant | < 60 |

## Deploy commands

Follow NVIDIA's DGX Spark playbooks (https://build.nvidia.com/spark, https://github.com/NVIDIA/dgx-spark-playbooks): vLLM `nvcr.io/nvidia/vllm:26.10-py3` (GPU memory 0.7 on unified memory), TRT-LLM `1.3.0rc13`, SGLang `latest-cu130`. ✓ on a runtime tab = a playbook covers that model on that runtime. Handles marked "verify on Hugging Face" are unconfirmed; check before pulling.

| Runtime | Port |
|---|---|
| vLLM | 8000 |
| SGLang | 30000 |
| TRT-LLM | 8355 |
| llama.cpp | 30000 |
| Ollama | 11434 |
| NIM | 8000 |
| Open WebUI | 3000 / 8080 |

## Files

```
frontiertwin/
  index.html            dashboard
  ft.py                 control script
  start.sh / start.bat  launchers
  config.json           settings
  data/models.json      catalog (polled by the page)
  data/models.js        catalog for offline file mode
  data/overrides.json   your edits (kept across upgrades)
  docs/*.png            README screenshots (dashboard, install, one-click, what's new,
                        effort mapping, deploy, match matrix, settings, help)
  Dockerfile, docker-compose.yml, frontiertwin.service
  service/              service + autostart scripts (Linux, macOS, Windows)
  INSTALL.md, HOW_TO_RUN.md, CHANGELOG.md, VERSION
```

## Data sources (catalog as of 29–30 Dec 2026)

BenchLM leaderboard and model pages (29 Dec 2026), Artificial Analysis Intelligence Index v5, December 2026 release trackers, GPUwerk / OpenClawDC / PyShine DGX Spark speed measurements, NVIDIA DGX Spark playbooks. Scores are public benchmarks, not your workload; validate a twin on your own tasks before switching.

## Developer

Subramoniam AB (SAB)

# Changelog

## 1.3.2 (2026-12-30)
- INSTALL.md: setting up on a new computer (prerequisites, install, first start, service and autostart, network access, optional runtimes, update/move/remove, troubleshooting) for Ubuntu / DGX OS, Windows, macOS and Docker
- service/linux-service.sh (systemd), service/macos-service.sh (LaunchAgent), service/windows-service.ps1 (Task Scheduler, logon or boot, firewall)
- Windows autostart without console: output goes to frontiertwin.log

## 1.3.1 (2026-12-30)
- Fix: Install tab showed only the first ~10 models (list was cut off inside a scroll box); all 31 open models now listed in groups with counts, including open models larger than one Spark
- Filters: vendor, family, versions (all / latest), status, architecture, fits machine
- Batch install: checkboxes, Select all shown, per-model runtime (Best per model or one runtime), disk check, combined script, one-click "Download all" (POST /api/install-batch)
- LM Studio offered for every Spark-size model via name search

## 1.3.0 (2026-12-30)
- Install models tab: model list, machine (DGX Spark, Linux + NVIDIA, macOS, Windows), runtime (Ollama, llama.cpp, vLLM, LM Studio, MLX), memory check, OS-specific steps with Copy and full bash/PowerShell script
- One-click install in the self-hosted app: GET /api/system, POST /api/install, GET /api/jobs/<id>, live log, Stop; localhost-only unless allow_remote_install
- Twin panel: "Install on Spark / PC…" button
- vLLM on DGX Spark: nvcr.io/nvidia/vllm:26.10-py3 with 0.7 GPU memory utilization
- Qwen4-35B-A3B: Ollama tag qwen4:35b-a3b (vision, tools, thinking), GGUF and FP8 packages
- Help topic "Install models"

## 1.2.0 (2026-12-30)
- Catalog update: GPT-6.3 Astra (95.4, new #1), GPT-6.2 Astra, GPT-6.2 Sol, Gemini 4 Neon, Gemini Helium, Claude Opus 5.6 and Sonnet 5.6 (estimated), Muse Ember 1.1
- Spark models: Qwen4-35B-A3B (58.3, top scored, 64 tok/s), Inkling 2 Mini (56.2); pending: Mistral 5 Nano, Ling 3.2 Air, Muse Glimmer 1.5, Nemotron-Labs Cascade-3
- BenchLM rescoring applied; Gemini 4 Argon retired, Hydrogen replaced by Helium
- Automatic model updates: built-in timer; sources OpenRouter, Hugging Face, Artificial Analysis (AA score converted to BenchLM scale)
- Settings → Automatic updates (interval, sources, API key, Check now); `ft.py refresh --auto/--openrouter/--aa`, `ft.py sources`
- NEW / EST / retired badges; What's new panel; KPI tile for new models

## 1.1.0 (2026-11-18)
- Frontier effort levels (low / medium / high / xhigh / max) from AA index per effort: Fable 5.2, Opus 5.5, GPT-6 Astra, Gemini 4 Carbon
- Local reasoning mode (low / medium / high), estimated profile, per-model measured `modes` override
- Effort mapping table in the twin panel: match % grid, cheapest equivalent mode, time per answer, reverse mapping
- Architecture filter (MoE / dense), Arch column, architecture in twin facts
- Help topic "Effort levels & MoE"

## 1.0.5 (2026-11-18)
- README rewritten with dashboard screenshot (docs/screenshot.png), features, config and port tables
- Fix: a free --port given on the command line was saved to config.json; only a port chosen at the busy-port prompt is saved now

## 1.0.4 (2026-11-18)
- Settings (gear icon): check a port and move the running server to it; saved to config.json
- Busy port at start-up: terminal prompt with suggested free port; unattended runs pick the next free port
- Windows: no SO_REUSEADDR, so a busy port is detected instead of shared
- API: GET /api/settings, GET /api/port-check?port=N, POST /api/port

## 1.0.3 (2026-11-18)
- Clear explanation of "pending" models on the page, in Help and in the docs

## 1.0.2 (2026-11-18)
- Header refresh button (server rebuild via POST /api/refresh; config: allow_web_refresh, web_refresh_discover)
- In-app Help: getting started, sliders, results, match matrix, deploy, refresh, install/upgrade, about
- Match matrix: explanation, color legend, best cell per row, Best twin column, sticky row labels
- "How matching works" as a full-width panel of six method cards

## 1.0.1 (2026-11-18)
- Redesigned header: logo, full-width description, short status, KPI strip
- "What matters to you": live share % per capability and plain-language explanation
- Developer credit with photo in the footer; author headers in code

## 1.0.0 (2026-11-17)
- Frontier → DGX Spark twin matching with weights, constraints and verdicts
- Version selector per model family (frontier and local)
- NVIDIA DGX Spark playbook badges, filter and copy-ready deploy commands
- Match matrix, awaiting-scores list, changelog
- ft.py: serve, refresh (catalog merge, Hugging Face discovery), add, check-update, upgrade, rollback
- Docker, docker-compose, systemd, Windows/macOS/Linux launchers
- HOW_TO_RUN.md: full install, run, refresh and upgrade guide

Developer: Subramoniam AB (SAB)

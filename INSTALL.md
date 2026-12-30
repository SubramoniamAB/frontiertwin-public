# Installing FrontierTwin on another computer

Developer: Subramoniam AB (SAB) · Version 1.3.2

Set up FrontierTwin on a DGX Spark, Ubuntu / Debian, Windows or macOS computer: prerequisites, install, first start, run as a service with autostart, network access, updates and removal.

For daily use (every command option, refresh, upgrades), see [HOW_TO_RUN.md](HOW_TO_RUN.md). For features, see [README.md](README.md).

## Contents

1. What you need
2. Ubuntu / Debian / DGX OS
3. Windows 10 / 11
4. macOS
5. Docker (any OS)
6. Optional: runtimes for the Install models tab
7. Check that it works
8. Update, move or remove
9. Troubleshooting

---

## 1. What you need

| Item | Required | Notes |
|---|---|---|
| Python 3.8 or newer | Yes | Standard library only; nothing to `pip install` for FrontierTwin itself |
| The release zip | Yes | `frontiertwin-<version>.zip` |
| A browser | Yes | Chrome, Edge, Firefox or Safari |
| ~5 MB disk | Yes | Plus `backups/` after upgrades |
| Internet | No | Only for automatic model updates and model downloads |
| Admin rights | For services | Needed for a boot-time service, firewall rules and runtime installs |
| Docker | Optional | Section 5, and for vLLM installs |
| Ollama / llama.cpp / Hugging Face CLI | Optional | Only for installing models from the Install models tab (section 6) |

Files used by the setup:

```
frontiertwin/
  start.sh / start.bat          run in a terminal
  service/linux-service.sh      systemd service (Ubuntu, Debian, DGX OS)
  service/macos-service.sh      LaunchAgent (macOS)
  service/windows-service.ps1   Task Scheduler autostart (Windows)
  frontiertwin.service          systemd template, if you prefer to edit it by hand
  Dockerfile, docker-compose.yml
  config.json                   port, host, update and install settings
```

---

## 2. Ubuntu / Debian / DGX OS

### 2.1 Prerequisites

```bash
sudo apt update
sudo apt install -y python3 unzip curl
python3 --version          # must print 3.8 or newer
```

DGX OS already has Python 3, Docker and the NVIDIA container runtime.

### 2.2 Install

```bash
# copy the zip to the machine (USB, scp, browser download), then:
sudo unzip frontiertwin-1.3.2.zip -d /opt/
sudo chown -R "$USER":"$USER" /opt/frontiertwin
cd /opt/frontiertwin
chmod +x start.sh ft.py service/*.sh
```

From another computer with SSH: `scp frontiertwin-1.3.2.zip user@<spark-ip>:~` then run the commands above on the Spark.

### 2.3 First start (test)

```bash
./start.sh
```

Open `http://localhost:8080`. If port 8080 is busy, the script asks for another port (Enter accepts the suggestion). Stop with Ctrl+C.

### 2.4 Run as a service, start at boot

```bash
cd /opt/frontiertwin
./service/linux-service.sh             # installs, starts and enables at boot
```

The script writes `/etc/systemd/system/frontiertwin.service` for your user and this folder, enables it and shows its status.

| Task | Command |
|---|---|
| Status and recent log | `./service/linux-service.sh --status` |
| Live log | `journalctl -u frontiertwin -f` |
| Restart (after config change or upgrade) | `sudo systemctl restart frontiertwin` |
| Stop / start | `sudo systemctl stop frontiertwin` / `sudo systemctl start frontiertwin` |
| Disable autostart, keep installed | `sudo systemctl disable frontiertwin` |
| Remove the service | `./service/linux-service.sh --remove` |

Manual alternative: edit `User` and the paths in `frontiertwin.service`, then `sudo cp frontiertwin.service /etc/systemd/system/ && sudo systemctl daemon-reload && sudo systemctl enable --now frontiertwin`.

### 2.5 Access from other machines

```bash
hostname -I                       # this machine's IP
sudo ufw allow 8080/tcp           # only if ufw is active (sudo ufw status)
```

Open `http://<ip>:8080` from the laptop. Or without opening ports: `ssh -L 8080:localhost:8080 user@<spark-ip>` and open `http://localhost:8080` on the laptop.

---

## 3. Windows 10 / 11

### 3.1 Prerequisites

Open **PowerShell** and run:

```powershell
winget install --id Python.Python.3.12 -e
```

Or download from https://www.python.org/downloads/windows/ and tick **Add python.exe to PATH**. Then open a **new** PowerShell:

```powershell
py -3 --version            # must print 3.8 or newer
```

### 3.2 Install

```powershell
Expand-Archive .\frontiertwin-1.3.2.zip -DestinationPath C:\
cd C:\frontiertwin
```

Or right-click the zip → **Extract All** → `C:\`. If Windows marked the files as downloaded, unblock them once:

```powershell
Get-ChildItem C:\frontiertwin -Recurse | Unblock-File
```

### 3.3 First start (test)

Double-click `start.bat`, or in PowerShell:

```powershell
.\start.bat
```

Open `http://localhost:8080`. If Windows Firewall asks, allow **Private networks** to reach it from other machines. Stop with Ctrl+C or close the window.

### 3.4 Run in the background, start automatically

```powershell
cd C:\frontiertwin
powershell -ExecutionPolicy Bypass -File service\windows-service.ps1
```

This registers a Task Scheduler task **FrontierTwin** that starts at your logon, runs without a window (`pythonw.exe`) and restarts up to 3 times if it stops. Output goes to `C:\frontiertwin\frontiertwin.log`.

Start at boot, before anyone logs on (open PowerShell **as Administrator**):

```powershell
powershell -ExecutionPolicy Bypass -File service\windows-service.ps1 -AtStartup -OpenFirewall
```

`-AtStartup` runs it under the SYSTEM account. `-OpenFirewall` allows the port for other machines. Models installed from the Install tab by a SYSTEM task go to the SYSTEM profile, so on a personal desktop the logon mode is usually better.

| Task | Command |
|---|---|
| Status | `powershell -ExecutionPolicy Bypass -File service\windows-service.ps1 -Status` |
| Stop / start now | `Stop-ScheduledTask FrontierTwin` / `Start-ScheduledTask FrontierTwin` |
| Remove autostart | `powershell -ExecutionPolicy Bypass -File service\windows-service.ps1 -Remove` |
| Log | `Get-Content C:\frontiertwin\frontiertwin.log -Tail 30` |
| GUI | Task Scheduler → Task Scheduler Library → FrontierTwin |

A real Windows service is also possible with NSSM (https://nssm.cc): `nssm install FrontierTwin "C:\Path\To\pythonw.exe" "C:\frontiertwin\ft.py serve"`, then set the startup directory to `C:\frontiertwin`.

### 3.5 Access from other machines

```powershell
ipconfig                         # IPv4 Address
New-NetFirewallRule -DisplayName "FrontierTwin" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow   # as Administrator
```

---

## 4. macOS

### 4.1 Prerequisites

```bash
python3 --version
```

If missing or older than 3.8: install Homebrew (https://brew.sh), then

```bash
brew install python
```

Or use the installer from https://www.python.org/downloads/macos/. If macOS offers to install the Command Line Developer Tools, accept.

### 4.2 Install

```bash
unzip ~/Downloads/frontiertwin-1.3.2.zip -d ~/
cd ~/frontiertwin
chmod +x start.sh ft.py service/*.sh
xattr -dr com.apple.quarantine .        # clears the "downloaded from the internet" flag
```

### 4.3 First start (test)

```bash
./start.sh
```

Open `http://localhost:8080`. If macOS asks whether Python may accept incoming connections, allow it to reach it from other machines. Stop with Ctrl+C.

### 4.4 Run in the background, start at login

```bash
cd ~/frontiertwin
./service/macos-service.sh
```

This installs a LaunchAgent (`~/Library/LaunchAgents/com.frontiertwin.plist`) that starts at login and restarts FrontierTwin if it stops. Log: `~/Library/Logs/frontiertwin.log`.

| Task | Command |
|---|---|
| Status and recent log | `./service/macos-service.sh --status` |
| Live log | `tail -f ~/Library/Logs/frontiertwin.log` |
| Restart | `launchctl kickstart -k gui/$(id -u)/com.frontiertwin` |
| Remove | `./service/macos-service.sh --remove` |

A LaunchAgent runs while you are logged in. To keep the Mac serving while locked, set **System Settings → Energy / Battery → Prevent automatic sleeping when the display is off**.

### 4.5 Access from other machines

```bash
ipconfig getifaddr en0        # Wi-Fi IP (en1 on some Macs)
```

**System Settings → Network → Firewall → Options**: allow incoming connections for Python.

---

## 5. Docker (any OS)

Needs Docker Desktop (Windows, macOS) or Docker Engine (Linux). Works on arm64 (DGX Spark, Apple Silicon) and x86_64.

```bash
cd frontiertwin
docker compose up -d --build
```

`restart: unless-stopped` in `docker-compose.yml` restarts it after reboots once Docker starts at boot:

| OS | Make Docker start at boot |
|---|---|
| Ubuntu / DGX OS | `sudo systemctl enable docker` |
| Windows / macOS | Docker Desktop → Settings → General → **Start Docker Desktop when you sign in** |

| Task | Command |
|---|---|
| Logs | `docker compose logs -f` |
| Stop / remove | `docker compose down` |
| Change port | edit `"8080:8080"` to `"9000:8080"` in `docker-compose.yml`, then `docker compose up -d` |

In Docker, the Install tab's one-click install acts inside the container, so install models with the copied steps on the host instead.

---

## 6. Optional: runtimes for the Install models tab

FrontierTwin runs without these. Install the ones you need to run models; the Install tab shows the steps for each model and marks what is already installed.

| Runtime | Ubuntu / DGX OS | Windows | macOS |
|---|---|---|---|
| Ollama | `sudo apt install -y zstd && curl -fsSL https://ollama.com/install.sh \| sh` | `winget install --id Ollama.Ollama -e` | `brew install ollama && brew services start ollama` |
| llama.cpp | build with CUDA (Install tab shows the GB10 build for DGX Spark) | `winget install --id ggml.llamacpp -e` | `brew install llama.cpp` |
| Hugging Face CLI (`hf`, for batch downloads) | `python3 -m pip install -U huggingface_hub` | `py -3 -m pip install -U huggingface_hub` | `python3 -m pip install -U huggingface_hub` |
| Docker + NVIDIA runtime (vLLM) | DGX OS: included. Ubuntu: `curl -fsSL https://get.docker.com \| sh` + NVIDIA Container Toolkit | Docker Desktop + WSL2 | not for vLLM |
| LM Studio | AppImage from https://lmstudio.ai | `winget install --id ElementLabs.LMStudio -e` | `brew install --cask lm-studio` |
| MLX | – | – | `python3 -m pip install -U mlx-lm` |

On Ubuntu, if `pip install` refuses with "externally-managed-environment", use `pipx install huggingface_hub` (`sudo apt install -y pipx`) or a virtual environment.

One-click install from the page works only in a browser on the same computer, unless `"allow_remote_install": true` is set in `config.json`.

---

## 7. Check that it works

1. Open `http://localhost:8080` (or the port shown in the log).
2. The header shows **Live · data <date>** and the footer shows the version.
3. Click the **gear icon**: Settings shows the running port and automatic-update status.
4. Open **Install models**: "this computer" marks the detected machine type.
5. From another machine: `http://<ip>:<port>`.

Command-line checks:

```bash
python3 ft.py version          # Windows: py -3 ft.py version
python3 ft.py sources          # automatic-update settings
curl http://localhost:8080/api/version
```

---

## 8. Update, move or remove

| Task | How |
|---|---|
| Upgrade to a new release | `python3 ft.py upgrade --from frontiertwin-<new>.zip`, then restart the service (backs up first; keeps `config.json` and your model edits) |
| Roll back | `python3 ft.py rollback`, then restart |
| Move to another folder | remove the service (`--remove`), move the folder, run the service script again from the new folder |
| Move to another computer | copy the whole `frontiertwin` folder (keeps settings and your model edits), then follow this guide on the new computer |
| Remove completely | remove the service (`--remove` / `-Remove`), then delete the `frontiertwin` folder |

Restart commands: Ubuntu `sudo systemctl restart frontiertwin`; Windows `Stop-ScheduledTask FrontierTwin; Start-ScheduledTask FrontierTwin`; macOS `launchctl kickstart -k gui/$(id -u)/com.frontiertwin`; Docker `docker compose up -d --build`.

---

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| `python3: command not found` / `'py' is not recognized` | Install Python (step 1 of your OS); on Windows open a new PowerShell after installing |
| `running scripts is disabled on this system` (Windows) | Run the script with `powershell -ExecutionPolicy Bypass -File ...` as shown |
| `Permission denied` running `start.sh` or a service script | `chmod +x start.sh ft.py service/*.sh` |
| macOS: "cannot be opened because the developer cannot be verified" | `xattr -dr com.apple.quarantine ~/frontiertwin` |
| Page does not open after enabling the service | Check the log for the port actually used: Ubuntu `journalctl -u frontiertwin -n 20`, Windows `frontiertwin.log`, macOS `~/Library/Logs/frontiertwin.log` |
| Port 8080 busy | Terminal start asks for another port; the service picks the next free one and logs it; fix it in Settings (gear icon) or `config.json` |
| Other machines cannot connect | `host` must be `0.0.0.0` in `config.json`; open the firewall (sections 2.5, 3.5, 4.5) |
| Service starts then stops | Run `python3 ft.py serve` in a terminal in the same folder to see the error |
| Install tab: "One-click install runs only from a browser on this computer" | Use `http://localhost:<port>` on that computer, or set `allow_remote_install` to `true` |
| Automatic updates show "not reachable" | That machine has no internet access to openrouter.ai / huggingface.co; the dashboard still works with the shipped data |

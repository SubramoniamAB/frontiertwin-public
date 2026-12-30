#!/usr/bin/env python3
"""
FrontierTwin: self-hosted control script (Python 3.8+, standard library only).

Developer: Subramoniam AB (SAB)

  python3 ft.py serve                 Start the dashboard (default http://0.0.0.0:8080)
  python3 ft.py refresh               Rebuild data from models.json + overrides.json
  python3 ft.py refresh --catalog URL Merge a newer catalog (URL or file), then rebuild
  python3 ft.py refresh --discover    Also add new open models from Hugging Face that fit one Spark
  python3 ft.py refresh --auto        Run every enabled source (as the automatic updater does)
  python3 ft.py sources               Show automatic-update sources and when they last ran
  python3 ft.py add FILE.json         Add / replace models (kept across upgrades)
  python3 ft.py check-update          Compare with the release manifest in config.json
  python3 ft.py upgrade --from ZIP|URL  Install a new app release (backs up first, keeps your data)
  python3 ft.py rollback              Restore the most recent backup
  python3 ft.py version

Layout:
  index.html            dashboard (no external dependencies)
  data/models.json      catalog the page polls every 60 s
  data/models.js        same catalog for file:// (double-click) mode
  data/overrides.json   your own additions; never overwritten by upgrades
  config.json           host, port, catalog_url, update_manifest_url
  backups/              zip of the app before each upgrade
"""
import argparse
import contextlib
import datetime as dt
import functools
import http.server
import io
import json
import os
import re
import platform
import shutil
import subprocess
import uuid
from collections import deque
import socket
import socketserver
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(APP_DIR, "data")
MODELS_JSON = os.path.join(DATA_DIR, "models.json")
MODELS_JS = os.path.join(DATA_DIR, "models.js")
OVERRIDES_JSON = os.path.join(DATA_DIR, "overrides.json")
CONFIG_JSON = os.path.join(APP_DIR, "config.json")
BACKUP_DIR = os.path.join(APP_DIR, "backups")
VERSION_FILE = os.path.join(APP_DIR, "VERSION")

# DGX Spark sizing (128 GB unified, ~119 GB usable by the GPU, 273 GB/s)
SPARK_USABLE_GB = 119
SPARK_BW_GBS = 273
KV_RUNTIME_GB = 8
TIGHT_GB = 95
BYTES_4BIT = 0.55            # ~4.4 bits/param incl. scales
BW_EFFICIENCY = 0.6
HF_API = "https://huggingface.co/api/models"
HTTP_TIMEOUT_S = 30
KEEP_PATHS = ("data/overrides.json", "config.json")   # never replaced by an upgrade
CHANGELOG_MAX = 40

DEFAULT_CONFIG = {
    "host": "0.0.0.0",
    "port": 8080,
    "catalog_url": "",
    "update_manifest_url": "",
    "discover_limit": 60,
    "discover_max_age_days": 120,
    "allow_web_refresh": True,       # header refresh button may rebuild data
    "web_refresh_discover": False,   # legacy; the button now runs the enabled sources
    "auto_refresh_hours": 24,        # 0 = off; server re-checks for new models on this interval
    "sources": {
        "openrouter": True,            # new frontier releases (no key needed)
        "huggingface": True,           # new open models that fit one Spark (no key needed)
        "artificial_analysis": False,  # scores via free API key (aa_api_key)
    },
    "aa_api_key": "",
    "allow_install": True,           # Install tab may run downloads on this computer
    "allow_remote_install": False,   # also from browsers on other machines (default: localhost only)
}
# ---- one-click install ----
SAFE_ARG = re.compile(r"^[A-Za-z0-9._/:+@-]{1,200}$")   # model handles go into argv, never a shell
IMG_VLLM_SPARK = "nvcr.io/nvidia/vllm:26.10-py3"
IMG_VLLM_X86 = "vllm/vllm-openai:v0.33.0"
SPARK_GPU_UTIL = "0.7"
X86_GPU_UTIL = "0.9"
INSTALL_CTX = 32768
LLAMA_PORT, VLLM_PORT = "30000", "8000"
JOB_LOG_LINES = 4000
JOBS = {}
JOBS_LOCK = threading.Lock()
READY_MARKS = ("server is listening", "HTTP server listening", "Application startup complete", "success")
OPENROUTER_API = "https://openrouter.ai/api/v1/models"
AA_API = "https://artificialanalysis.ai/api/v2/data/llms/models"
# OpenRouter provider prefix -> vendor shown in the app (closed frontier vendors only)
FRONTIER_PROVIDERS = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google", "x-ai": "xAI",
                      "meta": "Meta", "amazon": "Amazon", "mistralai": "Mistral", "nvidia": "NVIDIA"}
OPEN_NAME_HINTS = ("gpt-oss", "gemma", "llama", "nemotron-nano", "-oss", "mistral-small", "ministral", "devstral")
FIT_MIN_POINTS = 4               # models with both BenchLM and AA scores needed to convert AA -> BenchLM
SECONDS_PER_HOUR = 3600
AUTO_STATE = {"last": None, "next": None, "result": None, "running": False}
REFRESH_LOCK = threading.Lock()
MIN_PORT = 1024                 # below this needs admin/root
MAX_PORT = 65535
PORT_SCAN_SPAN = 50             # how far to look for a free port suggestion
SWITCH_GRACE_S = 4              # old listener stays up while the page redirects
# Windows SO_REUSEADDR lets two servers share a port; only reuse on POSIX
REUSE_ADDR = os.name != "nt"


# ---------- small helpers ----------
def today():
    return dt.date.today().isoformat()


def app_version():
    try:
        with open(VERSION_FILE) as f:
            return f.read().strip()
    except OSError:
        return "0.0.0"


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_atomic(path, text):
    # Write next to the target, then rename: the server never serves a half-written file
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def config():
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(load_json(CONFIG_JSON, {}) or {})
    return cfg


def fetch_bytes(src):
    if os.path.exists(src):
        with open(src, "rb") as f:
            return f.read()
    req = urllib.request.Request(src, headers={"User-Agent": "FrontierTwin/" + app_version()})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as r:
        return r.read()


def vkey(v):
    return tuple(int(x) if x.isdigit() else 0 for x in str(v).split("."))


# ---------- data ----------
def load_catalog():
    data = load_json(MODELS_JSON)
    if not data or "models" not in data:
        sys.exit("data/models.json is missing or invalid. Restore it from a backup or the release zip.")
    return data


def save_catalog(data):
    data["models"].sort(key=lambda m: (m.get("kind", ""), m.get("family", ""), m.get("id", "")))
    text = json.dumps(data, indent=1, ensure_ascii=False)
    write_atomic(MODELS_JSON, text)
    write_atomic(MODELS_JS, "window.FT_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n")


def log(data, text):
    cl = data.setdefault("meta", {}).setdefault("changelog", [])
    cl.insert(0, {"date": today(), "text": text})
    del cl[CHANGELOG_MAX:]


def merge_models(data, incoming, source, force=False):
    """Insert new models; replace existing ones when the incoming copy is newer (or force)."""
    by_id = {m["id"]: i for i, m in enumerate(data["models"])}
    added, updated = [], []
    for m in incoming:
        if not isinstance(m, dict) or not m.get("id") or not m.get("name"):
            continue
        if m["id"] not in by_id:
            m.setdefault("added", today())
            data["models"].append(m)
            added.append(m["name"])
            continue
        cur = data["models"][by_id[m["id"]]]
        if force or str(m.get("updated", "")) >= str(cur.get("updated", "")):
            if m != cur:
                data["models"][by_id[m["id"]]] = m
                updated.append(m["name"])
    if added:
        log(data, f"Added from {source}: " + ", ".join(added[:12]) + (" …" if len(added) > 12 else ""))
    if updated:
        log(data, f"Updated from {source}: " + ", ".join(updated[:12]) + (" …" if len(updated) > 12 else ""))
    return added, updated


def discover_hf(data, cfg):
    """Add recent open text-generation models from Hugging Face that fit one Spark at 4-bit, as 'pending'."""
    url = (f"{HF_API}?pipeline_tag=text-generation&sort=trendingScore&limit={int(cfg['discover_limit'])}"
           "&expand[]=safetensors&expand[]=createdAt&expand[]=downloads")
    try:
        items = json.loads(fetch_bytes(url))
    except Exception as e:   # network blocked, proxy, rate limit
        print(f"  discover: Hugging Face not reachable ({e}); skipped")
        return []
    have = {m.get("deploy", {}).get("hf", "").lower() for m in data["models"]}
    cutoff = (dt.date.today() - dt.timedelta(days=int(cfg["discover_max_age_days"]))).isoformat()
    found = []
    for it in items:
        repo = it.get("id", "")
        params = (it.get("safetensors") or {}).get("total")
        created = (it.get("createdAt") or "")[:10]
        if not repo or not params or repo.lower() in have or created < cutoff:
            continue
        if any(t in repo.lower() for t in ("gguf", "-awq", "-gptq", "lora", "adapter")):
            continue
        p_b = params / 1e9
        mem = round(p_b * BYTES_4BIT + KV_RUNTIME_GB, 1)
        if mem > SPARK_USABLE_GB:
            continue
        # Dense estimate; MoE models are faster than this
        tps = round(BW_EFFICIENCY * SPARK_BW_GBS / max(p_b * BYTES_4BIT, 0.5), 1)
        mid = "hf-" + repo.lower().replace("/", "--").replace(".", "-")
        found.append({
            "id": mid, "kind": "pending", "name": repo.split("/")[-1], "vendor": repo.split("/")[0],
            "family": repo.split("/")[-1].split("-")[0], "version": created,
            "open": True, "paramsTotal": round(p_b, 1), "released": created,
            "spark": {"fit": "tight" if mem > TIGHT_GB else "native", "quant": "4-bit (est.)", "memGB": mem,
                      "tps": {"decode": tps}, "tpsSource": "estimated", "runtime": "vLLM / llama.cpp"},
            "deploy": {"hf": repo, "verified": ["hf"]},
            "bestFor": "Discovered on Hugging Face; awaiting benchmark scores",
            "scores": {}, "sources": ["https://huggingface.co/" + repo], "updated": today(),
        })
    return found


# ---------- commands ----------
def refresh_args(**kw):
    base = dict(catalog=None, discover=False, auto=False, openrouter=False, aa=False)
    base.update(kw)
    return argparse.Namespace(**base)


def norm(name):
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def split_family(name):
    """'Claude Opus 5.6' -> ('Claude Opus', '5.6'); 'GPT-6.3 Astra' -> ('GPT Astra', '6.3')."""
    m = re.search(r"(\d+(?:\.\d+)*)", name)
    if not m:
        return name.strip(), today()
    fam = (name[:m.start()] + name[m.end():]).replace("-", " ")
    return re.sub(r"\s+", " ", fam).strip(), m.group(1)


def discover_openrouter(data, cfg):
    """New frontier releases from OpenRouter's public model list (no key). Added with no score."""
    try:
        items = json.loads(fetch_bytes(OPENROUTER_API)).get("data", [])
    except Exception as e:
        print(f"  openrouter: not reachable ({e}); skipped")
        return []
    have = {norm(m.get("name")) for m in data["models"]}
    cutoff = dt.datetime.now().timestamp() - int(cfg["discover_max_age_days"]) * 86400
    found = []
    for it in items:
        mid = str(it.get("id", ""))
        prov = mid.split("/")[0]
        if prov not in FRONTIER_PROVIDERS or ":" in mid:
            continue
        if any(h in mid.lower() for h in OPEN_NAME_HINTS):
            continue
        if (it.get("created") or 0) < cutoff:
            continue
        name = str(it.get("name", "")).split(": ", 1)[-1].strip()
        if not name or norm(name) in have:
            continue
        fam, ver = split_family(name)
        pr = it.get("pricing") or {}
        try:
            price = f"${float(pr.get('prompt', 0)) * 1e6:.2f} / ${float(pr.get('completion', 0)) * 1e6:.2f}"
        except (TypeError, ValueError):
            price = None
        mods = (it.get("architecture") or {}).get("input_modalities") or []
        created = dt.date.fromtimestamp(it.get("created")).isoformat() if it.get("created") else today()
        found.append({
            "id": "or-" + re.sub(r"[^a-z0-9]+", "-", mid.split("/")[-1].lower()).strip("-"),
            "kind": "frontier", "name": name, "vendor": FRONTIER_PROVIDERS[prov], "family": fam, "version": ver,
            "open": False, "contextK": round((it.get("context_length") or 0) / 1000) or None,
            "price": price, "vision": "image" in mods, "scores": {}, "released": created,
            "notes": "Discovered on OpenRouter; awaiting benchmark scores.",
            "sources": ["https://openrouter.ai/" + mid], "updated": today(),
        })
        have.add(norm(name))
    return found


def aa_fit(data):
    """Least-squares line BenchLM overall = a * AA index + b, from models that have both."""
    pts = [(m["aaIndex"], m["scores"]["overall"]) for m in data["models"]
           if m.get("aaIndex") is not None and (m.get("scores") or {}).get("overall") is not None and not m.get("scoreEstimate")]
    if len(pts) < FIT_MIN_POINTS:
        return None
    n = len(pts)
    mx = sum(x for x, _ in pts) / n
    my = sum(y for _, y in pts) / n
    var = sum((x - mx) ** 2 for x, _ in pts)
    if not var:
        return None
    a = sum((x - mx) * (y - my) for x, y in pts) / var
    return a, my - a * mx


def apply_aa_scores(data, cfg):
    """Fill AA index for catalog models; give unscored models an estimated overall score."""
    key = cfg.get("aa_api_key")
    if not key:
        print("  artificial analysis: no aa_api_key in config.json; skipped")
        return 0
    try:
        req = urllib.request.Request(AA_API, headers={"x-api-key": key, "User-Agent": "FrontierTwin/" + app_version()})
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as r:
            rows = json.loads(r.read()).get("data", [])
    except Exception as e:
        print(f"  artificial analysis: not reachable ({e}); skipped")
        return 0
    by_name = {}
    for r in rows:
        ev = r.get("evaluations") or {}
        idx = ev.get("artificial_analysis_intelligence_index")
        if idx is not None:
            by_name[norm(r.get("name"))] = idx
            by_name.setdefault(norm(r.get("slug")), idx)
    changed = 0
    for m in data["models"]:
        idx = by_name.get(norm(m.get("name"))) or by_name.get(norm(m.get("id")))
        if idx is None or m.get("aaIndex") == idx:
            continue
        m["aaIndex"] = idx
        m["updated"] = today()
        changed += 1
    fit = aa_fit(data)
    if not fit:
        return changed
    a, b = fit
    for m in data["models"]:
        sc = m.get("scores") or {}
        if m.get("aaIndex") is None or (sc.get("overall") is not None and not m.get("scoreEstimate")):
            continue
        est = round(a * m["aaIndex"] + b, 1)
        if sc.get("overall") == est:
            continue
        m["scores"] = dict(sc, overall=est)
        m["scoreEstimate"] = True
        m["scoreSource"] = "AA Intelligence Index converted to BenchLM scale"
        if m.get("kind") == "pending":
            m["kind"] = "local"
        log(data, f"Scored {m['name']}: overall {est} (estimated from AA index {m['aaIndex']})")
        changed += 1
    return changed


def run_auto_refresh(trigger="timer", buf=None):
    """Runs every enabled source; used by the scheduler and the page's refresh button."""
    AUTO_STATE["running"] = True
    try:
        out = buf or io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_refresh(refresh_args(auto=True))
        lines = [ln.strip() for ln in out.getvalue().splitlines() if ln.strip()]
        AUTO_STATE["result"] = lines[-1] if lines else "Refreshed."
    except SystemExit as e:
        AUTO_STATE["result"] = f"Refresh failed: {e}"
    finally:
        AUTO_STATE["last"] = dt.datetime.now().isoformat(timespec="minutes")
        AUTO_STATE["running"] = False
        schedule_next()
    if trigger == "timer":
        print(f"[auto] {AUTO_STATE['last']}: {AUTO_STATE['result']}")


def schedule_next():
    h = float(config().get("auto_refresh_hours") or 0)
    AUTO_STATE["next"] = (dt.datetime.now() + dt.timedelta(hours=h)).isoformat(timespec="minutes") if h else None


def auto_loop():
    # Wakes every minute; runs when the scheduled time has passed
    schedule_next()
    while True:
        time.sleep(60)
        nxt = AUTO_STATE.get("next")
        if not nxt or AUTO_STATE["running"]:
            continue
        if dt.datetime.now().isoformat(timespec="minutes") >= nxt:
            run_auto_refresh()


def cmd_sources(args):
    cfg = config()
    h = cfg.get("auto_refresh_hours")
    print(f"Automatic updates: {'every ' + format(h, 'g') + ' h (while ft.py serve runs)' if h else 'off'}")
    for k, v in (cfg.get("sources") or {}).items():
        extra = " (key set)" if k == "artificial_analysis" and cfg.get("aa_api_key") else (" (needs aa_api_key)" if k == "artificial_analysis" else "")
        print(f"  {k:20s} {'on ' if v else 'off'}{extra}")
    meta = (load_json(MODELS_JSON, {}) or {}).get("meta", {})
    print(f"Data last refreshed: {meta.get('lastRefreshed', '-')}")


def cmd_refresh(args):
    cfg = config()
    data = load_catalog()
    catalog = args.catalog or cfg.get("catalog_url")
    if catalog:
        try:
            remote = json.loads(fetch_bytes(catalog))
            a, u = merge_models(data, remote.get("models", []), "catalog")
            print(f"  catalog: {len(a)} added, {len(u)} updated")
            # Remote changelog entries we don't have yet
            seen = {(c["date"], c["text"]) for c in data["meta"].get("changelog", [])}
            for c in reversed(remote.get("meta", {}).get("changelog", [])):
                if (c.get("date"), c.get("text")) not in seen:
                    data["meta"]["changelog"].insert(0, c)
        except Exception as e:
            print(f"  catalog: could not load {catalog} ({e}); skipped")
    src = cfg.get("sources") or {}
    auto = getattr(args, "auto", False)
    if getattr(args, "openrouter", False) or (auto and src.get("openrouter")):
        a, _ = merge_models(data, discover_openrouter(data, cfg), "OpenRouter")
        print(f"  openrouter: {len(a)} new frontier models")
    if args.discover or (auto and src.get("huggingface")):
        a, _ = merge_models(data, discover_hf(data, cfg), "Hugging Face discovery")
        print(f"  huggingface: {len(a)} new Spark-sized models")
    if getattr(args, "aa", False) or (auto and src.get("artificial_analysis")):
        n = apply_aa_scores(data, cfg)
        print(f"  artificial analysis: {n} models scored or updated")
    ov = load_json(OVERRIDES_JSON, {}) or {}
    if ov.get("models"):
        a, u = merge_models(data, ov["models"], "overrides.json", force=True)
        print(f"  overrides: {len(a)} added, {len(u)} replaced")
    data["meta"]["lastRefreshed"] = today()
    save_catalog(data)
    n = {k: sum(1 for m in data["models"] if m.get("kind") == k) for k in ("frontier", "local", "pending")}
    print(f"Refreshed {today()}: {n['frontier']} frontier, {n['local']} local, {n['pending']} pending. Open pages update within 60 s.")


def cmd_add(args):
    new = load_json(args.file)
    if new is None:
        sys.exit(f"Cannot read {args.file} as JSON.")
    items = new.get("models", [new]) if isinstance(new, dict) else new
    ov = load_json(OVERRIDES_JSON, {}) or {}
    ov.setdefault("models", [])
    ids = {m["id"]: i for i, m in enumerate(ov["models"])}
    for m in items:
        if not m.get("id") or not m.get("name") or m.get("kind") not in ("frontier", "local", "pending"):
            sys.exit("Each model needs id, name and kind (frontier | local | pending).")
        m.setdefault("updated", today())
        if m["id"] in ids:
            ov["models"][ids[m["id"]]] = m
        else:
            ov["models"].append(m)
    write_atomic(OVERRIDES_JSON, json.dumps(ov, indent=1, ensure_ascii=False))
    print(f"Saved {len(items)} model(s) to data/overrides.json")
    cmd_refresh(refresh_args())


def backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    name = f"frontiertwin-{app_version()}-{dt.datetime.now():%Y%m%d-%H%M%S}.zip"
    path = os.path.join(BACKUP_DIR, name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(APP_DIR):
            dirs[:] = [d for d in dirs if d not in ("backups", "__pycache__")]
            for f in files:
                full = os.path.join(root, f)
                z.write(full, os.path.relpath(full, APP_DIR))
    return path


def install_zip(blob, keep_newer_data=True):
    z = zipfile.ZipFile(io.BytesIO(blob))
    names = z.namelist()
    # Accept a zip with files at the root or inside one top-level folder
    prefix = ""
    if "index.html" not in names:
        tops = {n.split("/")[0] for n in names if "/" in n}
        top = next(iter(tops)) if len(tops) == 1 else None
        if top and f"{top}/index.html" in names:
            prefix = top + "/"
        else:
            sys.exit("This zip is not a FrontierTwin release (no index.html).")
    new_ver = z.read(prefix + "VERSION").decode().strip() if prefix + "VERSION" in names else "?"
    local = load_json(MODELS_JSON, {}) or {}
    for n in names:
        if not n.startswith(prefix) or n.endswith("/"):
            continue
        rel = n[len(prefix):]
        if rel in KEEP_PATHS and os.path.exists(os.path.join(APP_DIR, rel)):
            continue
        if rel in ("data/models.json", "data/models.js") and keep_newer_data:
            incoming = json.loads(z.read(prefix + "data/models.json"))
            if str(local.get("meta", {}).get("lastRefreshed", "")) > str(incoming.get("meta", {}).get("lastRefreshed", "")):
                continue
        dest = os.path.join(APP_DIR, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(z.read(n))
    return new_ver


def cmd_upgrade(args):
    cur = app_version()
    blob = fetch_bytes(args.source)
    path = backup()
    print(f"Backed up {cur} to {os.path.relpath(path, APP_DIR)}")
    new = install_zip(blob, keep_newer_data=not args.replace_data)
    # New app code may change the schema: merge the newer catalog and re-apply overrides
    cmd_refresh(refresh_args())
    print(f"Upgraded {cur} -> {new}. Restart 'ft.py serve' (or the service/container) to load new server code.")


def cmd_rollback(args):
    if not os.path.isdir(BACKUP_DIR) or not os.listdir(BACKUP_DIR):
        sys.exit("No backups found.")
    files = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".zip"))
    target = args.backup or files[-1]
    with open(os.path.join(BACKUP_DIR, target), "rb") as f:
        blob = f.read()
    install_zip(blob, keep_newer_data=False)
    print(f"Restored {target}. Restart the server.")


def cmd_check_update(args):
    url = args.manifest or config().get("update_manifest_url")
    if not url:
        sys.exit('Set "update_manifest_url" in config.json (a JSON file: {"version": "1.1.0", "url": "https://.../frontiertwin-1.1.0.zip", "notes": "..."}).')
    man = json.loads(fetch_bytes(url))
    cur = app_version()
    if vkey(man.get("version", "0")) > vkey(cur):
        print(f"Update available: {cur} -> {man['version']}\n  {man.get('notes', '')}\n  Install: python3 ft.py upgrade --from {man['url']}")
    else:
        print(f"Up to date ({cur}).")


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        if self.path.startswith("/data/"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.split("?")[0] == "/api/version":
            meta = (load_json(MODELS_JSON, {}) or {}).get("meta", {})
            cfg = config()
            body = json.dumps({"version": app_version(), "dataAsOf": meta.get("lastRefreshed"),
                               "auto": {"hours": cfg.get("auto_refresh_hours"), "sources": cfg.get("sources"),
                                        "aaKeySet": bool(cfg.get("aa_api_key")), **{k: v for k, v in AUTO_STATE.items() if k != "running"}}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        route = self.path.split("?")[0]
        if route == "/api/system":
            self._json(200, system_info(self.client_address[0]))
            return
        if route.startswith("/api/jobs/"):
            job = JOBS.get(route.split("/")[3])
            if not job:
                self._json(404, {"ok": False, "message": "No such job."})
                return
            try:
                since = int(self._query("since") or 0)
            except ValueError:
                since = 0
            self._json(200, job_view(job, since))
            return
        if route == "/api/settings":
            self._json(200, {"host": HUB.host, "port": HUB.port, "configPort": int(config()["port"])})
            return
        if route == "/api/port-check":
            port = parse_port(self._query("port"))
            if port is None:
                self._json(400, {"ok": False, "message": f"Enter a number from {MIN_PORT} to {MAX_PORT}."})
                return
            free = port == HUB.port or port_free(HUB.host, port)
            self._json(200, {"ok": True, "port": port, "free": free, "current": port == HUB.port,
                             "suggest": None if free else next_free(HUB.host, port + 1)})
            return
        if self.path.startswith(("/backups", "/config.json", "/ft.py")):
            self.send_error(404)
            return
        super().do_GET()

    def do_POST(self):
        route = self.path.split("?")[0]
        if route == "/api/port":
            self._post_port()
            return
        if route == "/api/autoupdate":
            self._post_autoupdate()
            return
        if route == "/api/install":
            self._post_install()
            return
        if route == "/api/install-batch":
            self._post_install_batch()
            return
        if route.startswith("/api/jobs/") and route.endswith("/stop"):
            job = JOBS.get(route.split("/")[3])
            if job and job["proc"] and job["proc"].poll() is None:
                job["stopped"] = True
                job["proc"].terminate()
            self._json(200, {"ok": True})
            return
        # Manual refresh from the page's header button
        if route != "/api/refresh":
            self.send_error(404)
            return
        cfg = config()
        if not cfg.get("allow_web_refresh", True):
            self._json(403, {"ok": False, "message": "Web refresh is disabled in config.json (allow_web_refresh)."})
            return
        if not REFRESH_LOCK.acquire(blocking=False):
            self._json(409, {"ok": False, "message": "A refresh is already running."})
            return
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                run_auto_refresh(trigger="button", buf=buf)
            lines = [ln.strip() for ln in buf.getvalue().splitlines() if ln.strip()]
            self._json(200, {"ok": True, "message": lines[-1] if lines else "Refreshed.", "log": lines})
        except SystemExit as e:
            self._json(500, {"ok": False, "message": str(e)})
        finally:
            REFRESH_LOCK.release()

    def _query(self, key):
        from urllib.parse import urlparse, parse_qs
        return (parse_qs(urlparse(self.path).query).get(key) or [""])[0]

    def _post_port(self):
        # Settings dialog: start on a new port, save it, retire this listener
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            body = {}
        port = parse_port(body.get("port"))
        if port is None:
            self._json(400, {"ok": False, "message": f"Enter a number from {MIN_PORT} to {MAX_PORT}."})
            return
        if port == HUB.port:
            self._json(200, {"ok": True, "port": port, "message": f"Already running on port {port}."})
            return
        try:
            HUB.switch(port)
        except OSError:
            self._json(409, {"ok": False, "port": port, "suggest": next_free(HUB.host, port + 1),
                             "message": f"Port {port} is in use or blocked. Enter a different port."})
            return
        save_port(port)
        self._json(200, {"ok": True, "port": port,
                         "message": f"Now running on port {port}. Saved to config.json for the next start."})

    def _post_install(self):
        ok, why = install_allowed(self.client_address[0])
        if not ok:
            self._json(403, {"ok": False, "message": why})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            self._json(400, {"ok": False, "message": "Invalid request."})
            return
        plan, err = install_plan(str(body.get("model", "")), str(body.get("runtime", "")))
        if err:
            self._json(400, {"ok": False, "message": err})
            return
        token = body.get("hfToken") if isinstance(body.get("hfToken"), str) else ""
        job = start_job(plan, token.strip())
        self._json(200, {"ok": True, "job": job["id"]})

    def _post_install_batch(self):
        ok, why = install_allowed(self.client_address[0])
        if not ok:
            self._json(403, {"ok": False, "message": why})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            self._json(400, {"ok": False, "message": "Invalid request."})
            return
        items = body.get("items") if isinstance(body.get("items"), list) else []
        plan, err = batch_plan(items[:BATCH_MAX])
        if err:
            self._json(400, {"ok": False, "message": err})
            return
        job = start_job(plan, "")
        self._json(200, {"ok": True, "job": job["id"]})

    def _post_autoupdate(self):
        # Settings dialog: interval, sources, optional AA key
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            self._json(400, {"ok": False, "message": "Invalid request."})
            return
        cfg = load_json(CONFIG_JSON, {}) or {}
        hours = body.get("hours")
        if hours is not None:
            try:
                cfg["auto_refresh_hours"] = max(0, float(hours))
            except (TypeError, ValueError):
                self._json(400, {"ok": False, "message": "Interval must be a number of hours."})
                return
        if isinstance(body.get("sources"), dict):
            cur = dict(DEFAULT_CONFIG["sources"], **(cfg.get("sources") or {}))
            cur.update({k: bool(v) for k, v in body["sources"].items() if k in DEFAULT_CONFIG["sources"]})
            cfg["sources"] = cur
        if isinstance(body.get("aa_api_key"), str) and body["aa_api_key"].strip():
            cfg["aa_api_key"] = body["aa_api_key"].strip()
        write_atomic(CONFIG_JSON, json.dumps(cfg, indent=2))
        schedule_next()
        h = config()["auto_refresh_hours"]
        self._json(200, {"ok": True, "message": "Saved. " + (f"Next automatic check in {h:g} h." if h else "Automatic checks are off.")})

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *a):
        if os.environ.get("FT_ACCESS_LOG"):
            super().log_message(fmt, *a)


# ---------- one-click install ----------
#
#   page ──POST /api/install {model, runtime}──> install_plan() builds argv lists from the catalog
#                                                 │ (never from the browser's text)
#   page <──GET /api/jobs/<id>?since=n── log ──── start_job(): runs each step, streams output
#
def tool_version(cmd):
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe] + cmd[1:], capture_output=True, text=True, timeout=10)
        line = (out.stdout or out.stderr).strip().splitlines()
        return line[0][:60] if line else "installed"
    except (OSError, subprocess.SubprocessError):
        return "installed"


def mem_gb():
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/meminfo") as f:
                kb = int(f.readline().split()[1])
            return round(kb / 1024 / 1024)
        if sys.platform == "darwin":
            out = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5)
            return round(int(out.stdout.strip()) / 1024 ** 3)
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MS()
            st.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            return round(st.ullTotalPhys / 1024 ** 3)
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        return None
    return None


def gpu_info():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None, None
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        first = out.stdout.strip().splitlines()[0].split(",")
        name = first[0].strip()
        try:
            gmem = round(int(first[1].strip()) / 1024)
        except (ValueError, IndexError):
            gmem = None                       # GB10 reports unified memory as N/A
        return name, gmem
    except (OSError, IndexError, subprocess.SubprocessError):
        return None, None


def is_local(addr):
    return addr in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def install_allowed(addr):
    cfg = config()
    if not cfg.get("allow_install", True):
        return False, "One-click install is turned off (allow_install in config.json)."
    if not is_local(addr) and not cfg.get("allow_remote_install"):
        return False, "For safety, one-click install runs only from a browser on this computer (http://localhost). Set allow_remote_install to true in config.json to allow other machines."
    return True, ""


def system_info(addr):
    gpu, gmem = gpu_info()
    is_spark = bool(gpu and "GB10" in gpu) or os.path.exists("/etc/dgx-release")
    if sys.platform == "darwin":
        os_key, os_name = "mac", "macOS " + platform.mac_ver()[0]
    elif os.name == "nt":
        os_key, os_name = "win", "Windows " + platform.release()
    else:
        os_key = "spark" if is_spark else "linux"
        os_name = "DGX OS" if is_spark else "Linux"
    try:
        free = round(shutil.disk_usage(os.path.expanduser("~")).free / 1024 ** 3)
    except OSError:
        free = None
    ok, why = install_allowed(addr)
    return {
        "osKey": os_key, "osName": os_name, "arch": platform.machine(), "memGB": mem_gb(),
        "gpu": gpu, "gpuMemGB": None if is_spark else gmem, "diskFreeGB": free,
        "tools": {
            "ollama": tool_version(["ollama", "--version"]),
            "llama-server": tool_version(["llama-server", "--version"]),
            "docker": tool_version(["docker", "--version"]),
            "lms": tool_version(["lms", "version"]),
            "mlx_lm": "installed" if shutil.which("mlx_lm.server") else None,
        },
        "installAllowed": ok, "installReason": why,
    }


def install_plan(model_id, runtime):
    """Returns ({title, steps:[argv]}, error). Arguments come only from the catalog."""
    data = load_json(MODELS_JSON, {}) or {}
    m = next((x for x in data.get("models", []) if x.get("id") == model_id and x.get("kind") in ("local", "pending")), None)
    if not m:
        return None, "Unknown model."
    d = m.get("deploy") or {}
    gpu, _ = gpu_info()
    spark = bool(gpu and "GB10" in gpu) or os.path.exists("/etc/dgx-release")
    if runtime == "ollama":
        tag = d.get("ollama") or ("hf.co/" + d["gguf"] if d.get("gguf") else None)
        if not tag or not SAFE_ARG.match(tag):
            return None, "No Ollama package for this model."
        if not shutil.which("ollama"):
            return None, "Ollama is not installed. Run the install step first."
        return {"model": m["id"], "title": f"ollama pull {tag}", "steps": [["ollama", "pull", tag]],
                "done": f"Downloaded. Run: ollama run {tag}"}, None
    if runtime == "llamacpp":
        g = d.get("gguf")
        if not g or not SAFE_ARG.match(g):
            return None, "No GGUF package for this model."
        exe = shutil.which("llama-server")
        if not exe:
            return None, "llama.cpp (llama-server) is not installed. Run the install step first."
        ctx = str(min((m.get("contextK") or 128) * 1024, INSTALL_CTX))
        return {"model": m["id"], "title": f"llama-server -hf {g}", "serve": True,
                "steps": [[exe, "-hf", g, "--host", "0.0.0.0", "--port", LLAMA_PORT, "-c", ctx, "-ngl", "999"]],
                "done": f"Serving on http://localhost:{LLAMA_PORT} (stop it with the Stop button)."}, None
    if runtime == "vllm":
        hf = d.get("hf")
        if not hf or not SAFE_ARG.match(hf):
            return None, "No Hugging Face checkpoint for vLLM."
        if os.name == "nt" or sys.platform == "darwin":
            return None, "vLLM one-click install needs Linux or DGX OS with an NVIDIA GPU."
        if not shutil.which("docker"):
            return None, "Docker is not installed. Run the install step first."
        img = d.get("image") if d.get("image") and SAFE_ARG.match(d["image"]) else (IMG_VLLM_SPARK if spark else IMG_VLLM_X86)
        name = "ft-" + re.sub(r"[^a-z0-9-]", "-", m["id"])
        length = str(min((m.get("contextK") or 128) * 1024, 131072))
        serve = [] if img.startswith("vllm/vllm-openai") else ["vllm", "serve"]
        extra = [a for a in str(d.get("vllmArgs", "")).split() if SAFE_ARG.match(a)]   # JSON-valued flags are skipped
        cache = os.path.expanduser("~/.cache/huggingface")
        return {"model": m["id"], "title": f"vLLM {hf}", "serve": True, "steps": [
            ["docker", "pull", img],
            ["docker", "rm", "-f", name],
            ["docker", "run", "-d", "--name", name, "--gpus", "all", "--ipc=host", "-p", f"{VLLM_PORT}:{VLLM_PORT}",
             "-e", "HF_TOKEN", "-v", f"{cache}:/root/.cache/huggingface", img] + serve +
            [hf, "--max-model-len", length, "--gpu-memory-utilization", SPARK_GPU_UTIL if spark else X86_GPU_UTIL] + extra,
            ["docker", "logs", "-f", name]],
            "done": f"Serving on http://localhost:{VLLM_PORT}/v1 (container {name}; stop with: docker rm -f {name})."}, None
    return None, "This runtime installs through its own app; follow the steps on the page."


BATCH_MAX = 100
QUANT_RE = re.compile(r"^[A-Za-z0-9_]{1,24}$")


def batch_step(model_id, runtime, models):
    """Download-only argv for one model, or (None, reason)."""
    m = models.get(model_id)
    if not m:
        return None, "unknown model"
    d = m.get("deploy") or {}
    if runtime == "ollama":
        tag = d.get("ollama") or ("hf.co/" + d["gguf"] if d.get("gguf") else None)
        if not tag or not SAFE_ARG.match(tag):
            return None, "no Ollama package"
        if not shutil.which("ollama"):
            return None, "Ollama not installed"
        return ["ollama", "pull", tag], None
    hf = shutil.which("hf")
    if runtime in ("vllm", "mlx"):
        repo = d.get("hf") if runtime == "vllm" else d.get("mlx")
        if not repo or not SAFE_ARG.match(repo):
            return None, "no Hugging Face package"
        if not hf:
            return None, "hf CLI not installed (pip install -U huggingface_hub)"
        return [hf, "download", repo], None
    if runtime == "llamacpp":
        g = d.get("gguf") or ""
        repo, _, quant = g.partition(":")
        if not repo or not SAFE_ARG.match(repo):
            return None, "no GGUF package"
        if not hf:
            return None, "hf CLI not installed (pip install -U huggingface_hub)"
        argv = [hf, "download", repo]
        if quant and QUANT_RE.match(quant):
            argv += ["--include", f"*{quant}*"]
        return argv, None
    return None, "installs through its own app"


def batch_plan(items):
    data = load_json(MODELS_JSON, {}) or {}
    models = {m.get("id"): m for m in data.get("models", []) if m.get("kind") in ("local", "pending", "frontier")}
    steps, skipped = [], []
    for it in items:
        if not isinstance(it, dict):
            continue
        argv, why = batch_step(str(it.get("model", "")), str(it.get("runtime", "")), models)
        name = (models.get(it.get("model")) or {}).get("name", it.get("model"))
        if argv:
            steps.append(argv)
        else:
            skipped.append(f"{name}: {why}")
    if not steps:
        return None, "Nothing to download on this computer. " + "; ".join(skipped[:5])
    return {"model": "batch", "title": f"batch download of {len(steps)} models", "steps": steps, "continue": True,
            "skipped": skipped, "done": f"Finished {len(steps)} downloads" + (f"; skipped {len(skipped)}: " + "; ".join(skipped[:5]) if skipped else ".")}, None


def _pump(job, proc):
    # Splits on \r too, so progress bars show as separate lines
    buf = ""
    for chunk in iter(lambda: proc.stdout.read(256), ""):
        buf += chunk
        parts = re.split(r"[\r\n]", buf)
        buf = parts.pop()
        for line in parts:
            if line.strip():
                job["lines"].append(line.rstrip())
                job["count"] += 1
                if job["plan"].get("serve") and any(k.lower() in line.lower() for k in READY_MARKS):
                    job["ready"] = True
    if buf.strip():
        job["lines"].append(buf.rstrip())
        job["count"] += 1


def _run_job(job, token):
    env = dict(os.environ)
    if token:
        env["HF_TOKEN"] = token
    plan = job["plan"]
    for i, argv in enumerate(plan["steps"]):
        if job.get("stopped"):
            break
        job["lines"].append("$ " + " ".join(argv))
        job["count"] += 1
        try:
            proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
                                    errors="replace", bufsize=1)
        except OSError as e:
            job["status"] = f"Failed to start {argv[0]}: {e}"
            job["running"] = False
            return
        job["proc"] = proc
        _pump(job, proc)
        rc = proc.wait()
        is_rm = argv[:3] == ["docker", "rm", "-f"]
        if rc != 0 and not is_rm and not job.get("stopped"):
            if plan.get("continue"):
                job.setdefault("failed", []).append(" ".join(argv[1:3]))
                job["lines"].append(f"! failed (exit {rc}); continuing with the next model")
                job["count"] += 1
                continue
            job["status"] = f"Step failed (exit {rc}): {' '.join(argv[:3])} … See the log."
            job["running"] = False
            return
    job["running"] = False
    fails = job.get("failed") or []
    job["status"] = "Stopped." if job.get("stopped") else plan["done"] + (f" {len(fails)} failed: " + ", ".join(fails[:5]) if fails else "")


def start_job(plan, token):
    jid = uuid.uuid4().hex[:12]
    job = {"id": jid, "plan": plan, "lines": deque(maxlen=JOB_LOG_LINES), "count": 0, "running": True,
           "status": "Running: " + plan["title"], "proc": None, "ready": False, "started": dt.datetime.now().isoformat(timespec="seconds")}
    with JOBS_LOCK:
        JOBS[jid] = job
    threading.Thread(target=_run_job, args=(job, token), daemon=True).start()
    return job


def job_view(job, since):
    lines = list(job["lines"])
    first = job["count"] - len(lines)            # index of lines[0] in the full log
    start = max(since - first, 0)
    status = job["status"]
    if job["running"] and job.get("ready"):
        status = "Ready: " + job["plan"]["done"]
    return {"ok": True, "lines": lines[start:], "next": job["count"], "running": job["running"],
            "statusText": status, "model": job["plan"]["model"]}


# ---------- ports ----------
def parse_port(v):
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return None
    if n < MIN_PORT or n > MAX_PORT:
        return None
    return n


def port_free(host, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if REUSE_ADDR:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host or "0.0.0.0", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def next_free(host, start):
    for p in range(start, min(start + PORT_SCAN_SPAN, MAX_PORT + 1)):
        if port_free(host, p):
            return p
    return None


def save_port(port):
    cfg = load_json(CONFIG_JSON, {}) or {}
    cfg["port"] = port
    write_atomic(CONFIG_JSON, json.dumps(cfg, indent=2))


def ask_port(host, port):
    """Port busy: ask in a terminal; pick the next free one when unattended.

    Returns (port, prompted); only a port the user typed or accepted is saved.
    """
    prompted = False
    while not port_free(host, port):
        suggest = next_free(host, port + 1)
        if not sys.stdin or not sys.stdin.isatty():
            if suggest is None:
                sys.exit(f"Port {port} is in use and no free port found nearby.")
            print(f"Port {port} is in use; using {suggest} instead.")
            return suggest, False
        ans = input(f"Port {port} is in use. Enter another port [{suggest}] (q to quit): ").strip()
        prompted = True
        if ans.lower() == "q":
            sys.exit("Stopped.")
        if not ans and suggest:
            port = suggest
            continue
        p = parse_port(ans)
        if p is None:
            print(f"  Enter a number from {MIN_PORT} to {MAX_PORT}.")
            continue
        port = p
    return port, prompted


class ServerHub:
    """Runs the HTTP listener in a thread so the page can move it to another port."""

    def __init__(self):
        self.host, self.port, self.server = "0.0.0.0", None, None
        self.lock = threading.Lock()

    def _start(self, port):
        handler = functools.partial(Handler, directory=APP_DIR)
        cls = type("FTServer", (socketserver.ThreadingTCPServer,), {"allow_reuse_address": REUSE_ADDR, "daemon_threads": True})
        srv = cls((self.host, port), handler)          # raises OSError if busy
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv

    def start(self, host, port):
        self.host, self.port = host, port
        self.server = self._start(port)

    def switch(self, port):
        with self.lock:
            new = self._start(port)
            old = self.server
            self.server, self.port = new, port
        shown = "localhost" if self.host in ("0.0.0.0", "") else self.host
        print(f"Moved to http://{shown}:{port} (old port closes in {SWITCH_GRACE_S} s)")

        def retire():
            time.sleep(SWITCH_GRACE_S)
            old.shutdown()
            old.server_close()
        threading.Thread(target=retire, daemon=True).start()

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()


HUB = ServerHub()


def cmd_serve(args):
    cfg = config()
    host = args.host or cfg["host"]
    port = parse_port(args.port or cfg["port"])
    if port is None:
        sys.exit(f"Port must be a number from {MIN_PORT} to {MAX_PORT}.")
    port, asked = ask_port(host, port)
    if asked and port != parse_port(cfg["port"]):
        save_port(port)
        print(f"Saved port {port} to config.json.")
    try:
        HUB.start(host, port)
    except OSError as e:
        sys.exit(f"Cannot start on port {port}: {e}")
    shown = "localhost" if host in ("0.0.0.0", "") else host
    print(f"FrontierTwin {app_version()} serving at http://{shown}:{port}  (Ctrl+C to stop)")
    print("Change the port any time from the page: Settings (gear icon).")
    if float(config().get("auto_refresh_hours") or 0):
        print(f"Automatic updates every {config()['auto_refresh_hours']:g} h (Settings or config.json).")
    threading.Thread(target=auto_loop, daemon=True).start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        HUB.stop()
        print("\nStopped.")


def main():
    # pythonw (Windows autostart) has no console: keep output in frontiertwin.log
    if sys.stdout is None or sys.stderr is None:
        log = open(os.path.join(APP_DIR, "frontiertwin.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log
    p = argparse.ArgumentParser(prog="ft.py", description="FrontierTwin self-hosted control")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="start the dashboard")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.set_defaults(fn=cmd_serve)
    r = sub.add_parser("refresh", help="rebuild data; optionally merge a catalog or discover new models")
    r.add_argument("--catalog", help="URL or path of a newer models.json")
    r.add_argument("--discover", action="store_true", help="add new Spark-sized open models from Hugging Face")
    r.add_argument("--openrouter", action="store_true", help="add new frontier releases from OpenRouter")
    r.add_argument("--aa", action="store_true", help="fetch Artificial Analysis scores (needs aa_api_key)")
    r.add_argument("--auto", action="store_true", help="run every source enabled in config.json")
    r.set_defaults(fn=cmd_refresh)
    a = sub.add_parser("add", help="add/replace models from a JSON file (kept in overrides.json)")
    a.add_argument("file")
    a.set_defaults(fn=cmd_add)
    c = sub.add_parser("check-update", help="check the release manifest")
    c.add_argument("--manifest")
    c.set_defaults(fn=cmd_check_update)
    u = sub.add_parser("upgrade", help="install a new release zip (URL or path)")
    u.add_argument("--from", dest="source", required=True)
    u.add_argument("--replace-data", action="store_true", help="take the release's models.json even if yours is newer")
    u.set_defaults(fn=cmd_upgrade)
    b = sub.add_parser("rollback", help="restore a backup (latest by default)")
    b.add_argument("backup", nargs="?")
    b.set_defaults(fn=cmd_rollback)
    so = sub.add_parser("sources", help="show automatic-update settings")
    so.set_defaults(fn=cmd_sources)
    v = sub.add_parser("version")
    v.set_defaults(fn=lambda _: print(app_version()))
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()

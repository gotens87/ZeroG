"""Tailscale card for Galaxy. Port of ops_patches/galaxy_tailscale (gotens87/openpilot ops branch).

Status comes from the local tailscaled socket. The connect action restarts or
re-enables tailscaled, keeps /data/tailscale/state, and only brings the node up
when it is logged out. Long work runs in a daemon thread so handle() returns
inside the service timeout; the card shows busy until it finishes.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import tarfile
import threading
import time

ROOT = Path("/data/tailscale")
SYSTEM_UNIT = Path("/etc/systemd/system/tailscaled.service")
PACKAGES = "https://pkgs.tailscale.com/stable/"
ARCH = "arm64"
DEFAULT_HOSTNAME = "tici-the-galaxy"
MESSAGE_MAX = 256
STATUS_TTL = 10.0

_lock = threading.Lock()
_busy = False
_message = None
_status_cache = None
_status_cache_at = 0.0


def clip_message(text):
  if text is None:
    return None
  text = " ".join(str(text).split())
  if not text:
    return None
  return text[:MESSAGE_MAX]


class SubprocessRunner:
  def run(self, args, timeout=30):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


_runner = SubprocessRunner()


def unit_text(root):
  root = str(root)
  return f"""[Unit]
    Description=Tailscale node agent
    After=network.target

    [Service]
    ExecStart={root}/tailscaled \\
      --tun=userspace-networking \\
      --socks5-server=localhost:1055 \\
      --state={root}/state/tailscaled.state \\
      --socket={root}/tailscaled.sock \\
      --statedir={root}/state
    Restart=on-failure
    RestartSec=5

    [Install]
    WantedBy=multi-user.target
"""


def _sudo(args, timeout=30):
  result = _runner.run(["sudo", "-n", *args], timeout=timeout)
  if result.returncode != 0:
    raise RuntimeError(clip_message(result.stderr.strip() or result.stdout.strip()) or "Tailscale setup failed.")
  return result


def _status_json(fresh=False):
  global _status_cache, _status_cache_at
  socket = ROOT / "tailscaled.sock"
  if not socket.exists():
    with _lock:
      _status_cache = None
    return None
  now = time.monotonic()
  if not fresh:
    with _lock:
      cached = _status_cache
      age = now - _status_cache_at
    if cached is not None and age < STATUS_TTL:
      return cached
  try:
    result = _runner.run([str(ROOT / "tailscale"), "--socket", str(socket), "status", "--json"], timeout=5)
    parsed = json.loads(result.stdout) if result.returncode == 0 else None
  except (OSError, ValueError, subprocess.SubprocessError):
    parsed = None
  with _lock:
    _status_cache = parsed
    _status_cache_at = time.monotonic()
  return parsed


def snapshot():
  with _lock:
    busy = _busy
    message = _message
  body = {
    "state": "not_installed",
    "busy": busy,
    "hostname": None,
    "ips": [],
    "auth_url": None,
    "version": None,
    "message": clip_message(message),
  }
  if not ((ROOT / "tailscale").is_file() and (ROOT / "tailscaled").is_file()):
    return body
  status = _status_json()
  if status is None:
    body["state"] = "offline"
    return body
  body["hostname"] = (status.get("Self") or {}).get("HostName") or None
  body["ips"] = list(status.get("TailscaleIPs") or [])[:4]
  body["auth_url"] = status.get("AuthURL") or None
  body["version"] = status.get("Version") or None
  backend = status.get("BackendState")
  if backend == "Running":
    body["state"] = "online"
  elif backend in ("NeedsLogin", "NoState"):
    body["state"] = "needs_login"
  elif backend == "Starting" and busy:
    body["state"] = "starting"
  else:
    body["state"] = "offline"
  return body


def _is_active():
  result = _runner.run(["sudo", "-n", "systemctl", "is-active", "tailscaled"], timeout=10)
  return result.returncode == 0 and result.stdout.strip() == "active"


def _is_enabled():
  result = _runner.run(["sudo", "-n", "systemctl", "is-enabled", "tailscaled"], timeout=10)
  return result.returncode == 0


def _latest_version():
  result = _runner.run(["curl", "-fsSL", PACKAGES], timeout=30)
  if result.returncode != 0:
    raise RuntimeError("Failed to download Tailscale archive.")
  found = re.findall(r"tailscale_(\d+\.\d+\.\d+)_" + ARCH, result.stdout)
  if not found:
    raise RuntimeError("Failed to download Tailscale archive.")
  return max(found, key=lambda item: tuple(int(part) for part in item.split(".")))


def _ensure_binaries():
  if (ROOT / "tailscale").is_file() and (ROOT / "tailscaled").is_file():
    return
  ROOT.mkdir(parents=True, exist_ok=True)
  version = _latest_version()
  tgz_path = ROOT / "tailscale.tgz"
  result = _runner.run(["curl", "-fsSL", f"{PACKAGES}tailscale_{version}_{ARCH}.tgz", "-o", str(tgz_path)], timeout=120)
  if result.returncode != 0:
    raise RuntimeError("Failed to download Tailscale archive.")
  prefix = f"tailscale_{version}_{ARCH}/"
  with tarfile.open(tgz_path) as archive:
    for name in ("tailscale", "tailscaled"):
      member = archive.getmember(prefix + name)
      if not member.isreg():
        raise RuntimeError("Failed to download Tailscale archive.")
      reader = archive.extractfile(member)
      target = ROOT / name
      target.write_bytes(reader.read())
      target.chmod(0o755)


def _remount_ro():
  last = None
  for _ in range(5):
    try:
      _sudo(["mount", "-o", "ro,remount", "/"], timeout=15)
      return
    except Exception as error:
      last = error
      time.sleep(0.4)
  raise last


def _install_unit():
  error = None
  remount_error = None
  try:
    _sudo(["mount", "-o", "rw,remount", "/"])
    _sudo(["cp", str(ROOT / "tailscaled.service"), str(SYSTEM_UNIT)])
    _sudo(["systemctl", "daemon-reload"])
    _sudo(["systemctl", "enable", "--now", "tailscaled"])
  except Exception as caught:
    error = caught
  finally:
    try:
      _remount_ro()
    except Exception as caught:
      remount_error = caught
  if remount_error is not None:
    with _lock:
      global _message
      _message = clip_message("Root filesystem stayed writable.")
  if error is not None:
    raise error


def _ensure_system_unit():
  local = ROOT / "tailscaled.service"
  if not local.is_file():
    local.write_text(unit_text(ROOT))
  wanted = local.read_text()
  try:
    current = SYSTEM_UNIT.read_text()
  except OSError:
    current = None
  if current != wanted or not _is_enabled():
    _install_unit()
    return
  if not _is_active():
    _sudo(["systemctl", "restart", "tailscaled"])


def _wait_socket():
  socket = ROOT / "tailscaled.sock"
  for _ in range(150):
    if socket.exists():
      return
    time.sleep(0.2)
  raise RuntimeError("Tailscale did not start.")


def _prefs_hostname():
  socket = ROOT / "tailscaled.sock"
  if not socket.exists():
    return DEFAULT_HOSTNAME
  try:
    result = _runner.run([str(ROOT / "tailscale"), "--socket", str(socket), "debug", "prefs"], timeout=5)
    if result.returncode != 0:
      return DEFAULT_HOSTNAME
    prefs = json.loads(result.stdout) or {}
  except (OSError, ValueError, subprocess.SubprocessError):
    return DEFAULT_HOSTNAME
  name = prefs.get("Hostname") or prefs.get("hostname") or ""
  name = name.strip() if isinstance(name, str) else ""
  return name or DEFAULT_HOSTNAME


def _up_settled(status):
  if not status:
    return False
  if status.get("BackendState") == "Running":
    return True
  return status.get("BackendState") in ("NeedsLogin", "NoState") and bool(status.get("AuthURL"))


def _bring_up():
  status = _status_json(fresh=True)
  if _up_settled(status):
    return
  args = ["sudo", "-n", str(ROOT / "tailscale"), "--socket", str(ROOT / "tailscaled.sock"),
          "up", "--hostname", _prefs_hostname(), "--timeout", "60s"]
  result = None
  timed_out = False
  try:
    result = _runner.run(args, timeout=70)
  except subprocess.TimeoutExpired:
    timed_out = True
  status = _status_json(fresh=True)
  if _up_settled(status):
    return
  if (not timed_out and result is not None and result.returncode == 0 and status
      and status.get("BackendState") in ("NeedsLogin", "NoState")):
    return
  detail = (result.stderr or result.stdout or "").strip() if result is not None else ""
  raise RuntimeError(clip_message(detail) or "Tailscale did not come up.")


def _job():
  _ensure_binaries()
  _ensure_system_unit()
  _wait_socket()
  status = _status_json(fresh=True)
  if (status or {}).get("BackendState") == "Running":
    return
  _bring_up()


def _run():
  global _busy, _message, _status_cache
  try:
    _job()
  except Exception as error:
    extra = clip_message(error)
    with _lock:
      existing = _message
      if extra and existing:
        _message = clip_message(f"{extra} {existing}")
      elif extra:
        _message = extra
  finally:
    with _lock:
      _busy = False
      _status_cache = None


def _connect():
  global _busy, _message
  with _lock:
    if _busy:
      return {"started": False, "message": "Tailscale is already working."}
    _busy = True
    _message = None
  thread = threading.Thread(target=_run, daemon=True)
  try:
    thread.start()
  except Exception:
    with _lock:
      _busy = False
    raise
  return {"started": True}


STATE_TEXT = {
  "online": "Online",
  "offline": "Offline",
  "needs_login": "Needs login",
  "starting": "Starting",
  "not_installed": "Not installed",
}


def _view():
  snap = snapshot()
  label = STATE_TEXT.get(snap["state"], snap["state"])
  if snap["busy"]:
    label = f"{label} (working)"
  detail = snap["message"] or snap["hostname"] or ""
  if snap["state"] == "online" and snap["ips"]:
    detail = (str(snap["hostname"] or "") + " " + str(snap["ips"][0])).strip()
  return {
    "value": label,
    "detail": detail[:128],
    "state": snap["state"],
    "auth_url": (snap["auth_url"] or "")[:128],
  }


def handle(event, data, context):
  if event == "action":
    if data.get("id") == "connect":
      _connect()
    return _view()
  return _view()

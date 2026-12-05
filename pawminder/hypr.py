"""Talk to Hyprland over its IPC sockets (what hyprctl does)."""

from __future__ import annotations

import json
import os
import socket


def _dir():
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not sig:
        return None
    run = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    return os.path.join(run, "hypr", sig)


def available():
    d = _dir()
    return bool(d and os.path.exists(os.path.join(d, ".socket.sock")))


def request(cmd, timeout=0.5):
    """Send one command to Hyprland; returns the decoded JSON reply or None."""
    d = _dir()
    if not d:
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(os.path.join(d, ".socket.sock"))
            s.sendall(f"j/{cmd}".encode())
            chunks = []
            while True:
                b = s.recv(65536)
                if not b:
                    break
                chunks.append(b)
        return json.loads(b"".join(chunks) or b"null")
    except (OSError, ValueError):
        return None


def cursor():
    r = request("cursorpos")
    if isinstance(r, dict) and "x" in r:
        return (r["x"], r["y"])
    return None


def monitors():
    r = request("monitors")
    return r if isinstance(r, list) else []


def focused_monitor():
    for m in monitors():
        if m.get("focused"):
            return m
    ms = monitors()
    return ms[0] if ms else None


def monitor_box(m):
    """(x, y, width, height) of a monitor in logical (scaled) pixels."""
    scale = m.get("scale", 1) or 1
    w, h = m["width"] / scale, m["height"] / scale
    if m.get("transform", 0) % 2 == 1:
        w, h = h, w
    return (m["x"], m["y"], w, h)


def fullscreen_on(monitor_name):
    """True if the active workspace on that monitor has a fullscreen window."""
    mon = next((m for m in monitors() if m.get("name") == monitor_name), None)
    if not mon:
        return False
    ws_id = (mon.get("activeWorkspace") or {}).get("id")
    for ws in request("workspaces") or []:
        if ws.get("id") == ws_id:
            return bool(ws.get("hasfullscreen"))
    return False


def event_socket():
    """Connected socket streaming Hyprland events ("name>>data\\n"), or None."""
    d = _dir()
    if not d:
        return None
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(os.path.join(d, ".socket2.sock"))
        s.setblocking(False)
        return s
    except OSError:
        return None

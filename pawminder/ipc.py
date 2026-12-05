"""A tiny Unix socket so the CLI and keybinds can talk to the running cat."""

from __future__ import annotations

import os
import socket

COMMANDS = ("toggle", "show", "hide", "notes", "settings", "set", "reload", "say", "quit", "remind", "quiet", "ping")


def socket_path():
    run = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/pawminder-{os.getuid()}"
    os.makedirs(run, exist_ok=True)
    return os.path.join(run, "pawminder.sock")


def send(command, timeout=1.0):
    """Send a command line to the running Marasi. Returns its reply, or None
    if Marasi isn't running."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(socket_path())
            s.sendall(command.encode() + b"\n")
            s.shutdown(socket.SHUT_WR)
            reply = b""
            while True:
                b = s.recv(4096)
                if not b:
                    break
                reply += b
            return reply.decode().strip()
    except OSError:
        return None


def running():
    return send("ping", timeout=0.5) == "pong"


def listen():
    """Bind the control socket (replacing a stale one). Raises if running."""
    path = socket_path()
    if running():
        raise RuntimeError("Marasi is already running")
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(path)
    os.chmod(path, 0o600)
    s.listen(8)
    s.setblocking(False)
    return s

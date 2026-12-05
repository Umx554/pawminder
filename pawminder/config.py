"""Config at ~/.config/pawminder/config.toml, plus the current Omarchy theme."""

from __future__ import annotations

import os
import tomllib

DEFAULTS = {
    "size": 1.5,            # art units -> screen px (1.5 = about 96 px wide)
    "speed": 1.0,           # walking speed multiplier
    "morning": "09:00",     # daily summary time
    "quiet": False,         # start in quiet mode
    "chatter": True,        # a rare "mrrp" when there's nothing to say
    "follow": True,         # follow the cursor at all
    "follow_level": 3,      # how often: 0 never ... 5 a lot
    "night_start": 23,      # sleepier from this hour...
    "night_end": 7,         # ...until this hour
    "idle_sleep_minutes": 5,
}

TEMPLATE = """# Marasi config. Delete a line to use the default.
size = 1.5            # how big Marasi is (1.0 small, 1.5 normal, 2.0 big)
speed = 1.0           # walking speed
morning = "09:00"     # when the daily reminder summary appears
quiet = false         # start in quiet mode (no wandering, no chatter)
chatter = true        # a rare "mrrp" when there's nothing to remind you of
follow = true         # follow the mouse cursor at all
follow_level = 3      # how often she follows it: 0 never, 1 rarely, 3 often, 5 a lot
night_start = 23      # Marasi sleeps more between these hours
night_end = 7
idle_sleep_minutes = 5
"""


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    path = os.path.join(base, "pawminder")
    old = os.path.join(base, "marasi")   # the project's earlier name
    if not os.path.exists(path) and os.path.isdir(old):
        os.rename(old, path)
    return path


def load():
    cfg = dict(DEFAULTS)
    path = os.path.join(config_dir(), "config.toml")
    try:
        with open(path, "rb") as f:
            user = tomllib.load(f)
        for k, v in user.items():
            if k in DEFAULTS and isinstance(v, type(DEFAULTS[k])) or (
                    k in DEFAULTS and isinstance(DEFAULTS[k], float) and isinstance(v, int)):
                cfg[k] = v
    except FileNotFoundError:
        pass
    except (tomllib.TOMLDecodeError, OSError) as e:
        print(f"pawminder: ignoring config ({e})")
    return cfg


def write_template():
    os.makedirs(config_dir(), exist_ok=True)
    path = os.path.join(config_dir(), "config.toml")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(TEMPLATE)
    return path


THEME_FALLBACK = {
    "background": "#1e1e2e", "foreground": "#cdd6f4", "accent": "#f5a97f",
    "lighter_background": "#313244", "dark_foreground": "#6c7086",
    "light_foreground": "#a6adc8", "red": "#f38ba8", "selection": "#45475a",
}


def theme_colors():
    """Colours from the active Omarchy theme, with sensible fallbacks."""
    colors = dict(THEME_FALLBACK)
    state = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    for path in (os.path.join(state, "omarchy/current/theme/colors.toml"),
                 os.path.expanduser("~/.config/omarchy/current/theme/colors.toml")):
        try:
            with open(path, "rb") as f:
                data = tomllib.load(f)
            for k, v in data.items():
                if isinstance(v, str) and v.startswith("#"):
                    colors[k] = v
            break
        except (OSError, tomllib.TOMLDecodeError):
            continue
    return colors


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

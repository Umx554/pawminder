"""Config at ~/.config/pawminder/config.toml, plus the current Omarchy theme."""

from __future__ import annotations

import os
import tomllib

DEFAULTS = {
    "name": "Marasi",       # the cat's name
    "fur": "white",         # preset name or "#rrggbb"
    "eyes": "odd",          # odd, blue, copper, green, gold
    "accent": "theme",      # "theme" (follow Omarchy) or "#rrggbb"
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

COMMENTS = {
    "name": "the cat's name",
    "fur": "white, cream, silver, blue, ginger, chocolate, black, or \"#rrggbb\"",
    "eyes": "odd, blue, copper, green or gold",
    "accent": "\"theme\" follows your Omarchy theme, or \"#rrggbb\"",
    "size": "how big she is (1.0 small, 1.5 normal, 2.0 big)",
    "speed": "walking speed",
    "morning": "when the daily reminder summary appears",
    "quiet": "start in quiet mode (no wandering, no chatter)",
    "chatter": "a rare \"mrrp\" when there's nothing to remind you of",
    "follow": "follow the mouse cursor at all",
    "follow_level": "how often she follows it: 0 never, 1 rarely, 3 often, 5 a lot",
    "night_start": "she sleeps more between these hours",
    "night_end": "",
    "idle_sleep_minutes": "curl up after this long without mouse movement",
}

LIMITS = {"size": (0.8, 3.0), "speed": (0.3, 3.0), "follow_level": (0, 5),
          "night_start": (0, 23), "night_end": (0, 23), "idle_sleep_minutes": (1, 240)}


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    path = os.path.join(base, "pawminder")
    old = os.path.join(base, "marasi")   # the project's earlier name
    if not os.path.exists(path) and os.path.isdir(old):
        os.rename(old, path)
    return path


def config_path():
    return os.path.join(config_dir(), "config.toml")


def _valid(k, v):
    d = DEFAULTS[k]
    if isinstance(d, bool):
        return isinstance(v, bool)
    if isinstance(d, float):
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if isinstance(d, int):
        return isinstance(v, int) and not isinstance(v, bool)
    return isinstance(v, str)


def clean(cfg):
    """Fill in defaults, drop bad values and clamp numbers to sane ranges."""
    out = dict(DEFAULTS)
    for k, v in cfg.items():
        if k in DEFAULTS and _valid(k, v):
            if k in LIMITS:
                lo, hi = LIMITS[k]
                v = type(DEFAULTS[k])(min(max(v, lo), hi))
            out[k] = v
    out["name"] = " ".join(str(out["name"]).split())[:24] or DEFAULTS["name"]
    return out


def parse_value(key, text):
    """Turn command-line text into the right type for a config key."""
    if key not in DEFAULTS:
        raise KeyError(f"unknown setting '{key}'. Settings: {', '.join(DEFAULTS)}")
    d = DEFAULTS[key]
    t = text.strip()
    if isinstance(d, bool):
        if t.lower() in ("1", "true", "yes", "on"):
            return True
        if t.lower() in ("0", "false", "no", "off"):
            return False
        raise ValueError(f"{key} must be on or off")
    if isinstance(d, float):
        return float(t)
    if isinstance(d, int):
        return int(t)
    return t


def load():
    try:
        with open(config_path(), "rb") as f:
            return clean(tomllib.load(f))
    except FileNotFoundError:
        return dict(DEFAULTS)
    except (tomllib.TOMLDecodeError, OSError) as e:
        print(f"pawminder: ignoring config ({e})")
        return dict(DEFAULTS)


def _toml(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".") if v != int(v) else f"{v:.1f}"
    if isinstance(v, int):
        return str(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def render(cfg):
    lines = ["# Pawminder config. The settings card (gear icon in the notes) writes",
             "# this file too. Delete a line to use the default."]
    for k in DEFAULTS:
        line = f"{k} = {_toml(cfg.get(k, DEFAULTS[k]))}"
        if COMMENTS.get(k):
            line = f"{line:<21} # {COMMENTS[k]}"
        lines.append(line)
    return "\n".join(lines) + "\n"


def save(cfg):
    os.makedirs(config_dir(), exist_ok=True)
    tmp = config_path() + ".tmp"
    with open(tmp, "w") as f:
        f.write(render(clean(cfg)))
    os.replace(tmp, config_path())


def write_template():
    if not os.path.exists(config_path()):
        save(load())
    return config_path()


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

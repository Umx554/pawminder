"""The settings page inside the notes card (behind the gear icon).

Every change applies live and is saved to config.toml a moment later.
"""

from __future__ import annotations

import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import art, config, dates  # noqa: E402

ACCENTS = ["#e68e0d", "#f5a97f", "#f38ba8", "#c6a0f6", "#8aadf4", "#8bd5ca",
           "#a6da95", "#ed8796"]


def _rgb(hx):
    return config.hex_rgb(hx)


def _norm_hex(text):
    t = text.strip()
    if not t:
        return None
    if not t.startswith("#"):
        t = "#" + t
    try:
        art._hex(t)
    except ValueError:
        return None
    if len(t) == 4:
        t = "#" + "".join(c * 2 for c in t[1:])
    return t.lower()


class Swatch(Gtk.Button):
    """A round colour button. Draws a ring when selected."""

    def __init__(self, value, colors, tooltip, on_pick, size=22):
        super().__init__()
        self.value = value
        self.colors = colors          # one colour, or two for eye pairs
        self.selected = False
        self.add_css_class("flat")
        self.add_css_class("swatch")
        self.set_tooltip_text(tooltip)
        self.area = Gtk.DrawingArea()
        w = size if len(colors) == 1 else size + 14
        self.area.set_content_width(w + 6)
        self.area.set_content_height(size + 6)
        self.area.set_draw_func(self._draw)
        self.set_child(self.area)
        self.connect("clicked", lambda *_: on_pick(value))

    def set_selected(self, on):
        if on != self.selected:
            self.selected = on
            self.area.queue_draw()

    def _draw(self, area, cr, w, h):
        r = (h - 6) / 2
        n = len(self.colors)
        xs = [w / 2] if n == 1 else [w / 2 - r * 0.62, w / 2 + r * 0.62]
        rr = r if n == 1 else r * 0.62
        for x, c in zip(xs, self.colors):
            cr.set_source_rgb(*_rgb(c))
            cr.arc(x, h / 2, rr, 0, 2 * math.pi)
            cr.fill_preserve()
            cr.set_source_rgba(0, 0, 0, 0.35)
            cr.set_line_width(1)
            cr.stroke()
            if n == 2:   # a pupil makes the eye pairs read as eyes
                cr.set_source_rgb(0.13, 0.11, 0.10)
                cr.save()
                cr.translate(x, h / 2)
                cr.scale(0.45, 1)
                cr.arc(0, 0, rr * 0.7, 0, 2 * math.pi)
                cr.restore()
                cr.fill()
        if self.selected:
            fg = self.get_color()
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.95)
            cr.set_line_width(2)
            if n == 1:
                cr.arc(w / 2, h / 2, r + 2.5, 0, 2 * math.pi)
            else:   # a pill around the pair of eyes
                rad = (h - 2) / 2
                cr.new_sub_path()
                cr.arc(1 + rad, h / 2, rad, math.pi / 2, 3 * math.pi / 2)
                cr.arc(w - 1 - rad, h / 2, rad, -math.pi / 2, math.pi / 2)
                cr.close_path()
            cr.stroke()


class SettingsPage(Gtk.ScrolledWindow):
    def __init__(self, app):
        super().__init__(vexpand=True)
        self.app = app
        self.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._save_id = 0
        self._loading = False

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.add_css_class("settings")
        box.set_margin_end(6)
        self.set_child(box)

        # live preview of the cat
        self.preview = Gtk.DrawingArea()
        self.preview.set_content_width(120)
        self.preview.set_content_height(96)
        self.preview.set_halign(Gtk.Align.CENTER)
        self.preview.set_draw_func(self._draw_preview)
        box.append(self.preview)

        # name
        box.append(self._group("Name"))
        self.name_entry = Gtk.Entry(placeholder_text="Marasi")
        self.name_entry.set_max_length(24)
        self.name_entry.connect("changed", lambda e: self._set("name", e.get_text()))
        box.append(self.name_entry)

        # fur
        box.append(self._group("Fur colour"))
        self.fur_swatches = []
        fur_row = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                              max_children_per_line=8, min_children_per_line=8,
                              column_spacing=0, row_spacing=0)
        for name, hx in art.FUR_PRESETS.items():
            sw = Swatch(name, [hx], name.capitalize(), lambda v: self._set("fur", v))
            self.fur_swatches.append(sw)
            fur_row.append(sw)
        box.append(fur_row)
        self.fur_hex = self._hex_entry("custom fur  #rrggbb", "fur")
        box.append(self.fur_hex)

        # eyes
        box.append(self._group("Eyes"))
        eye_row = Gtk.Box(spacing=2)
        self.eye_swatches = []
        for name, pair in art.EYE_PRESETS.items():
            sw = Swatch(name, list(pair), name.capitalize(), lambda v: self._set("eyes", v), size=16)
            self.eye_swatches.append(sw)
            eye_row.append(sw)
        box.append(eye_row)

        # accent
        box.append(self._group("Accent colour (card & bubbles)"))
        theme_row, self.theme_switch = self._switch_row("Follow Omarchy theme")
        self.theme_switch.connect("notify::active", self._theme_toggled)
        box.append(theme_row)
        acc_row = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                              max_children_per_line=8, min_children_per_line=8)
        self.acc_swatches = []
        for hx in ACCENTS:
            sw = Swatch(hx, [hx], hx, lambda v: self._set("accent", v))
            self.acc_swatches.append(sw)
            acc_row.append(sw)
        self.acc_row = acc_row
        box.append(acc_row)
        self.acc_hex = self._hex_entry("custom accent  #rrggbb", "accent")
        box.append(self.acc_hex)

        # size, follow, speed
        box.append(self._group("Size"))
        self.size_scale = self._scale(0.8, 2.5, 0.1, "size",
                                      marks=[(1.0, "small"), (1.5, "normal"), (2.0, "big")])
        box.append(self.size_scale)
        box.append(self._group("Follows your cursor"))
        self.follow_scale = self._scale(0, 5, 1, "follow_level", integer=True,
                                        marks=[(0, "never"), (3, "often"), (5, "a lot")])
        box.append(self.follow_scale)
        box.append(self._group("Walking speed"))
        self.speed_scale = self._scale(0.5, 2.0, 0.1, "speed",
                                       marks=[(0.5, "slow"), (1.0, "normal"), (2.0, "fast")])
        box.append(self.speed_scale)

        # behaviour switches
        box.append(self._group("Behaviour"))
        row, self.chatter_switch = self._switch_row("Little meows now and then")
        self.chatter_switch.connect("notify::active",
                                    lambda s, _: self._set("chatter", s.get_active()))
        box.append(row)
        row, self.quiet_switch = self._switch_row("Quiet mode (stays put)")
        self.quiet_switch.connect("notify::active", self._quiet_toggled)
        box.append(row)
        row = Gtk.Box(spacing=6)
        lbl = Gtk.Label(label="Sleeps after idle (min)", xalign=0, hexpand=True)
        self.idle_spin = Gtk.SpinButton.new_with_range(1, 240, 1)
        self.idle_spin.connect("value-changed",
                               lambda s: self._set("idle_sleep_minutes", int(s.get_value())))
        row.append(lbl)
        row.append(self.idle_spin)
        box.append(row)

        # reminders
        box.append(self._group("Daily reminder"))
        row = Gtk.Box(spacing=6)
        row.append(Gtk.Label(label="Summary at", xalign=0, hexpand=True))
        self.morning_entry = Gtk.Entry(placeholder_text="09:00")
        self.morning_entry.add_css_class("small")
        self.morning_entry.set_width_chars(7)
        self.morning_entry.set_max_width_chars(7)
        self.morning_entry.connect("changed", self._morning_changed)
        row.append(self.morning_entry)
        box.append(row)
        self.morning_hint = Gtk.Label(xalign=0)
        self.morning_hint.add_css_class("hint")
        box.append(self.morning_hint)

        reset = Gtk.Button(label="Reset to defaults")
        reset.add_css_class("flat")
        reset.add_css_class("reset")
        reset.set_halign(Gtk.Align.START)
        reset.set_margin_top(8)
        reset.connect("clicked", self._reset)
        box.append(reset)
        box.append(Gtk.Label(label="Your tasks aren't affected by reset.", xalign=0,
                             css_classes=["hint"]))

    # -- building blocks ------------------------------------------------------
    def _group(self, text):
        lbl = Gtk.Label(label=text.upper(), xalign=0)
        lbl.add_css_class("group")
        return lbl

    def _switch_row(self, text):
        row = Gtk.Box(spacing=6)
        row.append(Gtk.Label(label=text, xalign=0, hexpand=True))
        sw = Gtk.Switch(valign=Gtk.Align.CENTER)
        row.append(sw)
        return row, sw

    def _scale(self, lo, hi, step, key, integer=False, marks=()):
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        sc.set_draw_value(False)
        sc.set_hexpand(True)
        for v, label in marks:
            sc.add_mark(v, Gtk.PositionType.BOTTOM, label)

        def changed(s):
            v = s.get_value()
            self._set(key, int(round(v)) if integer else round(v, 2))
        sc.connect("value-changed", changed)
        return sc

    def _hex_entry(self, placeholder, key):
        e = Gtk.Entry(placeholder_text=placeholder)
        e.add_css_class("small")
        e.set_max_length(7)

        def changed(entry):
            if self._loading:
                return
            hx = _norm_hex(entry.get_text())
            entry.remove_css_class("error")
            if hx:
                self._set(key, hx)
            elif entry.get_text().strip():
                entry.add_css_class("error")
        e.connect("changed", changed)
        return e

    # -- state ------------------------------------------------------------------
    def load(self):
        """Fill the widgets from the current config."""
        cfg = self.app.cfg
        self._loading = True
        self.name_entry.set_text(cfg["name"])
        is_preset = cfg["fur"] in art.FUR_PRESETS
        self.fur_hex.set_text("" if is_preset else art.fur_hex(cfg["fur"]))
        theme = cfg["accent"] == "theme"
        self.theme_switch.set_active(theme)
        self.acc_row.set_sensitive(not theme)
        self.acc_hex.set_sensitive(not theme)
        self.acc_hex.set_text("" if theme or cfg["accent"] in ACCENTS else cfg["accent"])
        self.size_scale.set_value(cfg["size"])
        self.follow_scale.set_value(cfg["follow_level"] if cfg["follow"] else 0)
        self.speed_scale.set_value(cfg["speed"])
        self.chatter_switch.set_active(cfg["chatter"])
        self.quiet_switch.set_active(self.app.quiet)
        self.idle_spin.set_value(cfg["idle_sleep_minutes"])
        self.morning_entry.set_text(cfg["morning"])
        self.morning_hint.set_label("")
        self.name_entry.select_region(0, 0)
        self._loading = False
        self._mark()

    def _mark(self):
        cfg = self.app.cfg
        for sw in self.fur_swatches:
            sw.set_selected(sw.value == cfg["fur"])
        for sw in self.eye_swatches:
            sw.set_selected(sw.value == cfg["eyes"])
        for sw in self.acc_swatches:
            sw.set_selected(sw.value == cfg["accent"])
        self.preview.queue_draw()

    def _set(self, key, value):
        if self._loading:
            return
        cfg = dict(self.app.cfg)
        cfg[key] = value
        if key == "follow_level":
            cfg["follow"] = value > 0
        if key == "fur" and value in art.FUR_PRESETS:
            self._loading = True
            self.fur_hex.set_text("")
            self._loading = False
        if key == "accent" and value in ACCENTS:
            self._loading = True
            self.acc_hex.set_text("")
            self._loading = False
        self.app.apply_settings(cfg)
        self._mark()
        self._queue_save()

    def _quiet_toggled(self, switch, _):
        if self._loading:
            return
        self.app.quiet = switch.get_active()   # right-click may have changed it
        self._set("quiet", switch.get_active())

    def _theme_toggled(self, switch, _):
        theme = switch.get_active()
        self.acc_row.set_sensitive(not theme)
        self.acc_hex.set_sensitive(not theme)
        if self._loading:
            return
        if theme:
            self._set("accent", "theme")
        else:
            current = config.theme_colors().get("accent", ACCENTS[0])
            self._set("accent", current if current.startswith("#") else ACCENTS[0])

    def _morning_changed(self, entry):
        if self._loading:
            return
        try:
            t = dates.parse_time(entry.get_text())
        except ValueError as e:
            self.morning_hint.set_label(str(e))
            return
        if t is None:
            self.morning_hint.set_label("")
            return
        hhmm = f"{t.hour:02d}:{t.minute:02d}"
        self.morning_hint.set_label(f"→ every day at {dates.fmt_time(t)}")
        self._set("morning", hhmm)

    def _reset(self, *_):
        cfg = dict(config.DEFAULTS)
        self.app.apply_settings(cfg)
        self._queue_save()
        self.load()

    def _queue_save(self):
        if self._save_id:
            GLib.source_remove(self._save_id)
        self._save_id = GLib.timeout_add(400, self._save)

    def _save(self):
        self._save_id = 0
        try:
            config.save(self.app.cfg)
        except OSError as e:
            print("pawminder: couldn't save settings:", e)
        return False

    def flush(self):
        """Save now if a save is pending (e.g. the card is closing)."""
        if self._save_id:
            GLib.source_remove(self._save_id)
            self._save()

    # -- preview ------------------------------------------------------------------
    def _draw_preview(self, area, cr, w, h):
        k = min(w / art.CANVAS_W, h / art.CANVAS_H)
        cr.translate((w - art.CANVAS_W * k) / 2, (h - art.CANVAS_H * k) / 2)
        cr.scale(k, k)
        art.draw_cat(cr, {"kind": "sit"})

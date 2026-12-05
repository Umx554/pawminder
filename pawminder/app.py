"""The desktop cat: a transparent layer-shell overlay on Hyprland.

One full-screen, click-through layer surface holds Marasi and her speech
bubble. Only the cat's own box takes mouse input; everything else falls
through to your windows. Clicking her opens a small notes card.
"""

from __future__ import annotations

import os
import subprocess
import time as _time
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
import cairo  # noqa: E402
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402
from gi.repository import Gtk4LayerShell as LS  # noqa: E402

from . import art, behavior, config, hypr, ipc, reminders  # noqa: E402
from .notes import NotesCard  # noqa: E402
from .store import Store, data_dir  # noqa: E402

try:
    gi.require_foreign("cairo")
except ImportError:
    pass

PAD = 6  # extra pixels around the cat widget so the outline never clips


def css_for(colors):
    c = colors
    return f"""
window.pawminder-overlay, window.pawminder-overlay > * {{ background: transparent; }}
.pawminder-bubble {{
  background: {c['background']};
  color: {c['foreground']};
  border: 1.5px solid {c['accent']};
  border-radius: 12px;
  padding: 5px 11px;
  font-size: 13px;
  box-shadow: 0 2px 8px alpha(black, 0.35);
}}
.pawminder-bubble.zzz {{ border-color: transparent; background: transparent;
  box-shadow: none; color: {c['light_foreground']}; font-weight: bold; }}
""" + NotesCard.css(colors)


class Overlay(Gtk.Window):
    def __init__(self, app, monitor):
        super().__init__(application=app)
        self.app = app
        self.add_css_class("pawminder-overlay")
        self.set_decorated(False)
        LS.init_for_window(self)
        LS.set_namespace(self, "pawminder")
        LS.set_layer(self, LS.Layer.TOP)
        for edge in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(self, edge, True)
        LS.set_exclusive_zone(self, -1)
        LS.set_keyboard_mode(self, LS.KeyboardMode.NONE)
        if monitor is not None:
            LS.set_monitor(self, monitor)

        self.fixed = Gtk.Fixed()
        self.set_child(self.fixed)

        size = app.cfg["size"]
        self.cat_w = int(art.CANVAS_W * size) + PAD * 2
        self.cat_h = int(art.CANVAS_H * size) + PAD * 2
        self.cat = Gtk.DrawingArea()
        self.cat.set_size_request(self.cat_w, self.cat_h)
        self.cat.set_content_width(self.cat_w)
        self.cat.set_content_height(self.cat_h)
        self.cat.set_draw_func(self._draw_cat)
        self.fixed.put(self.cat, 0, 0)

        self.bubble = Gtk.Label()
        self.bubble.add_css_class("pawminder-bubble")
        self.bubble.set_wrap(True)
        self.bubble.set_max_width_chars(30)
        self.bubble.set_visible(False)
        self.fixed.put(self.bubble, 0, 0)

        # Mouse and touch. The gestures live on the full-screen Fixed, which
        # never moves, so drag offsets stay in steady screen coordinates even
        # though the cat widget itself moves under the pointer.
        drag = Gtk.GestureDrag()
        drag.set_button(1)
        drag.connect("drag-begin", self._drag_begin)
        drag.connect("drag-update", self._drag_update)
        drag.connect("drag-end", self._drag_end)
        self.fixed.add_controller(drag)
        right = Gtk.GestureClick()
        right.set_button(3)
        right.connect("released", self._right_click)
        self.fixed.add_controller(right)

        self._frame_cache = {}
        self._dragging = False
        self._pressed = None       # "cat", "bubble" or None
        self._drag_origin = (0, 0)
        self._catch_all = False
        self._held_input = False   # whole screen takes input during a drag
        self._region_key = None
        self.connect("map", self._on_map)

    def _on_map(self, *_):
        self._region_key = None   # a re-mapped surface starts with no region
        GLib.idle_add(self.update_input_region)

    # -- drawing ----------------------------------------------------------
    def _draw_cat(self, area, cr, w, h):
        brain = self.app.brain
        state = brain.art_state()
        poses = self.app.frames[state]
        idx = brain.frame_index(len(poses))
        surf = self.get_surface()
        scale = surf.get_scale() if surf is not None else 1.0
        key = (state, idx, brain.facing, scale)
        img = self._frame_cache.get(key)
        if img is None:
            # render each frame once, at the screen's real pixel density
            img = cairo.ImageSurface(cairo.FORMAT_ARGB32,
                                     int(self.cat_w * scale), int(self.cat_h * scale))
            img.set_device_scale(scale, scale)
            icr = cairo.Context(img)
            size = self.app.cfg["size"]
            icr.translate(PAD, PAD)
            if brain.facing < 0:
                icr.translate(art.CANVAS_W * size, 0)
                icr.scale(-size, size)
                art.draw_cat(icr, poses[idx], flip=True)
            else:
                icr.scale(size, size)
                art.draw_cat(icr, poses[idx])
            img.flush()
            self._frame_cache[key] = img
        cr.set_source_surface(img, 0, 0)
        cr.paint()

    def cat_origin(self):
        b = self.app.brain
        size = self.app.cfg["size"]
        x = b.x - art.CANVAS_W * size / 2 - PAD
        y = b.y - art.GROUND * size - PAD
        return int(x), int(y)

    def place(self):
        """Move the cat (and bubble) widgets to where the brain says."""
        b = self.app.brain
        x, y = self.cat_origin()
        self.fixed.move(self.cat, x, y)
        text = b.bubble
        if b.state == "sleep" and not text:
            text, zzz = "z z z"[: 1 + 2 * (int(_time.monotonic() / 1.2) % 3)], True
        else:
            zzz = False
        if text:
            if self.bubble.get_label() != text:
                self.bubble.set_label(text)
                self.bubble.set_wrap(len(text) > 32)
            classes = ["pawminder-bubble"] + (["zzz"] if zzz else [])
            if self.bubble.get_css_classes() != classes:
                self.bubble.set_css_classes(classes)
            self.bubble.set_visible(True)
            _, nat = self.bubble.get_preferred_size()
            bw, bh = nat.width, nat.height
            W, H = self.app.screen_size()
            if zzz:
                bx = x + self.cat_w * (0.75 if b.facing > 0 else 0.1)
                by = y + self.cat_h * 0.2 - bh
            else:
                bx = b.x - bw / 2 + b.facing * self.cat_w * 0.18
                by = y + self.cat_h * 0.12 - bh
            bx = min(max(4, bx), W - bw - 4)
            by = max(4, by)
            self.fixed.move(self.bubble, int(bx), int(by))
            self._bubble_rect = (int(bx), int(by), bw, bh)
        else:
            self.bubble.set_visible(False)
            self._bubble_rect = None
        self.cat.queue_draw()
        self.update_input_region()

    def update_input_region(self):
        surface = self.get_surface()
        if surface is None:
            return False
        if self._catch_all or self._held_input:
            if self._region_key == "all":
                return False
            W, H = self.app.screen_size()
            region = cairo.Region(cairo.RectangleInt(0, 0, int(W), int(H)))
            surface.set_input_region(region)
            self._region_key = "all"
            return False
        else:
            bx, by, bw, bh = self.app.brain.bbox()
            rects = [(bx, by, bw, bh)]
            if getattr(self, "_bubble_rect", None) and not self.bubble.has_css_class("zzz"):
                rects.append(self._bubble_rect)
            key = tuple(rects)
            if key == getattr(self, "_region_key", None):
                return False
            self._region_key = key
            region = cairo.Region(cairo.RectangleInt(*rects[0]))
            for r in rects[1:]:
                region.union(cairo.RectangleInt(*r))
            surface.set_input_region(region)
            return False

        return False

    def catch_all_clicks(self, on):
        self._catch_all = on
        self.update_input_region()

    # -- mouse ------------------------------------------------------------
    def _hit(self, x, y):
        bx, by, bw, bh = self.app.brain.bbox()
        if bx - 4 <= x <= bx + bw + 4 and by - 4 <= y <= by + bh + 4:
            return "cat"
        r = getattr(self, "_bubble_rect", None)
        if r and self.bubble.get_visible() and not self.bubble.has_css_class("zzz"):
            if r[0] <= x <= r[0] + r[2] and r[1] <= y <= r[1] + r[3]:
                return "bubble"
        return None

    def _drag_begin(self, gesture, sx, sy):
        self._dragging = False
        self._pressed = self._hit(sx, sy)
        if self._pressed is None:
            # empty overlay: only reachable while the notes card is open
            gesture.set_state(Gtk.EventSequenceState.DENIED)
            self.app.close_notes()
            return
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        b = self.app.brain
        self._drag_origin = (b.x, b.y)
        if self._pressed == "cat":
            # take input across the whole screen until release, so a fast
            # flick can't slip off her and stall the drag
            self._held_input = True
            self.update_input_region()

    def _drag_update(self, gesture, dx, dy):
        if self._pressed != "cat":
            return
        if not self._dragging and (abs(dx) > 4 or abs(dy) > 4):
            self._dragging = True
            self.app.brain.grab()
        if self._dragging:
            b = self.app.brain
            b.x = self._drag_origin[0] + dx
            b.y = self._drag_origin[1] + dy
            b.clamp(*self.app.screen_size())
            self.place()

    def _drag_end(self, gesture, dx, dy):
        pressed, self._pressed = self._pressed, None
        if pressed == "cat":
            if self._dragging:
                self._dragging = False
                self.app.brain.drop()
                self.app.notes_follow_cat()
            else:
                self.app.brain.poke()
                self.app.toggle_notes()
        elif pressed == "bubble":
            self.app.toggle_notes()
        self._held_input = False
        self.update_input_region()

    def _right_click(self, gesture, n, x, y):
        if self._hit(x, y) == "cat":
            self.app.toggle_quiet()

    def clear_cache(self):
        self._frame_cache.clear()
        self.cat.queue_draw()

    def apply_size(self):
        """Resize the cat widget after the size setting changes."""
        size = self.app.cfg["size"]
        self.cat_w = int(art.CANVAS_W * size) + PAD * 2
        self.cat_h = int(art.CANVAS_H * size) + PAD * 2
        self.cat.set_size_request(self.cat_w, self.cat_h)
        self.cat.set_content_width(self.cat_w)
        self.cat.set_content_height(self.cat_h)
        b = self.app.brain
        b.size = size
        b.floor_gap = 6 * size + 4
        b.clamp(*self.app.screen_size())
        self.clear_cache()
        self.place()


class MarasiApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="io.github.umx554.pawminder",
                         flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.cfg = config.load()
        art.set_palette(self.cfg["fur"], self.cfg["eyes"])
        self.store = Store()
        self.frames = {s: art.frames(s) for s in art.STATES}
        self.overlay = None
        self.notes = None
        self.brain = None
        self.user_hidden = False
        self.fs_hidden = False
        self.quiet = self.cfg["quiet"]
        self._last_cursor = None
        self._last_move = _time.monotonic()
        self._last_cursor_poll = 0.0
        self._last_tick = _time.monotonic()
        self._monitor_name = None
        self._monitor_box = (0, 0, 1920, 1080)
        self._ev_buf = b""
        self._fs_check_pending = False
        self.connect("activate", self._activate)

    # -- setup ------------------------------------------------------------
    def _activate(self, app):
        if self.overlay:
            return
        self.ctl = ipc.listen()
        GLib.io_add_watch(self.ctl.fileno(), GLib.PRIORITY_DEFAULT,
                          GLib.IOCondition.IN, self._on_ctl)

        gdk_mon = None
        hm = hypr.focused_monitor()
        if hm:
            self._monitor_name = hm["name"]
            self._monitor_box = hypr.monitor_box(hm)
            mons = Gdk.Display.get_default().get_monitors()
            for i in range(mons.get_n_items()):
                m = mons.get_item(i)
                if m.get_connector() == hm["name"]:
                    gdk_mon = m
        elif (mons := Gdk.Display.get_default().get_monitors()).get_n_items():
            gdk_mon = mons.get_item(0)
            g = gdk_mon.get_geometry()
            self._monitor_box = (g.x, g.y, g.width, g.height)

        self.apply_css()
        render_icon(icon_file())     # match the notification icon to her fur
        W, H = self.screen_size()
        self.brain = behavior.Brain(W, H, size=self.cfg["size"], speed=self.cfg["speed"])
        self.overlay = Overlay(self, gdk_mon)
        self.overlay.present()
        self.brain.x = W * 0.82
        self.brain.y = H - self.brain.floor_gap
        self.overlay.place()
        self.notes = NotesCard(self)

        self._listen_hyprland()
        self._schedule_tick()
        GLib.timeout_add_seconds(3, self._startup_reminders)
        GLib.timeout_add_seconds(30, self._check_reminders)
        self.check_fullscreen()

    def apply_css(self):
        provider = Gtk.CssProvider()
        colors = config.theme_colors()
        accent = self.cfg["accent"]
        if accent != "theme":
            try:
                config.hex_rgb(accent)
                colors["accent"] = accent if accent.startswith("#") else "#" + accent
            except ValueError:
                pass
        provider.load_from_string(css_for(colors))
        display = Gdk.Display.get_default()
        if getattr(self, "_css", None):
            Gtk.StyleContext.remove_provider_for_display(display, self._css)
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self._css = provider

    def screen_size(self):
        return self._monitor_box[2], self._monitor_box[3]

    def apply_settings(self, new):
        """Apply changed settings live (the caller saves them)."""
        new = config.clean(new)
        old, self.cfg = self.cfg, new
        if (new["fur"], new["eyes"]) != (old["fur"], old["eyes"]):
            art.set_palette(new["fur"], new["eyes"])
            self.overlay.clear_cache()
            render_icon(icon_file())
        if new["size"] != old["size"]:
            self.overlay.apply_size()
        if new["accent"] != old["accent"]:
            self.apply_css()
        if new["quiet"] != old["quiet"]:
            self.quiet = new["quiet"]
        self.brain.speed = new["speed"]
        self.notes.update_title()
        self.overlay.place()

    # -- main loop --------------------------------------------------------
    def _schedule_tick(self):
        fast = self.brain.state in ("walk", "follow", "bounce") or self.brain.held
        GLib.timeout_add(70 if fast else 200, self._tick)

    def _tick(self):
        now = _time.monotonic()
        dt = min(0.5, now - self._last_tick)
        self._last_tick = now
        if self.overlay.get_visible():
            self._poll_cursor(now)
            W, H = self.screen_size()
            world = behavior.World(
                width=W, height=H, cursor=self._cursor_local(),
                idle=now - self._last_move, hour=datetime.now().hour,
                quiet=self.quiet,
                follow_ok=self.cfg["follow"] and self.cfg["follow_level"] > 0,
                follow_weight=behavior.follow_weight(self.cfg["follow_level"]),
                night=(self.cfg["night_start"], self.cfg["night_end"]),
                idle_sleep=self.cfg["idle_sleep_minutes"] * 60,
                chatter=self.cfg["chatter"])
            if self.notes.get_visible():
                world.cursor = None   # stay put while the card is open
                if self.brain.state in ("walk", "follow"):
                    self.brain._enter("sit", 5)
            changed = self.brain.update(dt, world)
            zzz = int(now / 1.2) if self.brain.state == "sleep" else None
            if changed or zzz != getattr(self, "_zzz", None):
                self._zzz = zzz
                self.overlay.place()
        self._schedule_tick()
        return False

    def _poll_cursor(self, now):
        interval = 0.07 if self.brain.wants_cursor_fast() else 1.5
        if now - self._last_cursor_poll < interval:
            return
        self._last_cursor_poll = now
        c = hypr.cursor()
        if c != self._last_cursor:
            self._last_move = now
            self._last_cursor = c

    def _cursor_local(self):
        if not self._last_cursor:
            return None
        mx, my, mw, mh = self._monitor_box
        x, y = self._last_cursor[0] - mx, self._last_cursor[1] - my
        if 0 <= x < mw and 0 <= y < mh:
            return (x, y)
        return None

    # -- Hyprland events: hide when something is fullscreen -----------------
    def _listen_hyprland(self):
        self._ev = hypr.event_socket()
        if self._ev:
            GLib.io_add_watch(self._ev.fileno(), GLib.PRIORITY_DEFAULT,
                              GLib.IOCondition.IN | GLib.IOCondition.HUP | GLib.IOCondition.ERR,
                              self._on_hypr_event)

    def _on_hypr_event(self, fd, cond):
        try:
            data = self._ev.recv(65536)
        except BlockingIOError:
            return True
        except OSError:
            data = b""
        if not data:
            self._ev.close()
            GLib.timeout_add_seconds(5, lambda: (self._listen_hyprland(), False)[1])
            return False
        self._ev_buf += data
        *lines, self._ev_buf = self._ev_buf.split(b"\n")
        for line in lines:
            name = line.split(b">>", 1)[0]
            if name in (b"fullscreen", b"workspace", b"workspacev2", b"focusedmon",
                        b"focusedmonv2", b"closewindow", b"movewindow", b"movewindowv2",
                        b"monitorremoved", b"monitoradded", b"configreloaded"):
                if not self._fs_check_pending:
                    self._fs_check_pending = True
                    GLib.timeout_add(120, self.check_fullscreen)
        return True

    def check_fullscreen(self):
        self._fs_check_pending = False
        if self._monitor_name:
            hm = next((m for m in hypr.monitors() if m.get("name") == self._monitor_name), None)
            if hm:
                self._monitor_box = hypr.monitor_box(hm)
            self.fs_hidden = hypr.fullscreen_on(self._monitor_name)
        self._apply_visibility()
        return False

    def _apply_visibility(self):
        visible = not (self.user_hidden or self.fs_hidden)
        if self.overlay.get_visible() != visible:
            self.overlay.set_visible(visible)
            if visible:
                self.overlay.place()
        if not visible:
            self.close_notes()

    # -- notes card ---------------------------------------------------------
    def toggle_notes(self):
        if self.notes.get_visible():
            self.close_notes()
        else:
            self.open_notes()

    def open_notes(self):
        if self.user_hidden:
            self.user_hidden = False
            self._apply_visibility()
        self.apply_css()
        self.brain.clear_bubble()
        if self.brain.state == "sleep":
            self.brain.wake()
        self.notes.show_near(self.brain, self.screen_size())
        self.overlay.catch_all_clicks(True)

    def close_notes(self):
        if self.notes and self.notes.get_visible():
            self.notes.set_visible(False)
        if self.overlay:
            self.overlay.catch_all_clicks(False)

    def notes_follow_cat(self):
        if self.notes.get_visible():
            self.notes.show_near(self.brain, self.screen_size())

    # -- quiet mode ---------------------------------------------------------
    def toggle_quiet(self):
        self.quiet = not self.quiet
        self.brain.say("shh… quiet mode" if self.quiet else "mrrp! I'm back", 2.5)
        return self.quiet

    # -- reminders ----------------------------------------------------------
    def _startup_reminders(self):
        self._fire_reminders(at_startup=True)
        return False

    def _check_reminders(self):
        self._fire_reminders(at_startup=False)
        return True

    def _fire_reminders(self, at_startup):
        morning = reminders.parse_hhmm(self.cfg["morning"])
        try:
            summary = reminders.due_summary(self.store, datetime.now(), morning, at_startup,
                                            self.cfg["name"])
        except Exception as e:  # never let a reminder bug kill the cat
            print("pawminder: reminder check failed:", e)
            return
        if summary:
            self.announce(summary)

    def announce(self, summary):
        notify(summary.title, summary.body, self.cfg["name"])
        if not self.fs_hidden and not self.user_hidden:
            lines = summary.lines[:5]
            if len(summary.lines) > 5:
                lines.append(f"…and {len(summary.lines) - 5} more. Click me!")
            self.brain.say(lines, 5.5)

    # -- control socket -----------------------------------------------------
    def _on_ctl(self, fd, cond):
        try:
            conn, _ = self.ctl.accept()
        except BlockingIOError:
            return True
        conn.settimeout(1.0)
        try:
            data = b""
            while not data.endswith(b"\n"):
                b = conn.recv(4096)
                if not b:
                    break
                data += b
            reply = self.handle(data.decode(errors="replace").strip())
            conn.sendall((reply or "ok").encode() + b"\n")
        except OSError:
            pass
        finally:
            conn.close()
        return True

    def handle(self, line):
        cmd, _, arg = line.partition(" ")
        if cmd == "ping":
            return "pong"
        if cmd == "toggle":
            self.user_hidden = not self.user_hidden
            self._apply_visibility()
            return "hidden" if self.user_hidden else "shown"
        if cmd == "show":
            self.user_hidden = False
            self._apply_visibility()
            return "shown"
        if cmd == "hide":
            self.user_hidden = True
            self._apply_visibility()
            return "hidden"
        if cmd == "notes":
            self.toggle_notes()
            return "ok"
        if cmd == "set":
            key, _, value = arg.partition(" ")
            try:
                cfg = dict(self.cfg)
                cfg[key] = config.parse_value(key, value)
            except (KeyError, ValueError) as e:
                return f"error: {e.args[0] if e.args else e}"
            if key == "quiet":
                self.quiet = cfg["quiet"]
            self.apply_settings(cfg)
            config.save(self.cfg)
            if self.notes.in_settings():
                self.notes.settings.load()
            return f"{key} = {self.cfg[key]}"
        if cmd == "settings":
            if not self.notes.get_visible():
                self.open_notes()
            if not self.notes.in_settings():
                self.notes.toggle_settings()
            return "ok"
        if cmd == "reload":
            if self.notes.get_visible():
                self.notes.refresh()
            return "ok"
        if cmd == "say":
            self.brain.say(arg or "mrrp?", 4)
            return "ok"
        if cmd == "quiet":
            return "quiet" if self.toggle_quiet() else "lively"
        if cmd == "remind":
            summary = reminders.build_summary(self.store.tasks(), datetime.now().date(),
                                              self.cfg["name"])
            if summary:
                self.announce(summary)
                return "\n".join(summary.lines)
            self.brain.say("Nothing due. Nap time?", 3)
            return "nothing due"
        if cmd == "quit":
            GLib.idle_add(self.quit)
            return "bye"
        return f"unknown command: {cmd}"

    def do_shutdown(self):
        try:
            os.unlink(ipc.socket_path())
        except OSError:
            pass
        Gtk.Application.do_shutdown(self)


def icon_file():
    return os.path.join(data_dir(), "pawminder.png")


def icon_path():
    path = icon_file()
    if not os.path.exists(path):
        render_icon(path)
    return path


def render_icon(path, px=128):
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, px, px)
    cr = cairo.Context(surf)
    s = px / art.CANVAS_W
    cr.translate(0, (px - art.CANVAS_H * s) / 2)
    cr.scale(s, s)
    art.draw_cat(cr, {"kind": "sit"})
    surf.write_to_png(path)
    return path


def notify(title, body, name="Marasi"):
    try:
        subprocess.Popen(["notify-send", "-a", name, "-i", icon_path(), title, body],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def run():
    if ipc.running():
        print("Marasi is already running. Try: pawminder toggle")
        return 0
    app = MarasiApp()
    return app.run([])


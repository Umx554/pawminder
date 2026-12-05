"""The small notes card that pops up when you click Marasi."""

from __future__ import annotations

from datetime import date

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402
from gi.repository import Gtk4LayerShell as LS  # noqa: E402

from . import dates  # noqa: E402
from .settings import SettingsPage  # noqa: E402

CARD_W = 340
CARD_H = 450


class NotesCard(Gtk.Window):
    @staticmethod
    def css(c):
        return f"""
window.pawminder-notes {{ background: transparent; }}
.pawminder-card {{
  background: {c['background']};
  color: {c['foreground']};
  border: 1px solid alpha({c['accent']}, 0.55);
  border-radius: 14px;
  padding: 12px 12px 8px 12px;
}}
.pawminder-card .title {{ color: {c['accent']}; font-weight: bold; font-size: 14px; }}
.pawminder-card .count {{ color: {c['light_foreground']}; font-size: 12px; }}
.pawminder-card entry {{
  background: {c['lighter_background']};
  color: {c['foreground']};
  border: 1px solid transparent;
  border-radius: 8px;
  box-shadow: none;
  min-height: 30px;
  padding: 0 8px;
}}
.pawminder-card entry:focus-within {{ border-color: alpha({c['accent']}, 0.7);
  outline: none; box-shadow: none; }}
.pawminder-card *:focus-visible {{ outline-color: alpha({c['accent']}, 0.7); }}
.pawminder-card entry.small {{ min-height: 26px; font-size: 12px; }}
.pawminder-card .hint {{ color: {c['light_foreground']}; font-size: 11px; }}
.pawminder-card .hint.error {{ color: {c['red']}; }}
.pawminder-card .group {{
  color: {c['dark_foreground']}; font-size: 10.5px; font-weight: bold;
  letter-spacing: 1px; margin: 8px 0 2px 2px;
}}
.pawminder-card .group.overdue {{ color: {c['red']}; }}
.pawminder-card .group.today {{ color: {c['accent']}; }}
.pawminder-card list, .pawminder-card row {{ background: transparent; }}
.pawminder-card row {{ padding: 1px 0; border-radius: 8px; }}
.pawminder-card row:hover {{ background: alpha({c['foreground']}, 0.06); }}
.pawminder-card .task {{ font-size: 13px; }}
.pawminder-card .due {{ color: {c['light_foreground']}; font-size: 11.5px; }}
.pawminder-card .due.late {{ color: {c['red']}; }}
.pawminder-card .done-task .task {{ text-decoration: line-through; opacity: 0.5; }}
.pawminder-card button.flat {{ min-height: 22px; min-width: 22px; padding: 0 4px; }}
.pawminder-card button.del {{ opacity: 0; color: {c['light_foreground']}; }}
.pawminder-card row:hover button.del {{ opacity: 0.7; }}
.pawminder-card button.del:hover {{ opacity: 1; color: {c['red']}; }}
.pawminder-card checkbutton check {{ min-width: 15px; min-height: 15px; }}
.pawminder-card checkbutton check:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
.pawminder-card .empty {{ color: {c['light_foreground']}; font-size: 12px; margin: 24px 0; }}
.pawminder-card .footer {{ color: {c['dark_foreground']}; font-size: 11px; }}
.pawminder-card .footer button {{ font-size: 11px; color: {c['light_foreground']}; }}
.pawminder-card button.gear {{ min-height: 24px; min-width: 24px; padding: 0 2px;
  color: {c['light_foreground']}; }}
.pawminder-card button.gear:hover {{ color: {c['accent']}; }}
.pawminder-card button.swatch {{ padding: 0; min-height: 0; min-width: 0; border-radius: 99px; }}
.pawminder-card flowbox, .pawminder-card flowboxchild {{ padding: 0; background: transparent; }}
.pawminder-card .settings label {{ font-size: 12.5px; }}
.pawminder-card .settings .group {{ font-size: 10.5px; margin-top: 10px; }}
.pawminder-card scale trough {{ background: {c['lighter_background']}; min-height: 4px; }}
.pawminder-card scale highlight {{ background: {c['accent']}; }}
.pawminder-card scale slider {{ background: {c['foreground']}; min-width: 16px; min-height: 16px;
  margin: -6px; border: none; box-shadow: none; }}
.pawminder-card flowbox:disabled, .pawminder-card entry:disabled {{ opacity: 0.3; }}
.pawminder-card scale marks label {{ font-size: 10px; color: {c['dark_foreground']}; }}
.pawminder-card switch {{ background: {c['lighter_background']}; }}
.pawminder-card switch:checked {{ background: {c['accent']}; }}
.pawminder-card switch slider {{ background: {c['foreground']}; }}
.pawminder-card spinbutton {{ background: {c['lighter_background']}; color: {c['foreground']};
  border: none; box-shadow: none; border-radius: 8px; }}
.pawminder-card entry.error {{ border-color: {c['red']}; }}
.pawminder-card button.reset {{ color: {c['light_foreground']}; font-size: 12px; }}
.pawminder-card button.reset:hover {{ color: {c['red']}; }}
"""

    def __init__(self, app):
        super().__init__(application=app)
        self.app = app
        self.show_done = False
        self.add_css_class("pawminder-notes")
        self.set_decorated(False)
        self.set_default_size(CARD_W, CARD_H)
        LS.init_for_window(self)
        LS.set_namespace(self, "pawminder-notes")
        LS.set_layer(self, LS.Layer.OVERLAY)
        LS.set_anchor(self, LS.Edge.BOTTOM, True)
        LS.set_anchor(self, LS.Edge.LEFT, True)
        LS.set_keyboard_mode(self, LS.KeyboardMode.EXCLUSIVE)
        LS.set_exclusive_zone(self, -1)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.add_css_class("pawminder-card")
        card.set_size_request(CARD_W, CARD_H)
        self.set_child(card)

        head = Gtk.Box(spacing=6)
        self.title = Gtk.Label(xalign=0, hexpand=True)
        self.title.set_ellipsize(Pango.EllipsizeMode.END)
        self.title.add_css_class("title")
        self.count = Gtk.Label(xalign=1)
        self.count.add_css_class("count")
        self.gear = Gtk.Button(icon_name="emblem-system-symbolic")
        self.gear.add_css_class("flat")
        self.gear.add_css_class("gear")
        self.gear.set_tooltip_text("Settings")
        self.gear.connect("clicked", lambda *_: self.toggle_settings())
        head.append(self.title)
        head.append(self.count)
        head.append(self.gear)
        card.append(head)

        # the card flips between the notes and the settings
        self.stack = Gtk.Stack(vexpand=True)
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(120)
        card.append(self.stack)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.stack.add_named(page, "notes")
        self.settings = SettingsPage(app)
        self.stack.add_named(self.settings, "settings")
        card = page   # the notes widgets below go on the notes page

        self.entry = Gtk.Entry(placeholder_text="+ What do you need to do?")
        self.entry.connect("activate", self._add)
        card.append(self.entry)

        when = Gtk.Box(spacing=6)
        self.date_entry = Gtk.Entry(placeholder_text="day (optional): fri, 12 dec…", hexpand=True)
        self.date_entry.add_css_class("small")
        self.date_entry.connect("activate", self._add)
        self.date_entry.connect("changed", self._preview)
        self.time_entry = Gtk.Entry(placeholder_text="time")
        self.time_entry.add_css_class("small")
        self.time_entry.set_width_chars(6)
        self.time_entry.set_max_width_chars(7)
        self.time_entry.connect("activate", self._add)
        self.time_entry.connect("changed", self._preview)

        cal_btn = Gtk.MenuButton(icon_name="x-office-calendar-symbolic")
        cal_btn.add_css_class("flat")
        cal_btn.set_tooltip_text("Pick a day")
        pop = Gtk.Popover()
        self.calendar = Gtk.Calendar()
        self.calendar.connect("day-selected", self._picked_day)
        pop.set_child(self.calendar)
        cal_btn.set_popover(pop)
        self._cal_pop = pop

        when.append(self.date_entry)
        when.append(self.time_entry)
        when.append(cal_btn)
        card.append(when)

        self.hint = Gtk.Label(xalign=0, label="Enter to add")
        self.hint.add_css_class("hint")
        card.append(self.hint)

        scroller = Gtk.ScrolledWindow(vexpand=True)
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        scroller.set_child(self.list_box)
        card.append(scroller)

        foot = Gtk.Box(spacing=6)
        foot.add_css_class("footer")
        self.done_btn = Gtk.Button(label="show done")
        self.done_btn.add_css_class("flat")
        self.done_btn.connect("clicked", self._toggle_done)
        foot.append(self.done_btn)
        foot.append(Gtk.Label(hexpand=True))
        foot.append(Gtk.Label(label="Esc to close"))
        card.append(foot)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.update_title()

    # -- settings -------------------------------------------------------------
    def in_settings(self):
        return self.stack.get_visible_child_name() == "settings"

    def toggle_settings(self):
        if self.in_settings():
            self.settings.flush()
            self.stack.set_visible_child_name("notes")
            self.entry.grab_focus()
        else:
            self.settings.load()
            self.stack.set_visible_child_name("settings")
            # GTK focuses (and selects) the name field on switch; undo that
            # once it has happened so a stray key can't overwrite the name
            GLib.idle_add(self._settings_focus)
        self.update_title()

    def _settings_focus(self):
        self.gear.grab_focus()
        self.settings.name_entry.select_region(0, 0)
        return False

    def update_title(self):
        name = self.app.cfg["name"]
        if self.in_settings():
            self.title.set_label(f"{name}'s settings")
            self.count.set_visible(False)
            self.gear.set_icon_name("go-previous-symbolic")
            self.gear.set_tooltip_text("Back to notes")
        else:
            self.title.set_label(f"{name}'s notes")
            self.count.set_visible(True)
            self.gear.set_icon_name("emblem-system-symbolic")
            self.gear.set_tooltip_text("Settings")

    # -- placement ----------------------------------------------------------
    def show_near(self, brain, screen):
        W, H = screen
        bx, by, bw, bh = brain.bbox()
        if brain.x > W / 2:
            left = bx - CARD_W - 8
        else:
            left = bx + bw + 8
        left = int(min(max(8, left), W - CARD_W - 8))
        bottom = int(H - (by + bh))
        bottom = int(min(max(8, bottom), H - CARD_H - 8))
        LS.set_margin(self, LS.Edge.LEFT, left)
        LS.set_margin(self, LS.Edge.BOTTOM, bottom)
        self.refresh()
        self.present()
        self.entry.grab_focus()

    # -- list ---------------------------------------------------------------
    def refresh(self):
        today = date.today()
        child = self.list_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.list_box.remove(child)
            child = nxt

        tasks = self.app.store.tasks(include_done=self.show_done)
        open_n = sum(1 for t in tasks if not t.done)
        self.count.set_label(f"{open_n} to do" if open_n else "all clear")

        groups = {}
        for t in tasks:
            g = "Done" if t.done else dates.group_of(t.due, today)
            groups.setdefault(g, []).append(t)

        if not tasks:
            empty = Gtk.Label(label=f"Nothing to do. {self.app.cfg['name']} approves. 😺")
            empty.add_css_class("empty")
            self.list_box.append(empty)

        for g in dates.GROUPS + ["Done"]:
            if g not in groups:
                continue
            lbl = Gtk.Label(label=g.upper(), xalign=0)
            lbl.add_css_class("group")
            if g in ("Overdue", "Today"):
                lbl.add_css_class(g.lower())
            self.list_box.append(lbl)
            lb = Gtk.ListBox()
            lb.set_selection_mode(Gtk.SelectionMode.NONE)
            for t in groups[g]:
                lb.append(self._row(t, today))
            self.list_box.append(lb)

    def _row(self, t, today):
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        box = Gtk.Box(spacing=6)
        box.set_margin_start(2)
        box.set_margin_end(2)
        check = Gtk.CheckButton(active=t.done)
        check.connect("toggled", self._toggled, t.id)
        text = Gtk.Label(label=t.text, xalign=0, hexpand=True)
        text.set_ellipsize(Pango.EllipsizeMode.END)
        text.set_tooltip_text(t.text)
        text.add_css_class("task")
        due_txt = dates.short_label(t.due, today)
        if t.at:
            due_txt = (due_txt + " " if due_txt else "") + dates.fmt_time(t.at)
        due = Gtk.Label(label=due_txt)
        due.add_css_class("due")
        if t.due and t.due < today and not t.done:
            due.add_css_class("late")
        delete = Gtk.Button(label="✕")
        delete.add_css_class("flat")
        delete.add_css_class("del")
        delete.set_tooltip_text("Delete")
        delete.connect("clicked", self._delete, t.id)
        box.append(check)
        box.append(text)
        box.append(due)
        box.append(delete)
        if t.done:
            row.add_css_class("done-task")
        row.set_child(box)
        return row

    # -- actions ------------------------------------------------------------
    def _parse_when(self):
        d = dates.parse_date(self.date_entry.get_text())
        t = dates.parse_time(self.time_entry.get_text())
        if t and not d:
            d = date.today()
        return d, t

    def _preview(self, *_):
        self.hint.remove_css_class("error")
        try:
            d, t = self._parse_when()
        except ValueError as e:
            self.hint.set_label(str(e))
            self.hint.add_css_class("error")
            return
        if d:
            lbl = "→ " + dates.long_label(d, date.today())
            if t:
                lbl += ", " + dates.fmt_time(t)
            self.hint.set_label(lbl)
        else:
            self.hint.set_label("Enter to add")

    def _add(self, *_):
        text = self.entry.get_text().strip()
        if not text:
            self.entry.grab_focus()
            return
        try:
            d, t = self._parse_when()
        except ValueError:
            self.date_entry.grab_focus()
            return
        self.app.store.add(text, d, t)
        self.entry.set_text("")
        self.date_entry.set_text("")
        self.time_entry.set_text("")
        self.hint.set_label("Added ✓")
        self.entry.grab_focus()
        self.refresh()

    def _picked_day(self, cal):
        dt = cal.get_date()
        d = date(dt.get_year(), dt.get_month(), dt.get_day_of_month())
        self.date_entry.set_text(d.isoformat())
        self._cal_pop.popdown()
        self.entry.grab_focus()

    def _toggled(self, check, task_id):
        self.app.store.set_done(task_id, check.get_active())
        if check.get_active():
            self.app.brain.say("Nice! ✓", 1.8)
        GLib.timeout_add(350, lambda: (self.refresh(), False)[1])

    def _delete(self, button, task_id):
        self.app.store.delete(task_id)
        self.refresh()

    def _toggle_done(self, *_):
        self.show_done = not self.show_done
        self.done_btn.set_label("hide done" if self.show_done else "show done")
        self.refresh()

    def _key(self, ctl, keyval, keycode, state):
        if keyval == Gdk.KEY_Escape:
            if self.in_settings():
                self.toggle_settings()
            else:
                self.app.close_notes()
            return True
        return False

    def do_hide(self):
        self.settings.flush()
        if self.in_settings():
            self.stack.set_visible_child_name("notes")
            self.update_title()
        Gtk.Window.do_hide(self)

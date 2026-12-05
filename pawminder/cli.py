"""pawminder: command line for the desktop cat and its to-do list."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime

from . import __version__, dates, ipc, reminders
from .store import Store

LAYER_SHELL_LIBS = ("/usr/lib/libgtk4-layer-shell.so", "/usr/lib64/libgtk4-layer-shell.so",
                    "/usr/local/lib/libgtk4-layer-shell.so")


def _preload_layer_shell():
    """gtk4-layer-shell must load before libwayland: re-exec with LD_PRELOAD."""
    if "libgtk4-layer-shell" in os.environ.get("LD_PRELOAD", ""):
        return
    lib = next((p for p in LAYER_SHELL_LIBS if os.path.exists(p)), None)
    if not lib:
        sys.exit("pawminder: gtk4-layer-shell is missing. Install it: sudo pacman -S gtk4-layer-shell")
    env = dict(os.environ)
    env["LD_PRELOAD"] = (lib + " " + env.get("LD_PRELOAD", "")).strip()
    os.execvpe(sys.executable, [sys.executable, "-m", "pawminder", "run"], env)


def _ping_reload():
    ipc.send("reload", timeout=0.5)


def _fmt_task(t, today):
    when = dates.short_label(t.due, today)
    if t.at:
        when = (when + " " if when else "") + dates.fmt_time(t.at)
    mark = "✓" if t.done else " "
    return f"{t.id:>4}  [{mark}] {t.text}" + (f"  ({when})" if when else "")


def cmd_list(args, store):
    today = date.today()
    tasks = store.tasks(include_done=args.all)
    if not tasks:
        print("Nothing to do. Marasi approves.")
        return 0
    current = None
    for t in tasks:
        g = "Done" if t.done else dates.group_of(t.due, today)
        if g != current:
            if current is not None:
                print()
            print(g.upper())
            current = g
        print(_fmt_task(t, today))
    return 0


def cmd_add(args, store):
    text = " ".join(args.text)
    try:
        d = dates.parse_date(args.due or "")
        t = dates.parse_time(args.at or "")
    except ValueError as e:
        print(f"pawminder: {e}", file=sys.stderr)
        return 2
    if t and not d:
        d = date.today()
    tid = store.add(text, d, t)
    when = dates.long_label(d, date.today()) if d else "no day"
    print(f"Added #{tid}: {text} ({when})")
    _ping_reload()
    return 0


def cmd_done(args, store, done=True):
    ok = True
    for tid in args.ids:
        if not store.set_done(tid, done):
            print(f"pawminder: no task #{tid}", file=sys.stderr)
            ok = False
        else:
            print(("Done" if done else "Reopened") + f" #{tid}")
    _ping_reload()
    return 0 if ok else 1


def cmd_rm(args, store):
    ok = True
    for tid in args.ids:
        if not store.delete(tid):
            print(f"pawminder: no task #{tid}", file=sys.stderr)
            ok = False
        else:
            print(f"Deleted #{tid}")
    _ping_reload()
    return 0 if ok else 1


def cmd_remind(args, store):
    """Daily summary from outside the cat (systemd timer / manual)."""
    from . import config
    cfg = config.load()
    if args.dry_run:
        s = reminders.build_summary(store.tasks(), date.today(), cfg["name"])
        print(s.body or "Nothing due.")
        return 0
    if args.if_not_running and ipc.running():
        return 0   # the cat handles it herself, with a speech bubble
    morning = reminders.parse_hhmm(cfg["morning"])
    s = reminders.due_summary(store, datetime.now(), morning, at_startup=False,
                              name=cfg["name"])
    if s:
        from .app import notify  # imports GTK only when actually needed
        notify(s.title, s.body, cfg["name"])
        print(s.body)
    return 0


def _control(command):
    reply = ipc.send(command)
    if reply is None:
        print("Marasi isn't running. Start her with: pawminder run", file=sys.stderr)
        return 1
    print(reply)
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="pawminder",
        description="Marasi, a white Persian desktop cat who keeps your to-do list.")
    p.add_argument("--version", action="version", version=f"pawminder {__version__}")
    sub = p.add_subparsers(dest="cmd")

    sub.add_parser("run", help="start the desktop cat")

    a = sub.add_parser("add", help="add a task")
    a.add_argument("text", nargs="+")
    a.add_argument("--due", "-d", help="day: today, tomorrow, fri, next week, 12 dec, 2027-01-05")
    a.add_argument("--at", "-t", help="optional time: 9am, 14:30")

    ls = sub.add_parser("list", aliases=["ls"], help="show tasks")
    ls.add_argument("--all", "-a", action="store_true", help="include done tasks")

    d = sub.add_parser("done", help="mark tasks done")
    d.add_argument("ids", nargs="+", type=int)
    u = sub.add_parser("undo", help="reopen done tasks")
    u.add_argument("ids", nargs="+", type=int)
    r = sub.add_parser("rm", help="delete tasks")
    r.add_argument("ids", nargs="+", type=int)
    sub.add_parser("clear-done", help="delete all done tasks")

    for name, help_ in (("toggle", "show or hide the cat"), ("show", "show the cat"),
                        ("hide", "hide the cat"), ("notes", "open or close the notes card"),
                        ("settings", "open the settings (name, colours, size...)"),
                        ("quiet", "toggle quiet mode"), ("quit", "stop the cat")):
        sub.add_parser(name, help=help_)
    st = sub.add_parser("set", help="change a setting, e.g. set fur ginger / set name Mimi")
    st.add_argument("key")
    st.add_argument("value", nargs="+")
    s = sub.add_parser("say", help="make Marasi say something")
    s.add_argument("text", nargs="+")

    rem = sub.add_parser("remind", help="show today's summary")
    rem.add_argument("--dry-run", action="store_true", help="just print it")
    rem.add_argument("--if-not-running", action="store_true",
                     help="(for the systemd timer) only notify when the cat isn't running")
    sub.add_parser("config", help="create the config file and print its path")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    cmd = args.cmd or "run"

    if cmd == "run":
        _preload_layer_shell()
        from .app import run
        return run()
    if cmd in ("toggle", "show", "hide", "notes", "settings", "quiet", "quit"):
        return _control(cmd)
    if cmd == "say":
        return _control("say " + " ".join(args.text))
    if cmd == "set":
        from . import config
        value = " ".join(args.value)
        if ipc.running():
            reply = ipc.send(f"set {args.key} {value}")
            print(reply)
            return 1 if reply.startswith("error") else 0
        try:
            cfg = config.load()
            cfg[args.key] = config.parse_value(args.key, value)
        except (KeyError, ValueError) as e:
            print(f"pawminder: {e.args[0] if e.args else e}", file=sys.stderr)
            return 2
        config.save(cfg)
        print(f"{args.key} = {config.load()[args.key]}")
        return 0
    if cmd == "config":
        from . import config
        print(config.write_template())
        return 0
    if cmd == "remind" and not args.dry_run and not args.if_not_running and ipc.running():
        return _control("remind")

    store = Store()
    try:
        if cmd == "add":
            return cmd_add(args, store)
        if cmd in ("list", "ls"):
            return cmd_list(args, store)
        if cmd == "done":
            return cmd_done(args, store, True)
        if cmd == "undo":
            return cmd_done(args, store, False)
        if cmd == "rm":
            return cmd_rm(args, store)
        if cmd == "clear-done":
            print(f"Deleted {store.clear_done()} done task(s)")
            _ping_reload()
            return 0
        if cmd == "remind":
            return cmd_remind(args, store)
    finally:
        store.close()
    return 0

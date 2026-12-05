# Pawminder 🐾

A desktop cat who remembers things for you. Meet **Marasi**, a small white Persian who lives on your Hyprland desktop and keeps your to-do list.

She sleeps, wanders along the bottom of the screen, grooms, hops, often trots after your cursor, and tells you what's due, **in days, never hours**: *"Today: submit abstract"*, *"Tomorrow: call the bank"*, *"Next week: 2 tasks"*. Click her for a small notes card.

![Marasi's poses](docs/poses.png)

<img src="docs/notes-card.png" width="340" alt="The notes card">

Made for [Omarchy](https://omarchy.org) (Arch + Hyprland), and should work on any wlroots/Hyprland setup with layer-shell.

## Install

```sh
git clone https://github.com/Umx554/pawminder.git
cd pawminder
./install.sh
```

The installer:

- installs `gtk4`, `gtk4-layer-shell`, `python-gobject`, `python-cairo` and `libnotify` with pacman if they're missing
- copies Marasi to `~/.local/share/pawminder/app` and puts a `pawminder` command in `~/.local/bin`
- adds an app-launcher entry
- adds autostart and two keybindings to your Hyprland config, between `pawminder:begin`/`pawminder:end` markers. It backs up the file first, and works with both Lua and `.conf` configs. Pass `--no-hypr` to skip this.
- enables an hourly systemd user timer that sends the daily summary as a notification if the cat isn't running
- starts Marasi

`./uninstall.sh` removes everything except your tasks. `./uninstall.sh --purge` removes those too.

## Using Marasi

| Do this | What happens |
|---|---|
| Click Marasi | Opens the notes card (click again, press Esc, or click elsewhere to close) |
| Drag Marasi | Moves her |
| Right-click Marasi | Quiet mode on or off (no wandering, no chatter) |
| Click a speech bubble | Opens the notes card |
| ⚙ in the notes card | Settings: name, fur and eye colour, accent colour, size, how often she follows you, speed, and more |
| `SUPER + CTRL + M` | Show or hide her |
| `SUPER + ALT + M` | Open the notes card |

In the card, type a task and press **Enter**. The day and time are optional. Days can be written in plain language:

`today` · `tomorrow` · `fri` · `next fri` · `next week` · `in 3 days` · `2w` · `12 dec` · `dec 12` · `25/12` (day/month) · `15th` · `2027-01-05`

Times look like `9am`, `14:30` or `9.30pm`. A time is shown next to the task, but reminders still speak in days.

Tasks are grouped as **Overdue / Today / Tomorrow / This week / Next week / Later / No date**. Tick a task to complete it, and use ✕ to delete it (hover to see it).

## Reminders

Once a day Marasi wakes up, shows a few speech bubbles and sends one quiet notification. This happens at whichever comes first: when she starts (at login), or the `morning` time (09:00 by default). Overdue tasks get one gentle line, never repeated nagging. She hides whenever a window is fullscreen, so she never interrupts videos or presentations.

## Command line

```sh
pawminder add "Submit abstract" --due fri --at 4pm
pawminder list            # --all includes done tasks
pawminder done 3          # undo 3 / rm 3 / clear-done
pawminder toggle          # show / hide / notes / quiet / quit
pawminder settings     # open the settings card
pawminder set fur ginger
pawminder say "hello"
pawminder remind          # show today's summary now (--dry-run to just print it)
pawminder config          # create ~/.config/pawminder/config.toml and print its path
```

## Settings

Click the gear (⚙) at the top of the notes card. You can change her **name**, **fur colour** (seven presets or any `#rrggbb`), **eyes** (odd, blue, copper, green, gold), the **accent colour** of the card and bubbles (follow your Omarchy theme or pick one), **size**, **how often she follows your cursor**, **walking speed**, meows, quiet mode, how soon she naps when you're away, and the **daily summary time**. Changes apply instantly and are saved to the config file. Esc goes back to your notes.

From a terminal: `pawminder settings` opens that page, and `pawminder set fur ginger` or `pawminder set name Mimi` changes one setting directly.

## Config

Everything in the settings card lives in `~/.config/pawminder/config.toml`:

```toml
name = "Marasi"
fur = "white"         # white, cream, silver, blue, ginger, chocolate, black, or "#rrggbb"
eyes = "odd"          # odd, blue, copper, green, gold
accent = "theme"      # "theme" or "#rrggbb"
size = 1.5            # 1.0 small, 1.5 normal, 2.0 big
speed = 1.0
morning = "09:00"     # daily summary time
quiet = false
chatter = true        # a rare "mrrp" when there's nothing to remind you of
follow = true         # follow the cursor at all
follow_level = 3      # how often: 0 never, 1 rarely, 3 often, 5 a lot
night_start = 23      # sleepier between these hours
night_end = 7
idle_sleep_minutes = 5
```

Colours come from your current Omarchy theme (`~/.local/state/omarchy/current/theme/colors.toml`) and are reloaded each time the card opens.

## How it works

- **Overlay:** one transparent, full-screen [layer-shell](https://github.com/wmww/gtk4-layer-shell) surface. Its input region is just the cat's box, so clicks everywhere else pass through to your windows.
- **Cursor and fullscreen:** read from Hyprland's IPC sockets. The cursor is polled only while she's following it, and fullscreen is detected from Hyprland's event stream rather than by polling.
- **Art:** drawn in code with cairo (no sprite files). Each frame is rendered once at your screen's pixel density and cached, so she uses well under 1% CPU.
- **Tasks:** stored in SQLite at `~/.local/share/pawminder/tasks.db`.

```
pawminder/
  art.py        the cat: shapes, poses, animation frames
  behavior.py   the brain: a weighted random state machine (pure, testable)
  dates.py      plain-language dates and day-based wording
  reminders.py  the daily summary
  store.py      SQLite task store
  hypr.py       Hyprland IPC
  ipc.py        control socket for the CLI and keybinds
  app.py        GTK overlay, bubble, main loop
  notes.py      the notes card
  cli.py        the pawminder command
```

Run the tests with `python3 -m unittest discover -s tests`. Render the pose sheet with `python3 tools/preview.py docs/poses.png 3`.

## License

MIT © Umer Nazir

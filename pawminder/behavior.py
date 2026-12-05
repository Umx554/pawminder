"""Marasi's brain: a calm, weighted random state machine.

Pure logic with no GTK, so it can be tested with a fake clock. Positions are
in screen pixels; (x, y) is the point between Marasi's feet.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Optional

# animation speed (frames per second) for each state
FPS = {"sit": 2.5, "look": 1.0, "walk": 9.0, "follow": 13.0, "sleep": 1.6,
       "groom": 5.0, "bounce": 13.0, "talk": 4.0, "stretch": 2.5}

# which art loop each state draws
ART = {"sit": "sit", "look": "look", "walk": "walk", "follow": "walk",
       "sleep": "sleep", "groom": "groom", "bounce": "bounce", "talk": "talk",
       "stretch": "stretch"}

# config follow_level 0..5 -> weight against the other moods (which sum to
# about 14.5): 3 means roughly one mood change in four is "follow".
FOLLOW_LEVELS = [0.0, 1.0, 2.5, 4.5, 7.0, 11.0]


def follow_weight(level):
    return FOLLOW_LEVELS[max(0, min(5, int(level)))]


MEOWS = ["mrrp?", "mew", "…purr…", "mrrrow", "*yawn*", "prrt!"]


@dataclass
class World:
    """What Marasi can sense on each tick."""
    width: int
    height: int
    cursor: Optional[tuple] = None   # screen-local, or None if unknown/away
    idle: float = 0.0                # seconds since the cursor last moved
    hour: int = 12
    quiet: bool = False
    follow_ok: bool = True
    follow_weight: float = 4.5       # how often she picks "follow" (see FOLLOW_LEVELS)
    night: tuple = (23, 7)
    idle_sleep: float = 300.0
    chatter: bool = True


class Brain:
    def __init__(self, width, height, size=1.5, speed=1.0, rng=None):
        self.rng = rng or random.Random()
        self.size = size
        self.speed = speed
        self.x = width * 0.8
        self.floor_gap = 6 * size + 4   # paws, outline and shadow below the feet
        self.y = height - self.floor_gap
        self.facing = 1            # 1 = right, -1 = left
        self.state = "sit"
        self.t = 0.0               # time in current state
        self.duration = 6.0
        self.anim = 0.0            # animation clock
        self.target = None
        self.bubble = None         # text shown in a speech bubble
        self.bubble_queue = []
        self.bubble_t = 0.0
        self.bubble_dur = 0.0
        self.idle_slept = False    # asleep because the user went away
        self.held = False          # being dragged
        self.next_state = None

    # -- geometry ---------------------------------------------------------
    @property
    def w(self):
        return 64 * self.size

    @property
    def h(self):
        return 56 * self.size

    def bbox(self):
        """Clickable box (x, y, w, h) in screen px, tight around the cat."""
        w, h = self.w, self.h
        return (int(self.x - w * 0.36), int(self.y - h * 0.93),
                int(w * 0.72), int(h * 0.93))

    def clamp(self, width, height):
        w = self.w
        self.x = min(max(self.x, w * 0.4), width - w * 0.4)
        self.y = min(max(self.y, self.h + 4), height - self.floor_gap)

    # -- actions from outside ---------------------------------------------
    def say(self, lines, seconds=5.0):
        """Queue speech-bubble lines; Marasi wakes and talks."""
        if isinstance(lines, str):
            lines = [lines]
        self.bubble_queue.extend(lines)
        if self.bubble is None:
            self._next_bubble(seconds)
        if self.state in ("sleep", "walk", "follow", "sit", "look", "groom"):
            self._enter("stretch" if self.state == "sleep" else "talk",
                        3.0 if self.state == "sleep" else seconds * len(self.bubble_queue) + seconds)

    def _next_bubble(self, seconds=5.0):
        self.bubble = self.bubble_queue.pop(0)
        self.bubble_t = 0.0
        self.bubble_dur = max(seconds, min(9.0, 2.0 + len(self.bubble) * 0.09))

    def clear_bubble(self):
        self.bubble = None
        self.bubble_queue.clear()
        if self.state == "talk":
            self._enter("sit", 3.0)

    def poke(self):
        """Clicked: a happy little hop."""
        self.idle_slept = False
        self._enter("bounce", 8 / FPS["bounce"])

    def grab(self):
        self.held = True
        self.idle_slept = False
        self._enter("sit", 9999)

    def drop(self):
        self.held = False
        self._enter("bounce", 8 / FPS["bounce"])

    def wake(self):
        if self.state == "sleep":
            self._enter("stretch", 4 / FPS["stretch"])
        self.idle_slept = False

    # -- state machine ----------------------------------------------------
    def _enter(self, state, duration):
        if state != self.state:
            self.anim = 0.0
        self.state = state
        self.t = 0.0
        self.duration = duration

    def _choose(self, world):
        r = self.rng
        night = _is_night(world.hour, *world.night)
        if world.quiet:
            weights = {"sit": 3, "sleep": 4, "groom": 1}
        else:
            weights = {"sit": 5, "look": 2, "walk": 3, "sleep": 2, "groom": 2,
                       "bounce": 0.5}
            if world.follow_ok and world.cursor is not None:
                weights["follow"] = world.follow_weight
            if night:
                weights["sleep"] = 10
                weights["walk"] = 1
                weights.pop("bounce", None)
                weights.pop("follow", None)
        if self.state == "sleep":     # don't go straight back to sleep
            weights.pop("sleep", None)
            weights = {"stretch": 3, **weights}
        names = list(weights)
        state = r.choices(names, [weights[n] for n in names])[0]
        dur = {"sit": r.uniform(6, 16), "look": r.uniform(3, 6),
               "walk": 30, "sleep": r.uniform(40, 120), "groom": r.uniform(4, 8),
               "bounce": 8 / FPS["bounce"], "follow": r.uniform(15, 35),
               "stretch": 4 / FPS["stretch"]}[state]
        if state == "walk":
            self.target = (r.uniform(self.w * 0.6, world.width - self.w * 0.6),
                           r.uniform(world.height * 0.78, world.height - self.floor_gap))
            if abs(self.target[0] - self.x) < 40:
                state, dur = "sit", r.uniform(4, 10)
        self._enter(state, dur)

    def update(self, dt, world):
        """Advance by dt seconds. Returns True if anything visible changed."""
        before = self.snapshot()
        self.t += dt
        self.anim += dt

        # speech bubbles roll on independently of the body
        if self.bubble is not None:
            self.bubble_t += dt
            if self.bubble_t >= self.bubble_dur:
                if self.bubble_queue:
                    self._next_bubble()
                else:
                    self.bubble = None
                    if self.state == "talk":
                        self._enter("sit", self.rng.uniform(4, 8))

        if self.held:
            return self.snapshot() != before

        # the user went away: curl up; they came back: wake up
        if world.idle >= world.idle_sleep and self.state not in ("sleep", "talk") and self.bubble is None:
            self.idle_slept = True
            self._enter("sleep", 1e9)
        elif self.idle_slept and world.idle < 2 and self.state == "sleep":
            self.idle_slept = False
            self._enter("stretch", 4 / FPS["stretch"])

        if self.state in ("walk", "follow"):
            self._move(dt, world)

        if self.state == "talk" and self.bubble is None and self.t > 1.5:
            self._enter("sit", 4.0)

        if self.t >= self.duration:
            if self.state == "stretch":
                self._enter("sit", self.rng.uniform(4, 10))
            else:
                self._choose(world)
                if (self.state == "sit" and not world.quiet and self.rng.random() < 0.04
                        and world.chatter and self.bubble is None):
                    self.say(self.rng.choice(MEOWS), 2.5)

        self.clamp(world.width, world.height)
        return self.snapshot() != before

    def _move(self, dt, world):
        if self.state == "follow":
            if world.cursor is None:
                self._enter("sit", 4.0)
                return
            cx, cy = world.cursor
            # stop beside the cursor, standing on it from below
            side = -1 if cx < self.x else 1
            tx = cx - side * 55
            ty = min(world.height - self.floor_gap, cy + self.h * 0.55)
            speed = 125 * self.speed
        else:
            if self.target is None:
                self._enter("sit", 5.0)
                return
            tx, ty = self.target
            speed = 48 * self.speed
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        if dist < 3:
            if self.state == "walk":
                self.target = None
                self._enter(self.rng.choice(["sit", "sit", "look", "groom"]),
                            self.rng.uniform(4, 10))
            else:
                self.anim = 0.0     # waiting next to the cursor: stand still
                self.facing = 1 if world.cursor[0] >= self.x else -1
            return
        step = min(dist, speed * dt)
        self.x += dx / dist * step
        self.y += dy / dist * step
        if abs(dx) > 1:
            self.facing = 1 if dx > 0 else -1

    # -- drawing hints ----------------------------------------------------
    def art_state(self):
        if self.state == "follow" and self.anim == 0.0:
            return "look"
        return ART[self.state]

    def frame_index(self, n_frames):
        fps = FPS.get(self.state, 3)
        i = int(self.anim * fps)
        if self.state in ("bounce", "stretch"):
            return min(i, n_frames - 1)
        return i % n_frames

    def wants_cursor_fast(self):
        """Poll the cursor quickly only while following it."""
        return self.state == "follow"

    def snapshot(self):
        return (self.state, int(self.x), int(self.y), self.facing,
                int(self.anim * FPS.get(self.state, 3)), self.bubble)


def _is_night(hour, start, end):
    if start <= end:
        return start <= hour < end
    return hour >= start or hour < end

"""Modular state machine and falling-letter physics for the Interactive Typing Cat."""

from __future__ import annotations

from datetime import datetime
import math
import random
from dataclasses import dataclass

ANIM_STATES = (
    "idle",
    "walk",
    "run",
    "jump",
    "sleep",
    "typing",
    "paw",
    "vibe",
    "coffee",
    "scarf",
    "yawn",
    "water",
    "stash",
    "toss",
    "yarn",
    "hello",
    "startled",
    "pounce",
    "dizzy",
    "eyecare",
    "stretch",
)

FRAME_INTERVAL_SEC = {
    "idle": 0.45,
    "walk": 0.12,
    "run": 0.08,
    "jump": 0.14,
    "sleep": 0.50,
    "typing": 0.10,
    "paw": 0.14,
    "vibe": 0.22,
    "coffee": 0.22,
    "scarf": 0.45,
    "yawn": 0.35,
    "water": 0.40,
    "stash": 0.22,
    "toss": 0.20,
    "yarn": 0.16,
    "hello": 0.42,
    "startled": 0.14,
    "pounce": 0.12,
    "dizzy": 0.14,
    "eyecare": 0.45,
    "stretch": 0.35,
}

STOP_DISTANCE = 45.0
RUN_DISTANCE = 180.0
CHASE_TRIGGER_DIST = 50.0
KNOCK_AFTER_SEC = 5.0
SLEEP_AFTER_IDLE_SEC = 6.0
NIGHT_SLEEP_AFTER_IDLE_SEC = 2.5


@dataclass
class KnockEvent:
    """Emitted when the cat slaps a letter off the screen."""

    x: float
    y: float
    char: str


@dataclass
class CursorNudgeEvent:
    """Emitted when the cat nudges the mouse cursor with its paw."""

    dx: float
    dy: float


@dataclass
class PropSpawnEvent:
    """Emitted when a small object (cup/ball/plant) appears next to the cat."""

    x: float
    y: float
    kind: str  # "cup" | "ball" | "plant"


class FallingProp:
    """Physics for a small object pushed off a window edge by the cat."""

    def __init__(self, x: float, y: float, kind: str) -> None:
        self.x = x
        self.y = y
        self.kind = kind
        self.vx = 0.0
        self.vy = 0.0
        self.angle = 0.0
        self.angular_vel = 0.0
        self.falling = False
        self.alive = True

    def nudge(self, dx: float) -> None:
        self.x += dx

    def start_fall(self, push_right: bool = True) -> None:
        direction = 1.0 if push_right else -1.0
        self.vx = direction * 85.0
        self.vy = -40.0
        self.angular_vel = direction * 180.0
        self.falling = True

    def step(self, dt: float, bottom_y: float) -> None:
        if not self.alive or not self.falling:
            return
        self.vy += 980.0 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.angular_vel * dt
        if self.y > bottom_y + 40.0:
            self.alive = False


@dataclass
class SpeechEvent:
    """Emitted when the cat wants to show a pixel speech bubble."""

    text: str
    duration: float = 4.0


class DigitalBug:
    """Buzzing mosquito/bug that flies gently across the screen for the cat to catch."""

    def __init__(self, start_x: float, start_y: float, moving_right: bool = True) -> None:
        self.x = start_x
        self.y = start_y
        self.vx = 55.0 if moving_right else -55.0
        self.phase = 0.0
        self.alive = True

    def step(self, dt: float, screen_w: float, screen_h: float) -> None:
        if not self.alive:
            return
        self.phase += dt * 5.0
        self.x += self.vx * dt
        self.y += math.sin(self.phase) * 38.0 * dt
        self.y = max(60.0, min(screen_h - 80.0, self.y))
        if self.x < -40.0 or self.x > screen_w + 40.0:
            self.alive = False


class ToyMouse:
    """Scurrying little mouse that runs across the bottom of the screen."""

    def __init__(self, start_x: float, start_y: float, moving_right: bool = True) -> None:
        self.x = start_x
        self.y = start_y
        self.vx = 260.0 if moving_right else -260.0
        self.moving_right = moving_right
        self.phase = 0.0
        self.alive = True

    def step(self, dt: float, screen_w: float) -> None:
        if not self.alive:
            return
        self.phase += dt * 12.0
        self.x += self.vx * dt
        if self.x < 40.0:
            self.x = 40.0
            self.vx = abs(self.vx)
            self.moving_right = True
        elif self.x > screen_w - 40.0:
            self.x = screen_w - 40.0
            self.vx = -abs(self.vx)
            self.moving_right = False


class FallingLetter:
    """Simple gravity + rotation physics for a knocked-off letter."""

    def __init__(self, x: float, y: float, char: str, push_right: bool = True) -> None:
        self.x = x
        self.y = y
        self.char = char
        direction = 1.0 if push_right else -1.0
        self.vx = direction * random.uniform(70.0, 150.0)
        self.vy = -random.uniform(140.0, 220.0)
        self.angle = 0.0
        self.angular_vel = direction * random.uniform(140.0, 280.0)
        self.alive = True

    def step(self, dt: float, bottom_y: float) -> None:
        if not self.alive:
            return
        self.vy += 980.0 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.angular_vel * dt
        if self.y > bottom_y + 40.0:
            self.alive = False


class PetStateMachine:
    """Pure state & movement logic for the desktop pet."""

    def __init__(
        self,
        start_x: float = 400.0,
        start_y: float = 400.0,
        corner_x: float = 1200.0,
        corner_y: float = 700.0,
        play_hello_on_start: bool = False,
    ) -> None:
        self.pos_x = start_x
        self.pos_y = start_y
        self.corner_x = corner_x
        self.corner_y = corner_y

        self.mode = "HELLO" if play_hello_on_start else "IDLE"
        self.state = "hello" if play_hello_on_start else "idle"
        self.facing_left = False

        self.idle_elapsed = 0.0
        self.anim_elapsed = 0.0
        self.frame_index = 0
        self.jump_timer = 0.0
        self.jump_cooldown = 0.0
        self._hello_timer = 1.7 if play_hello_on_start else 0.0
        self._startled_timer = 0.0
        self._startled_cooldown = 0.0
        self._dizzy_timer = 0.0
        self._orbit_angle = 0.0
        self._last_orbit_theta: float | None = None

        self.paused = False
        self.force_sleep = False
        self.vibe_enabled = True
        self.laser_active = False
        self.perch_enabled = True
        self.auto_mood_enabled = True
        self.reminders_enabled = True
        self.bug_hunter_enabled = True
        self.yarn_on_scroll_enabled = True
        self.mouse_prey_enabled = True
        self.chaos_mischief_enabled = True
        self.typing_chat_enabled = True
        self.eyecare_enabled = True
        self.stretch_enabled = True
        self.is_dog = False

        self._vibe_grace_timer = 0.0
        self._zoomies_offset_x = 0.0
        self._zoomies_timer = 0.0
        self._yawn_timer = 0.0
        self._action_timer = 0.0
        self._yarn_timer = 0.0
        self._water_timer = 0.0
        self._water_elapsed = 0.0
        self._eyecare_elapsed = 0.0
        self._eyecare_timer = 0.0
        self._stretch_elapsed = 0.0
        self._stretch_timer = 0.0
        self._reminder_cooldown = 0.0
        self._meow_elapsed = 0.0
        self._chaos_elapsed = 0.0
        self._chaos_cycle = 0
        self._nudge_phase = "sneak"
        self._nudge_timer = 0.0
        self._push_phase = "stare"
        self._push_timer = 0.0
        self._curled_cursor: tuple[float, float] | None = None
        self._bug_phase = "spot"  # spot -> stalk -> pounce
        self._bug_phase_timer = 0.0
        self._mouse_phase = "spot"  # spot -> stalk -> chase
        self._mouse_phase_timer = 0.0
        self._mouse_chase_timer = 0.0
        self._shown_lunch = False
        self._shown_evening = False
        self._speech_event: SpeechEvent | None = (
            SpeechEvent("Halo! Siap nemenin~", 2.5) if play_hello_on_start else None
        )
        self._cursor_nudge_event: CursorNudgeEvent | None = None
        self._prop_spawn_event: PropSpawnEvent | None = None
        self._prop_push_dx: float = 0.0
        self._prop_drop: bool = False
        self._bug_caught = False
        self._mouse_caught = False
        self.has_stashed_item = False

        self.pomodoro_phase: str | None = None  # None | "focus" | "break"
        self.pomodoro_remaining = 0.0
        self.pomodoro_break_duration = 300.0
        self._pomodoro_event: str | None = None

        self.knocked_this_idle = False
        self._knock_phase = "approach"
        self._swipe_elapsed = 0.0
        self._slap_emitted = False
        self._typing_active_timer = 0.0
        self._typed_buffer = ""
        self._typed_bubble_timer = 0.0

        self._last_cursor: tuple[float, float] | None = None
        self._rest_cursor: tuple[float, float] | None = None
        self.last_typed_char = "A"

    def set_anim_state(self, new_state: str) -> None:
        if new_state != self.state:
            self.state = new_state
            self.frame_index = 0
            self.anim_elapsed = 0.0

    def set_state(self, new_state: str) -> None:
        self.set_anim_state(new_state)

    def start_pomodoro(self, focus_sec: float, break_sec: float) -> None:
        self.pomodoro_phase = "focus"
        self.pomodoro_remaining = focus_sec
        self.pomodoro_break_duration = break_sec
        self._pomodoro_event = None
        self.force_sleep = False
        self.laser_active = False
        self.mode = "TYPING"
        self.idle_elapsed = 0.0

    def stop_pomodoro(self) -> None:
        self.pomodoro_phase = None
        self.pomodoro_remaining = 0.0
        self._pomodoro_event = None
        if self.mode == "BREAK":
            self.mode = "IDLE"
            self.set_anim_state("idle")

    def pop_pomodoro_event(self) -> str | None:
        ev = self._pomodoro_event
        self._pomodoro_event = None
        return ev

    def pop_speech_event(self) -> SpeechEvent | None:
        ev = self._speech_event
        self._speech_event = None
        return ev

    def pop_bug_caught(self) -> bool:
        caught = self._bug_caught
        self._bug_caught = False
        return caught

    def pop_mouse_caught(self) -> bool:
        caught = self._mouse_caught
        self._mouse_caught = False
        return caught

    def pop_cursor_nudge(self) -> CursorNudgeEvent | None:
        ev = self._cursor_nudge_event
        self._cursor_nudge_event = None
        return ev

    def pop_prop_spawn(self) -> PropSpawnEvent | None:
        ev = self._prop_spawn_event
        self._prop_spawn_event = None
        return ev

    def pop_prop_action(self) -> tuple[float, bool]:
        dx, drop = self._prop_push_dx, self._prop_drop
        self._prop_push_dx = 0.0
        self._prop_drop = False
        return dx, drop

    def start_nudge_cursor(self) -> None:
        self.mode = "NUDGE_CURSOR"
        self._nudge_phase = "sneak"
        self._nudge_timer = 0.0
        self.force_sleep = False

    def start_push_object(self, kind: str | None = None) -> None:
        self.mode = "PUSH_OBJECT"
        self._push_phase = "stare"
        self._push_timer = 0.75
        self.facing_left = False
        chosen = kind if kind else random.choice(("cup", "ball", "plant"))
        self._prop_spawn_event = PropSpawnEvent(x=self.pos_x + 30.0, y=self.pos_y + 14.0, kind=chosen)
        self.force_sleep = False

    def start_sit_on_cursor(self, cursor_x: float, cursor_y: float) -> None:
        self.mode = "CURLED_ON_CURSOR"
        self._curled_cursor = (cursor_x, cursor_y)
        self.force_sleep = False

    def trigger_time_reminder(self, hour: int | None = None) -> None:
        h = datetime.now().hour if hour is None else hour
        if 12 <= h < 14:
            self._speech_event = SpeechEvent("Waktunya makan siang!", 4.5)
        elif 17 <= h < 19:
            self._speech_event = SpeechEvent("Sudah sore, istirahat dulu!", 4.5)
        else:
            self._speech_event = SpeechEvent("Jangan lupa minum air!", 4.5)
            if self.mode in ("IDLE", "TYPING", "VIBE"):
                self.mode = "WATER_REMINDER"
                self._water_timer = 4.0
                self.set_anim_state("water")

    def trigger_eye_care(self) -> None:
        self._speech_event = SpeechEvent("Lihat objek jauh 20 detik ya!", 4.5)
        self._reminder_cooldown = 180.0
        if self.mode not in ("BREAK", "LASER_ZOOMIES", "CATCH_BUG", "CHASE_MOUSE"):
            self.mode = "EYE_CARE"
            self._eyecare_timer = 4.5
            self.force_sleep = False
            self.set_anim_state("eyecare")

    def trigger_stretch(self) -> None:
        self._speech_event = SpeechEvent("Yuk peregangan dulu~", 4.5)
        self._reminder_cooldown = 180.0
        if self.mode not in ("BREAK", "LASER_ZOOMIES", "CATCH_BUG", "CHASE_MOUSE"):
            self.mode = "STRETCH"
            self._stretch_timer = 4.5
            self.force_sleep = False
            self.set_anim_state("stretch")

    def _idle_anim_for_hour(self, hour: int) -> str:
        if self.auto_mood_enabled and 5 <= hour < 11:
            return "scarf"
        return "idle"

    @staticmethod
    def _is_night(hour: int) -> bool:
        return hour >= 21 or hour < 5

    def _move_toward(self, tx: float, ty: float, dt: float, min_speed: float = 2.5, max_speed: float = 18.0) -> float:
        dx = tx - self.pos_x
        dy = ty - self.pos_y
        dist = math.hypot(dx, dy)
        if dist <= 1e-6:
            return 0.0
        if abs(dx) > 10.0:
            self.facing_left = dx < 0
        speed_per_tick = min(max(dist * 0.085, min_speed), max_speed)
        move_dist = min(dist, speed_per_tick * (dt / 0.016))
        self.pos_x += (dx / dist) * move_dist
        self.pos_y += (dy / dist) * move_dist
        return math.hypot(tx - self.pos_x, ty - self.pos_y)

    def step(
        self,
        cursor_x: float,
        cursor_y: float,
        dt: float,
        frame_counts: dict[str, int],
        *,
        key_pressed: bool = False,
        typed_char: str | None = None,
        caret_pos: tuple[float, float] | None = None,
        audio_playing: bool = False,
        perch_pos: tuple[float, float] | None = None,
        hour: int | None = None,
        bug_pos: tuple[float, float] | None = None,
        copy_triggered: bool = False,
        paste_triggered: bool = False,
        scrolled: bool = False,
        mouse_prey_pos: tuple[float, float] | None = None,
    ) -> KnockEvent | None:
        """Advance state machine by dt seconds. Returns KnockEvent when a letter is slapped."""
        current_hour = datetime.now().hour if hour is None else hour

        cursor_moved = 0.0
        if self._last_cursor is not None:
            cursor_moved = math.hypot(cursor_x - self._last_cursor[0], cursor_y - self._last_cursor[1])
        self._last_cursor = (cursor_x, cursor_y)

        if self._rest_cursor is None:
            self._rest_cursor = (cursor_x, cursor_y)

        if self.paused:
            return None

        if self.jump_cooldown > 0.0:
            self.jump_cooldown = max(0.0, self.jump_cooldown - dt)
        if self._startled_cooldown > 0.0:
            self._startled_cooldown = max(0.0, self._startled_cooldown - dt)

        if typed_char:
            self.last_typed_char = typed_char

        # 0. Pomodoro timer tick
        if self.pomodoro_phase is not None:
            self.pomodoro_remaining = max(0.0, self.pomodoro_remaining - dt)
            if self.pomodoro_remaining <= 0.0:
                if self.pomodoro_phase == "focus":
                    self.pomodoro_phase = "break"
                    self.pomodoro_remaining = self.pomodoro_break_duration
                    self.mode = "BREAK"
                    self._pomodoro_event = "break_started"
                else:
                    self.pomodoro_phase = None
                    self.mode = "IDLE"
                    self._pomodoro_event = "break_ended"

        # 0b. Periodic coordinated reminders (20-20-20 eye care, stretch, lunch/evening, water)
        if self._reminder_cooldown > 0.0:
            self._reminder_cooldown = max(0.0, self._reminder_cooldown - dt)

        if self.pomodoro_phase is None and not self.laser_active:
            if self.eyecare_enabled:
                self._eyecare_elapsed += dt
            if self.stretch_enabled:
                self._stretch_elapsed += dt
            if self.reminders_enabled:
                self._water_elapsed += dt

            if self._reminder_cooldown <= 0.0:
                if self.reminders_enabled and 12 <= current_hour < 14 and not self._shown_lunch:
                    self._shown_lunch = True
                    self._reminder_cooldown = 180.0
                    self.trigger_time_reminder(current_hour)
                elif self.reminders_enabled and 17 <= current_hour < 19 and not self._shown_evening:
                    self._shown_evening = True
                    self._reminder_cooldown = 180.0
                    self.trigger_time_reminder(current_hour)
                elif self.eyecare_enabled and self._eyecare_elapsed >= 20 * 60:
                    self._eyecare_elapsed = 0.0
                    self.trigger_eye_care()
                elif self.stretch_enabled and self._stretch_elapsed >= 60 * 60:
                    self._stretch_elapsed = 0.0
                    self.trigger_stretch()
                elif self.reminders_enabled and self._water_elapsed >= 45 * 60:
                    self._water_elapsed = 0.0
                    self._reminder_cooldown = 180.0
                    self.trigger_time_reminder(0)

        knock_event: KnockEvent | None = None

        # 0c. Copy / Paste reactions (Ctrl+C -> STASH, Ctrl+V -> TOSS)
        if copy_triggered and self.pomodoro_phase != "break":
            self.mode = "STASH"
            self._action_timer = 0.50
            self.has_stashed_item = True
            self.force_sleep = False
            self.idle_elapsed = 0.0
            self.set_anim_state("stash")
        elif paste_triggered and self.pomodoro_phase != "break":
            self.mode = "TOSS"
            self._action_timer = 0.45
            self.has_stashed_item = False
            self.force_sleep = False
            self.idle_elapsed = 0.0
            self.set_anim_state("toss")
            offset_x = -24.0 if self.facing_left else 24.0
            knock_event = KnockEvent(x=self.pos_x + offset_x, y=self.pos_y - 8.0, char="✦")

        # 0d. Scroll -> play with yarn ball
        if (
            scrolled
            and self.yarn_on_scroll_enabled
            and self.pomodoro_phase != "break"
            and not self.laser_active
            and self.mode not in ("STASH", "TOSS", "CATCH_BUG", "CHASE_MOUSE")
        ):
            self.mode = "YARN_PLAY"
            self._yarn_timer = 2.0
            self.force_sleep = False
            self.idle_elapsed = 0.0
            self.set_anim_state("yarn")

        # 1. Keypress transitions to TYPING (unless in Pomodoro break, laser, or copy/paste)
        if key_pressed and self.pomodoro_phase != "break" and not self.laser_active and not copy_triggered and not paste_triggered:
            self.mode = "TYPING"
            self.force_sleep = False
            self.idle_elapsed = 0.0
            self.knocked_this_idle = False
            self._typing_active_timer = 0.35
            self._rest_cursor = (cursor_x, cursor_y)
            if self.state == "typing":
                count = max(1, frame_counts.get("typing", 2))
                self.frame_index = (self.frame_index + 1) % count
                self.anim_elapsed = 0.0

            if self.typing_chat_enabled:
                if typed_char == "\b":
                    self._typed_buffer = self._typed_buffer[:-1]
                elif typed_char:
                    self._typed_buffer = (self._typed_buffer + typed_char)[-14:]
                self._typed_bubble_timer = 1.8
                bubble_text = self._typed_buffer.strip() if self._typed_buffer.strip() else "tap tap..."
                self._speech_event = SpeechEvent(bubble_text, 1.8)

        if self._typed_bubble_timer > 0.0:
            self._typed_bubble_timer -= dt
            if self._typed_bubble_timer <= 0.0:
                self._typed_buffer = ""

        # 1b. Circling mouse around the cat triggers DIZZY
        if self.mode not in ("DIZZY", "BREAK", "LASER_ZOOMIES", "STASH", "TOSS"):
            dist_orbit = math.hypot(cursor_x - self.pos_x, cursor_y - self.pos_y)
            if 20.0 < dist_orbit < 260.0 and cursor_moved > 2.0:
                theta = math.atan2(cursor_y - self.pos_y, cursor_x - self.pos_x)
                if self._last_orbit_theta is not None:
                    dtheta = (theta - self._last_orbit_theta + math.pi) % (2.0 * math.pi) - math.pi
                    self._orbit_angle += dtheta
                self._last_orbit_theta = theta
            else:
                self._last_orbit_theta = None

            self._orbit_angle *= max(0.0, 1.0 - dt * 0.45)
            if abs(self._orbit_angle) >= 1.8 * 2.0 * math.pi:
                self._orbit_angle = 0.0
                self._last_orbit_theta = None
                self.mode = "DIZZY"
                self._dizzy_timer = 2.8
                self.force_sleep = False
                self.set_anim_state("dizzy")
                self._speech_event = SpeechEvent("Pusing... @_@", 2.5)

        # 2. Mouse movement beyond threshold triggers STARTLED (only on fast close flick) -> CHASE_CURSOR
        rest_dist = math.hypot(cursor_x - self._rest_cursor[0], cursor_y - self._rest_cursor[1])
        if (
            not key_pressed
            and not copy_triggered
            and not paste_triggered
            and self.pomodoro_phase is None
            and not self.laser_active
            and self.mode not in ("STASH", "TOSS", "CATCH_BUG", "CHASE_MOUSE", "CURLED_ON_CURSOR", "STARTLED", "DIZZY")
            and rest_dist > CHASE_TRIGGER_DIST
        ):
            dist_to_cat = math.hypot(cursor_x - self.pos_x, cursor_y - self.pos_y)
            if self.mode in ("IDLE", "SLEEP", "YAWN") and self._startled_cooldown <= 0.0 and cursor_moved > 95.0 and dist_to_cat < 220.0:
                self.mode = "STARTLED"
                self._startled_timer = 0.56
                self._startled_cooldown = 15.0
                self.facing_left = cursor_x < self.pos_x
            else:
                self.mode = "CHASE_CURSOR"
            self.force_sleep = False
            self.idle_elapsed = 0.0
            self.knocked_this_idle = False
            self._chaos_elapsed = 0.0
            self._rest_cursor = (cursor_x, cursor_y)

        # 2b. Digital bug or toy mouse spotted!
        if (
            mouse_prey_pos is not None
            and self.mouse_prey_enabled
            and self.pomodoro_phase is None
            and not self.laser_active
            and not self.force_sleep
            and self.mode not in ("STASH", "TOSS", "BREAK", "CATCH_BUG", "CHASE_MOUSE")
        ):
            self.mode = "CHASE_MOUSE"
            self._mouse_phase = "spot"
            self._mouse_phase_timer = 0.60
            self._mouse_chase_timer = 2.0

        if (
            bug_pos is not None
            and self.bug_hunter_enabled
            and self.pomodoro_phase is None
            and not self.laser_active
            and not self.force_sleep
            and self.mode not in ("STASH", "TOSS", "BREAK", "CATCH_BUG")
        ):
            self.mode = "CATCH_BUG"
            self._bug_phase = "spot"
            self._bug_phase_timer = 0.65

        # 3. Execute current mode
        if self.mode in ("STASH", "TOSS"):
            self._action_timer -= dt
            self.set_anim_state("stash" if self.mode == "STASH" else "toss")
            if self._action_timer <= 0.0:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "YARN_PLAY":
            self._yarn_timer -= dt
            self.set_anim_state("yarn")
            if self._yarn_timer <= 0.0:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "CHASE_MOUSE":
            if self._mouse_phase == "catch_hold":
                self._mouse_phase_timer -= dt
                self.pos_x += (-45.0 if self.facing_left else 45.0) * dt
                self.set_anim_state("pounce")
                if self._mouse_phase_timer <= 0.0:
                    self.mode = "CHASE_CURSOR"
                    self.idle_elapsed = 0.0
                    self._rest_cursor = (cursor_x, cursor_y)
            elif mouse_prey_pos is None:
                self.mode = "CHASE_CURSOR"
                self.set_anim_state("walk")
            else:
                mx, my = mouse_prey_pos
                self.facing_left = mx < self.pos_x
                if self._mouse_phase == "spot":
                    self._mouse_phase_timer -= dt
                    self.set_anim_state("idle")
                    if self._mouse_phase_timer <= 0.0:
                        self._mouse_phase = "stalk"
                        self._mouse_phase_timer = 0.75
                elif self._mouse_phase == "stalk":
                    self._mouse_phase_timer -= dt
                    self._move_toward(mx, my, dt, min_speed=1.5, max_speed=4.0)
                    self.set_anim_state("walk")
                    if self._mouse_phase_timer <= 0.0:
                        self._mouse_phase = "chase"
                else:
                    self._mouse_chase_timer = max(0.0, self._mouse_chase_timer - dt)
                    dist_mouse = math.hypot(mx - self.pos_x, my - self.pos_y)
                    if self._mouse_chase_timer > 0.0:
                        # Keep ~75px behind the scurrying mouse so the final lunge has a clear slide
                        if dist_mouse > 75.0:
                            self._move_toward(mx, my, dt, min_speed=8.0, max_speed=24.0)
                        self.set_anim_state("run")
                    elif dist_mouse > 34.0:
                        self._move_toward(mx, my, dt, min_speed=14.0, max_speed=28.0)
                        self.set_anim_state("pounce" if dist_mouse < 110.0 else "run")
                    else:
                        self._mouse_caught = True
                        self._mouse_phase = "catch_hold"
                        self._mouse_phase_timer = 0.48
                        self.set_anim_state("pounce")
                        self._speech_event = SpeechEvent("Hap! Dapat tikusnya!", 2.5)

        elif self.mode == "HELLO":
            self._hello_timer -= dt
            self.facing_left = False
            self.set_anim_state("hello")
            if self._hello_timer <= 0.0:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "STARTLED":
            self._startled_timer -= dt
            self.set_anim_state("startled")
            if self._startled_timer <= 0.0:
                self.mode = "CHASE_CURSOR"
                self.set_anim_state("run")

        elif self.mode == "DIZZY":
            self._dizzy_timer -= dt
            self.set_anim_state("dizzy")
            if self._dizzy_timer <= 0.0:
                self.mode = "IDLE"
                self.idle_elapsed = 0.0
                self._rest_cursor = (cursor_x, cursor_y)
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "NUDGE_CURSOR":
            if self._nudge_phase == "sneak":
                dist_c = math.hypot(cursor_x - self.pos_x, cursor_y - self.pos_y)
                if dist_c > 28.0:
                    self._move_toward(cursor_x, cursor_y, dt, min_speed=1.8, max_speed=4.5)
                    self.set_anim_state("walk")
                else:
                    self._nudge_phase = "swat"
                    self._nudge_timer = 0.42
                    self.set_anim_state("paw")
                    nudge_dx = random.choice((-55.0, 55.0))
                    nudge_dy = random.uniform(-16.0, 16.0)
                    self._cursor_nudge_event = CursorNudgeEvent(dx=nudge_dx, dy=nudge_dy)
                    self._rest_cursor = (cursor_x + nudge_dx, cursor_y + nudge_dy)
                    self._last_cursor = self._rest_cursor
            else:
                self._nudge_timer -= dt
                self.set_anim_state("paw")
                if self._nudge_timer <= 0.0:
                    self.mode = "IDLE"
                    self.idle_elapsed = 0.0
                    self.set_anim_state(self._idle_anim_for_hour(current_hour))
                    self._speech_event = SpeechEvent("Hehe, geser dikit~", 2.5)

        elif self.mode == "PUSH_OBJECT":
            self._push_timer -= dt
            if self._push_phase == "stare":
                self.set_anim_state("idle")
                if self._push_timer <= 0.0:
                    self._push_phase = "nudge"
                    self._push_timer = 0.90
            elif self._push_phase == "nudge":
                self.set_anim_state("paw")
                self._prop_push_dx = 22.0 * dt
                if self._push_timer <= 0.0:
                    self._push_phase = "watch"
                    self._push_timer = 0.70
                    self._prop_drop = True
                    self._speech_event = SpeechEvent("Oops... jatuh :3", 2.5)
            else:
                self.set_anim_state("idle")
                if self._push_timer <= 0.0:
                    self.mode = "IDLE"
                    self.idle_elapsed = 0.0
                    self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "CURLED_ON_CURSOR":
            cx0, cy0 = self._curled_cursor if self._curled_cursor else (cursor_x, cursor_y)
            if math.hypot(cursor_x - cx0, cursor_y - cy0) > 35.0:
                self.mode = "IDLE"
                self.idle_elapsed = 0.0
                self._rest_cursor = (cursor_x, cursor_y)
                self.set_anim_state("jump")
                self._speech_event = SpeechEvent("Eh bangun!", 2.0)
            else:
                dist_c = math.hypot(cursor_x - self.pos_x, cursor_y - self.pos_y)
                if dist_c > 12.0:
                    self._move_toward(cursor_x, cursor_y, dt, min_speed=3.5, max_speed=12.0)
                    self.set_anim_state("walk")
                else:
                    self.pos_x = cursor_x
                    self.pos_y = cursor_y
                    self.set_anim_state("sleep")

        elif self.mode == "WATER_REMINDER":
            self._water_timer -= dt
            self.set_anim_state("water")
            if self._water_timer <= 0.0:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "EYE_CARE":
            self._eyecare_timer -= dt
            self.set_anim_state("eyecare")
            if self._eyecare_timer <= 0.0:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "STRETCH":
            self._stretch_timer -= dt
            self.set_anim_state("stretch")
            if self._stretch_timer <= 0.0:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "CATCH_BUG":
            if self._bug_phase == "catch_hold":
                self._bug_phase_timer -= dt
                self.pos_x += (-45.0 if self.facing_left else 45.0) * dt
                self.set_anim_state("pounce")
                if self._bug_phase_timer <= 0.0:
                    self.mode = "IDLE"
                    self.idle_elapsed = 0.0
                    self.set_anim_state(self._idle_anim_for_hour(current_hour))
            elif bug_pos is None:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))
            else:
                bx, by = bug_pos
                self.facing_left = bx < self.pos_x
                if self._bug_phase == "spot":
                    # Notice the bug first
                    self._bug_phase_timer -= dt
                    self.set_anim_state("idle")
                    if self._bug_phase_timer <= 0.0:
                        self._bug_phase = "stalk"
                        self._bug_phase_timer = 0.85
                elif self._bug_phase == "stalk":
                    # Slowly stalk/watch the bug
                    self._bug_phase_timer -= dt
                    self._move_toward(bx, by, dt, min_speed=1.5, max_speed=4.0)
                    self.set_anim_state("walk")
                    if self._bug_phase_timer <= 0.0:
                        self._bug_phase = "pounce"
                else:
                    dist_bug = math.hypot(bx - self.pos_x, by - self.pos_y)
                    if dist_bug > 34.0:
                        self._move_toward(bx, by, dt, min_speed=12.0, max_speed=26.0)
                        self.set_anim_state("pounce" if dist_bug < 110.0 else "run")
                    else:
                        self._bug_caught = True
                        self._bug_phase = "catch_hold"
                        self._bug_phase_timer = 0.48
                        self.set_anim_state("pounce")
                        self._speech_event = SpeechEvent("Got it :3", 2.5)

        elif self.pomodoro_phase == "break" or self.mode == "BREAK":
            self.mode = "BREAK"
            self.facing_left = False
            self.set_anim_state("coffee")

        elif self.laser_active:
            self.mode = "LASER_ZOOMIES"
            self.force_sleep = False
            self.idle_elapsed = 0.0
            if self._zoomies_timer > 0.0:
                self._zoomies_timer -= dt
                if self._zoomies_timer <= 0.0:
                    self._zoomies_offset_x = 0.0

            target_x = cursor_x + self._zoomies_offset_x
            dist_laser = math.hypot(target_x - self.pos_x, cursor_y - self.pos_y)
            if dist_laser > 28.0:
                self._move_toward(target_x, cursor_y, dt, min_speed=9.0, max_speed=28.0)
                self.set_anim_state("run")
            elif self._zoomies_timer <= 0.0:
                # Commit to a smooth overshoot dash past the laser dot
                self._zoomies_offset_x = -110.0 if self.pos_x >= cursor_x else 110.0
                self._zoomies_timer = 0.55
                self.set_anim_state("jump")
            else:
                self.set_anim_state("idle")

        elif self.pomodoro_phase == "focus":
            self.mode = "TYPING"
            dist_corner = math.hypot(self.corner_x - self.pos_x, self.corner_y - self.pos_y)
            if dist_corner > 12.0:
                self._move_toward(self.corner_x, self.corner_y, dt, min_speed=4.0, max_speed=22.0)
                self.set_anim_state("run" if dist_corner > RUN_DISTANCE else "walk")
            else:
                self.pos_x = self.corner_x
                self.pos_y = self.corner_y
                self.facing_left = False
                self.set_anim_state("typing")
                self.anim_elapsed += dt
                if self.anim_elapsed >= 0.35:
                    self.anim_elapsed = 0.0
                    count = max(1, frame_counts.get("typing", 2))
                    self.frame_index = (self.frame_index + 1) % count

        elif self.force_sleep:
            self.mode = "SLEEP"
            self.set_anim_state("sleep")

        elif self.mode == "TYPING":
            dist_corner = math.hypot(self.corner_x - self.pos_x, self.corner_y - self.pos_y)
            if dist_corner > 12.0:
                self._move_toward(self.corner_x, self.corner_y, dt, min_speed=4.0, max_speed=22.0)
                self.set_anim_state("run" if dist_corner > RUN_DISTANCE else "walk")
            else:
                self.pos_x = self.corner_x
                self.pos_y = self.corner_y
                self.facing_left = False
                self.set_anim_state("typing")

            if self._typing_active_timer > 0.0:
                self._typing_active_timer = max(0.0, self._typing_active_timer - dt)
                self.idle_elapsed = 0.0
            elif self.vibe_enabled and audio_playing:
                self.mode = "VIBE"
                self._vibe_grace_timer = 1.2
                self.set_anim_state("vibe")
            else:
                self.idle_elapsed += dt
                if self.idle_elapsed >= KNOCK_AFTER_SEC:
                    self._start_knock()

        elif self.mode == "CHASE_CURSOR":
            dx = cursor_x - self.pos_x
            dy = cursor_y - self.pos_y
            dist = math.hypot(dx, dy)
            if dist > STOP_DISTANCE:
                self.idle_elapsed = 0.0
                self._rest_cursor = (cursor_x, cursor_y)
                self._move_toward(cursor_x, cursor_y, dt)
                if self.jump_timer > 0.0:
                    self.jump_timer = max(0.0, self.jump_timer - dt)
                    self.set_anim_state("jump")
                elif cursor_moved > 55.0 and dist > 140.0 and self.jump_cooldown <= 0.0:
                    self.jump_timer = 0.28
                    self.jump_cooldown = 1.2
                    self.set_anim_state("jump")
                elif dist > RUN_DISTANCE:
                    self.set_anim_state("run")
                else:
                    self.set_anim_state("walk")
            else:
                self.jump_timer = 0.0
                self.mode = "IDLE"
                self._rest_cursor = (cursor_x, cursor_y)
                self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "KNOCK_LETTER":
            tx, ty = caret_pos if caret_pos is not None else (self.corner_x - 220.0, self.corner_y - 160.0)
            if self._knock_phase == "approach":
                stand_x = tx - 28.0
                dist_target = math.hypot(stand_x - self.pos_x, ty - self.pos_y)
                if dist_target > 14.0:
                    self._move_toward(stand_x, ty, dt, min_speed=2.5, max_speed=10.0)
                    self.set_anim_state("walk")
                else:
                    self._knock_phase = "swipe"
                    self._swipe_elapsed = 0.0
                    self._slap_emitted = False
                    self.facing_left = tx < self.pos_x
                    self.set_anim_state("paw")
            else:
                self._swipe_elapsed += dt
                self.set_anim_state("paw")
                if not self._slap_emitted and self._swipe_elapsed >= FRAME_INTERVAL_SEC["paw"] * 2:
                    self._slap_emitted = True
                    knock_event = KnockEvent(x=tx, y=ty, char=self.last_typed_char)
                if self._swipe_elapsed >= FRAME_INTERVAL_SEC["paw"] * 3.5:
                    self.mode = "IDLE"
                    self.idle_elapsed = 0.0
                    self.knocked_this_idle = True
                    self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "VIBE":
            if not self.vibe_enabled:
                self.mode = "IDLE"
                self.set_anim_state(self._idle_anim_for_hour(current_hour))
            elif audio_playing:
                self._vibe_grace_timer = 1.2
                self.set_anim_state("vibe")
            else:
                self._vibe_grace_timer -= dt
                if self._vibe_grace_timer <= 0.0:
                    self.mode = "IDLE"
                    self.idle_elapsed = 0.0
                    self.set_anim_state(self._idle_anim_for_hour(current_hour))

        elif self.mode == "YAWN":
            self._yawn_timer -= dt
            self.set_anim_state("yawn")
            if self._yawn_timer <= 0.0:
                self.mode = "SLEEP"
                self.set_anim_state("sleep")

        elif self.mode == "SLEEP":
            self.set_anim_state("sleep")

        else:  # IDLE
            self._meow_elapsed += dt
            if self._meow_elapsed >= 25.0 and self._speech_event is None:
                self._meow_elapsed = 0.0
                voices = ("Woof~", "Arf!", "Guk~") if self.is_dog else ("Meow~", "Meow!", "Mrrrow~")
                self._speech_event = SpeechEvent(random.choice(voices), 2.5)

            if self.vibe_enabled and audio_playing:
                self.mode = "VIBE"
                self._vibe_grace_timer = 1.2
                self.set_anim_state("vibe")
            else:
                # Perch on top edge of active window when idle
                if self.perch_enabled and perch_pos is not None:
                    px, py = perch_pos
                    if math.hypot(px - self.pos_x, py - self.pos_y) > 16.0:
                        self._move_toward(px, py, dt, min_speed=3.0, max_speed=14.0)
                        self.set_anim_state("walk")
                        # Advance walk animation and return
                        count = max(1, frame_counts.get(self.state, 1))
                        interval = FRAME_INTERVAL_SEC[self.state]
                        self.anim_elapsed += dt
                        if self.anim_elapsed >= interval:
                            self.anim_elapsed %= interval
                            self.frame_index = (self.frame_index + 1) % count
                        return knock_event

                self.idle_elapsed += dt
                if self.chaos_mischief_enabled and not self._is_night(current_hour):
                    self._chaos_elapsed += dt
                    if self._chaos_elapsed >= 12.0:
                        self._chaos_elapsed = 0.0
                        choice = self._chaos_cycle % 3
                        self._chaos_cycle += 1
                        if choice == 0:
                            self.start_nudge_cursor()
                            return knock_event
                        elif choice == 1:
                            self.start_push_object()
                            return knock_event
                        else:
                            self.start_sit_on_cursor(cursor_x, cursor_y)
                            self._speech_event = SpeechEvent("Lagi mager, geser aja :3", 3.0)
                            return knock_event

                night = self.auto_mood_enabled and self._is_night(current_hour)
                sleep_threshold = NIGHT_SLEEP_AFTER_IDLE_SEC if night else SLEEP_AFTER_IDLE_SEC

                if not self.knocked_this_idle and not night and self.idle_elapsed >= KNOCK_AFTER_SEC:
                    self._start_knock()
                elif self.idle_elapsed >= sleep_threshold:
                    if night:
                        self.mode = "YAWN"
                        self._yawn_timer = 1.05
                        self.set_anim_state("yawn")
                    else:
                        self.mode = "SLEEP"
                        self.set_anim_state("sleep")
                else:
                    self.set_anim_state(self._idle_anim_for_hour(current_hour))

        # 4. Advance sprite animation frame
        count = max(1, frame_counts.get(self.state, 1))
        if self.state != "typing":
            interval = FRAME_INTERVAL_SEC[self.state]
            self.anim_elapsed += dt
            if self.anim_elapsed >= interval:
                self.anim_elapsed %= interval
                self.frame_index = (self.frame_index + 1) % count

        return knock_event

    def _start_knock(self) -> None:
        self.mode = "KNOCK_LETTER"
        self._knock_phase = "approach"
        self._swipe_elapsed = 0.0
        self._slap_emitted = False

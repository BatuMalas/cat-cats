"""Unit tests for the Interactive Typing Cat state machine, physics, and sprites."""

import math
import tempfile
import unittest
from pathlib import Path

from pet import discover_characters, format_debug_hud, is_rect_fullscreen
from state_machine import (
    ANIM_STATES,
    KNOCK_AFTER_SEC,
    SLEEP_AFTER_IDLE_SEC,
    DigitalBug,
    FallingLetter,
    FallingProp,
    PetStateMachine,
    ToyMouse,
)


class TestInteractiveTypingCat(unittest.TestCase):
    def setUp(self) -> None:
        self.counts = {s: 3 for s in ANIM_STATES}
        self.counts["typing"] = 2
        self.counts["jump"] = 2

    def test_typing_in_corner_and_return_from_chase(self) -> None:
        sm = PetStateMachine(start_x=100.0, start_y=100.0, corner_x=1200.0, corner_y=700.0)
        # Keypress from afar -> TYPING mode, runs back to bottom-right corner
        sm.step(100.0, 100.0, 0.016, self.counts, key_pressed=True, typed_char="K")
        self.assertEqual(sm.mode, "TYPING")
        self.assertEqual(sm.state, "run")

        # Simulate arriving at corner
        sm.pos_x, sm.pos_y = 1200.0, 700.0
        sm.step(100.0, 100.0, 0.016, self.counts, key_pressed=True, typed_char="A")
        self.assertEqual(sm.state, "typing")
        f1 = sm.frame_index
        sm.step(100.0, 100.0, 0.016, self.counts, key_pressed=True, typed_char="T")
        self.assertNotEqual(sm.frame_index, f1)

    def test_chase_cursor_when_mouse_moves(self) -> None:
        sm = PetStateMachine(start_x=1200.0, start_y=700.0, corner_x=1200.0, corner_y=700.0)
        sm.step(100.0, 100.0, 0.016, self.counts, key_pressed=True)
        self.assertEqual(sm.mode, "TYPING")

        # Mouse moves > 50px -> exits TYPING and chases cursor
        sm.step(300.0, 300.0, 0.016, self.counts)
        self.assertEqual(sm.mode, "CHASE_CURSOR")
        self.assertTrue(sm.facing_left)

    def test_idle_triggers_knock_letter_and_then_sleep(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0, corner_x=1200.0, corner_y=700.0)
        sm.step(500.0, 500.0, 0.016, self.counts)
        self.assertEqual(sm.mode, "IDLE")

        # Idle for KNOCK_AFTER_SEC -> KNOCK_LETTER
        elapsed = 0.0
        while elapsed < KNOCK_AFTER_SEC + 0.1:
            sm.step(500.0, 500.0, 0.5, self.counts, caret_pos=(520.0, 500.0))
            elapsed += 0.5
        self.assertEqual(sm.mode, "KNOCK_LETTER")

        # Walk & swipe -> emits KnockEvent, then returns to IDLE
        knocked = None
        for _ in range(40):
            ev = sm.step(500.0, 500.0, 0.05, self.counts, caret_pos=(520.0, 500.0))
            if ev is not None:
                knocked = ev
        self.assertIsNotNone(knocked)
        self.assertEqual(sm.mode, "IDLE")

        # Continued idle -> SLEEP
        elapsed = 0.0
        while elapsed < SLEEP_AFTER_IDLE_SEC + 0.1:
            sm.step(500.0, 500.0, 0.5, self.counts)
            elapsed += 0.5
        self.assertEqual(sm.mode, "SLEEP")
        self.assertEqual(sm.state, "sleep")

    def test_paused_does_not_spike_cursor_on_resume(self) -> None:
        sm = PetStateMachine(start_x=100.0, start_y=100.0)
        sm.step(100.0, 100.0, 0.016, self.counts)
        sm.paused = True
        sm.step(900.0, 100.0, 0.016, self.counts)
        sm.paused = False
        sm.step(905.0, 100.0, 0.016, self.counts)
        self.assertNotEqual(sm.state, "jump")

    def test_falling_letter_gravity(self) -> None:
        letter = FallingLetter(x=500.0, y=300.0, char="Z", push_right=True)
        for _ in range(40):
            letter.step(0.05, bottom_y=800.0)
        self.assertFalse(letter.alive)
        self.assertGreater(letter.angle, 0.0)

    def test_vibe_mode_when_audio_plays(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0)
        sm.step(500.0, 500.0, 0.016, self.counts, audio_playing=True, hour=14)
        self.assertEqual(sm.mode, "VIBE")
        self.assertEqual(sm.state, "vibe")

        # Grace period ends after audio stops -> returns to IDLE
        for _ in range(30):
            sm.step(500.0, 500.0, 0.1, self.counts, audio_playing=False, hour=14)
        self.assertEqual(sm.mode, "IDLE")

    def test_laser_zoomies_mode(self) -> None:
        sm = PetStateMachine(start_x=100.0, start_y=100.0)
        sm.laser_active = True
        sm.step(600.0, 300.0, 0.016, self.counts, hour=14)
        self.assertEqual(sm.mode, "LASER_ZOOMIES")
        self.assertEqual(sm.state, "run")

        # When reaching laser dot, overshoots with jump for zoomies
        sm.pos_x, sm.pos_y = 600.0, 300.0
        sm.step(600.0, 300.0, 0.016, self.counts, hour=14)
        self.assertEqual(sm.state, "jump")
        self.assertNotEqual(sm._zoomies_offset_x, 0.0)

    def test_window_perch_when_idle(self) -> None:
        sm = PetStateMachine(start_x=100.0, start_y=100.0)
        sm.step(100.0, 100.0, 0.016, self.counts, perch_pos=(400.0, 120.0), hour=14)
        self.assertEqual(sm.state, "walk")
        self.assertGreater(sm.pos_x, 100.0)

    def test_morning_scarf_and_night_yawn_sleep(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0)
        # Morning (8 AM) -> wears scarf when idle
        sm.step(500.0, 500.0, 0.016, self.counts, hour=8)
        self.assertEqual(sm.state, "scarf")

        # Night (22:00) -> yawns then sleeps faster (~2.5s)
        sm2 = PetStateMachine(start_x=500.0, start_y=500.0)
        for _ in range(6):
            sm2.step(500.0, 500.0, 0.5, self.counts, hour=22)
        self.assertEqual(sm2.mode, "YAWN")
        self.assertEqual(sm2.state, "yawn")

        for _ in range(4):
            sm2.step(500.0, 500.0, 0.4, self.counts, hour=22)
        self.assertEqual(sm2.mode, "SLEEP")
        self.assertEqual(sm2.state, "sleep")

    def test_time_based_reminders_and_water_mode(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0)
        sm.step(500.0, 500.0, 0.016, self.counts, hour=12)
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertIn("makan siang", ev.text.lower())

        sm.trigger_time_reminder(hour=10)
        ev2 = sm.pop_speech_event()
        self.assertIsNotNone(ev2)
        self.assertIn("minum", ev2.text.lower())
        self.assertEqual(sm.mode, "WATER_REMINDER")
        self.assertEqual(sm.state, "water")

    def test_digital_bug_chase_and_catch(self) -> None:
        bug = DigitalBug(start_x=200.0, start_y=200.0, moving_right=True)
        bug.step(0.1, 1920.0, 1080.0)
        self.assertTrue(bug.alive)

        sm = PetStateMachine(start_x=100.0, start_y=200.0)
        # Phase 1: spot (alert idle)
        sm.step(100.0, 200.0, 0.1, self.counts, bug_pos=(450.0, 200.0), hour=14)
        self.assertEqual(sm.mode, "CATCH_BUG")
        self.assertEqual(sm.state, "idle")

        # Phase 2: stalk (slow walk)
        for _ in range(7):
            sm.step(100.0, 200.0, 0.1, self.counts, bug_pos=(450.0, 200.0), hour=14)
        self.assertEqual(sm.state, "walk")

        # Phase 3: pounce (run -> jumping attack)
        for _ in range(10):
            sm.step(100.0, 200.0, 0.1, self.counts, bug_pos=(450.0, 200.0), hour=14)
        self.assertIn(sm.state, ("run", "pounce"))

        # Close enough -> catches bug and emits speech bubble
        sm.pos_x, sm.pos_y = 440.0, 200.0
        sm.step(100.0, 200.0, 0.016, self.counts, bug_pos=(450.0, 200.0), hour=14)
        self.assertTrue(sm.pop_bug_caught())
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertTrue(len(ev.text) > 0)

    def test_periodic_meow_speech_event(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0)
        sm.knocked_this_idle = True
        sm._meow_elapsed = 24.9
        sm.step(500.0, 500.0, 0.2, self.counts, hour=14)
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertIn("m", ev.text.lower())

    def test_copy_paste_stash_and_toss(self) -> None:
        sm = PetStateMachine(start_x=300.0, start_y=300.0)
        sm.step(300.0, 300.0, 0.016, self.counts, copy_triggered=True, hour=14)
        self.assertEqual(sm.mode, "STASH")
        self.assertEqual(sm.state, "stash")
        self.assertTrue(sm.has_stashed_item)

        ev = sm.step(300.0, 300.0, 0.016, self.counts, paste_triggered=True, hour=14)
        self.assertEqual(sm.mode, "TOSS")
        self.assertEqual(sm.state, "toss")
        self.assertFalse(sm.has_stashed_item)
        self.assertIsNotNone(ev)

    def test_scroll_triggers_yarn_play(self) -> None:
        sm = PetStateMachine(start_x=400.0, start_y=400.0)
        sm.step(400.0, 400.0, 0.016, self.counts, scrolled=True, hour=14)
        self.assertEqual(sm.mode, "YARN_PLAY")
        self.assertEqual(sm.state, "yarn")

        # After 2s without scroll, returns to IDLE
        for _ in range(15):
            sm.step(400.0, 400.0, 0.2, self.counts, hour=14)
        self.assertEqual(sm.mode, "IDLE")

    def test_chase_and_catch_toy_mouse(self) -> None:
        prey = ToyMouse(start_x=100.0, start_y=700.0, moving_right=True)
        prey.step(0.1, 1920.0)
        self.assertTrue(prey.alive)

        sm = PetStateMachine(start_x=100.0, start_y=700.0)
        # Phase 1: spot (idle)
        sm.step(100.0, 700.0, 0.1, self.counts, mouse_prey_pos=(450.0, 700.0), hour=14)
        self.assertEqual(sm.mode, "CHASE_MOUSE")
        self.assertEqual(sm.state, "idle")

        # Phase 2: stalk (walk)
        for _ in range(7):
            sm.step(100.0, 700.0, 0.1, self.counts, mouse_prey_pos=(450.0, 700.0), hour=14)
        self.assertEqual(sm.state, "walk")

        # Phase 3: chase (runs for ~2.0s before catching)
        for _ in range(10):
            sm.step(100.0, 700.0, 0.1, self.counts, mouse_prey_pos=(450.0, 700.0), hour=14)
        self.assertEqual(sm.mode, "CHASE_MOUSE")
        self.assertEqual(sm.state, "run")
        self.assertFalse(sm.pop_mouse_caught())

        # Finish chase timer and catch -> returns to CHASE_CURSOR
        caught = False
        for _ in range(20):
            sm.step(100.0, 700.0, 0.1, self.counts, mouse_prey_pos=(450.0, 700.0), hour=14)
            if sm.pop_mouse_caught():
                caught = True
                break
        self.assertTrue(caught)
        self.assertEqual(sm.state, "pounce")
        # Even after mouse despawns (mouse_prey_pos=None), catch_hold keeps pounce playing!
        sm.step(100.0, 700.0, 0.1, self.counts, mouse_prey_pos=None, hour=14)
        self.assertEqual(sm.mode, "CHASE_MOUSE")
        self.assertEqual(sm.state, "pounce")
        # Finish pounce catch_hold (~0.48s) -> returns to CHASE_CURSOR
        returned = False
        for _ in range(6):
            sm.step(100.0, 700.0, 0.1, self.counts, mouse_prey_pos=None, hour=14)
            if sm.mode == "CHASE_CURSOR":
                returned = True
                break
        self.assertTrue(returned)
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertIn("tikus", ev.text.lower())

    def test_nudge_cursor_sneak_and_swat(self) -> None:
        sm = PetStateMachine(start_x=100.0, start_y=100.0)
        sm.start_nudge_cursor()
        # Sneaks toward cursor
        sm.step(200.0, 100.0, 0.1, self.counts, hour=14)
        self.assertEqual(sm.mode, "NUDGE_CURSOR")
        self.assertEqual(sm.state, "walk")

        # Reaches cursor -> swats and emits CursorNudgeEvent
        sm.pos_x, sm.pos_y = 190.0, 100.0
        sm.step(200.0, 100.0, 0.016, self.counts, hour=14)
        nudge = sm.pop_cursor_nudge()
        self.assertIsNotNone(nudge)
        self.assertNotEqual(nudge.dx, 0.0)

    def test_push_object_off_edge_classic_cat_move(self) -> None:
        sm = PetStateMachine(start_x=400.0, start_y=200.0)
        sm.start_push_object(kind="cup")
        spawn = sm.pop_prop_spawn()
        self.assertIsNotNone(spawn)
        self.assertEqual(spawn.kind, "cup")

        prop = FallingProp(spawn.x, spawn.y, spawn.kind)
        # Stare -> Nudge -> Drop
        for _ in range(25):
            sm.step(100.0, 100.0, 0.1, self.counts, hour=14)
            dx, drop = sm.pop_prop_action()
            if dx:
                prop.nudge(dx)
            if drop:
                prop.start_fall(push_right=True)
        self.assertTrue(prop.falling)
        for _ in range(30):
            prop.step(0.05, bottom_y=800.0)
        self.assertFalse(prop.alive)

    def test_sit_on_cursor_until_mouse_moves(self) -> None:
        sm = PetStateMachine(start_x=300.0, start_y=300.0)
        sm.start_sit_on_cursor(300.0, 300.0)
        sm.step(300.0, 300.0, 0.016, self.counts, hour=14)
        self.assertEqual(sm.mode, "CURLED_ON_CURSOR")
        self.assertEqual(sm.state, "sleep")

        # Moving mouse > 35px wakes the cat up
        sm.step(360.0, 300.0, 0.016, self.counts, hour=14)
        self.assertEqual(sm.mode, "IDLE")
        self.assertEqual(sm.state, "jump")

    def test_startup_hello_and_startled_on_mouse_move(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0, play_hello_on_start=True)
        self.assertEqual(sm.mode, "HELLO")
        self.assertEqual(sm.state, "hello")
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertIn("halo", ev.text.lower())

        # Finish hello -> IDLE
        for _ in range(10):
            sm.step(480.0, 500.0, 0.2, self.counts, hour=14)
        self.assertEqual(sm.mode, "IDLE")

        # Gentle move -> CHASE_CURSOR (not startled)
        sm.step(510.0, 500.0, 0.016, self.counts, hour=14)
        sm.step(560.0, 500.0, 0.016, self.counts, hour=14)
        self.assertEqual(sm.mode, "CHASE_CURSOR")

        # Fast close flick from IDLE -> STARTLED -> CHASE_CURSOR
        sm2 = PetStateMachine(start_x=500.0, start_y=500.0)
        sm2.step(460.0, 500.0, 0.016, self.counts, hour=14)
        sm2.step(600.0, 500.0, 0.016, self.counts, hour=14)
        self.assertEqual(sm2.mode, "STARTLED")
        self.assertEqual(sm2.state, "startled")

        for _ in range(5):
            sm2.step(600.0, 500.0, 0.15, self.counts, hour=14)
        self.assertEqual(sm2.mode, "CHASE_CURSOR")

    def test_dizzy_when_mouse_circles_cat(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0)
        # Circle mouse 3 times around the cat at radius 80px
        for step_idx in range(36):
            angle = (step_idx / 12.0) * 2.0 * math.pi
            cx = 500.0 + 80.0 * math.cos(angle)
            cy = 500.0 + 80.0 * math.sin(angle)
            sm.step(cx, cy, 0.03, self.counts, hour=14)
            if sm.mode == "DIZZY":
                break
        self.assertEqual(sm.mode, "DIZZY")
        self.assertEqual(sm.state, "dizzy")
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertIn("pusing", ev.text.lower())

    def test_typing_chat_bubble_shows_typed_letters(self) -> None:
        sm = PetStateMachine(start_x=1200.0, start_y=700.0, corner_x=1200.0, corner_y=700.0)
        for ch in ("H", "I", " "):
            sm.step(100.0, 100.0, 0.016, self.counts, key_pressed=True, typed_char=ch)
        sm.step(100.0, 100.0, 0.016, self.counts, key_pressed=True, typed_char="!")
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertEqual(ev.text, "HI !")

        # Backspace removes last character
        sm.step(100.0, 100.0, 0.016, self.counts, key_pressed=True, typed_char="\b")
        ev2 = sm.pop_speech_event()
        self.assertIsNotNone(ev2)
        self.assertEqual(ev2.text, "HI")

    def test_eye_care_and_stretch_reminders_with_cooldown(self) -> None:
        sm = PetStateMachine(start_x=500.0, start_y=500.0)
        # Advance 20 minutes -> triggers EYE_CARE
        sm._eyecare_elapsed = 20 * 60 - 0.1
        sm.step(500.0, 500.0, 0.2, self.counts, hour=14)
        self.assertEqual(sm.mode, "EYE_CARE")
        self.assertEqual(sm.state, "eyecare")
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertIn("20", ev.text)

        # Even if stretch reaches 60 min immediately, cooldown prevents back-to-back spam
        sm._stretch_elapsed = 60 * 60
        sm.step(500.0, 500.0, 0.2, self.counts, hour=14)
        self.assertNotEqual(sm.mode, "STRETCH")

        # Direct trigger_stretch works and plays stretch animation
        sm.trigger_stretch()
        self.assertEqual(sm.mode, "STRETCH")
        self.assertEqual(sm.state, "stretch")

    def test_dog_characters_discovered_and_bark(self) -> None:
        chars = discover_characters(Path(__file__).parent / "assets")
        for dog in ("golden", "poodle", "spike"):
            self.assertIn(dog, chars)

        sm = PetStateMachine(start_x=500.0, start_y=500.0)
        sm.is_dog = True
        sm.knocked_this_idle = True
        sm._meow_elapsed = 24.9
        sm.step(500.0, 500.0, 0.2, self.counts, hour=14)
        ev = sm.pop_speech_event()
        self.assertIsNotNone(ev)
        self.assertIn(ev.text, ("Woof~", "Arf!", "Guk~"))

    def test_pomodoro_focus_to_break_coffee(self) -> None:
        sm = PetStateMachine(start_x=1200.0, start_y=700.0, corner_x=1200.0, corner_y=700.0)
        sm.start_pomodoro(focus_sec=1.0, break_sec=2.0)
        sm.step(100.0, 100.0, 0.5, self.counts)
        self.assertEqual(sm.pomodoro_phase, "focus")
        self.assertEqual(sm.mode, "TYPING")

        # Focus ends -> break starts with coffee animation
        sm.step(100.0, 100.0, 0.6, self.counts)
        self.assertEqual(sm.pomodoro_phase, "break")
        self.assertEqual(sm.mode, "BREAK")
        self.assertEqual(sm.state, "coffee")
        self.assertEqual(sm.pop_pomodoro_event(), "break_started")

        # Break ends -> returns to IDLE
        for _ in range(5):
            sm.step(100.0, 100.0, 0.5, self.counts)
        self.assertIsNone(sm.pomodoro_phase)
        self.assertEqual(sm.pop_pomodoro_event(), "break_ended")

    def test_fullscreen_rect_detection(self) -> None:
        monitor = (0, 0, 1920, 1080)
        self.assertTrue(is_rect_fullscreen((0, 0, 1920, 1080), monitor))
        self.assertTrue(is_rect_fullscreen((-8, -8, 1928, 1088), monitor))
        self.assertFalse(is_rect_fullscreen((100, 100, 1200, 800), monitor))
        self.assertFalse(is_rect_fullscreen((0, 0, 0, 0), monitor))

    def test_discover_custom_character_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "calico_cat").mkdir()
            (root / "calico_cat" / "idle_0.png").write_bytes(b"png")
            (root / "empty_folder").mkdir()
            found = discover_characters(root)
            self.assertEqual(found, {"calico_cat": "Calico Cat"})

    def test_debug_hud_formatting(self) -> None:
        line1, line2 = format_debug_hud("CHASE_CURSOR", "run", 120.0, -45.0, 59.8)
        self.assertIn("CHASE_CURSOR", line1)
        self.assertIn("60 FPS", line1)
        self.assertIn("dx:+120", line2)
        self.assertIn("dy:-45", line2)

    def test_sprites_exist_for_all_characters_and_states(self) -> None:
        assets_dir = Path(__file__).parent / "assets"
        chars = discover_characters(assets_dir)
        self.assertIn("black", chars)
        for char in chars:
            for state in ANIM_STATES:
                files = list((assets_dir / char).glob(f"{state}_*.png"))
                self.assertGreater(len(files), 0, f"Missing sprites for {char}/{state}")


if __name__ == "__main__":
    unittest.main()

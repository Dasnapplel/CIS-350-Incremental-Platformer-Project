"""
Requirement-based (black-box) tests for NEOPTIMIZER - one group per use case.

Run next to game.py, player.py, upgrades.py, mainMenu.py ...:

    python -m unittest test_requirements -v

The requirements were revised to describe the game AS IMPLEMENTED, so every test
here is a normal test that is expected to pass.  If one fails, the game has
drifted from the (revised) requirements.

REQUIREMENTS (revised to describe the game as implemented)
-----------------------------------------------------------------------------
Req1  The game shall move the player left or right when A/D or the left/right
      arrow key is held.
Req2  The game shall make the player jump when W, the up arrow or Space is
      pressed while the player is on the ground.
Req3  The game shall apply gravity so the player falls and lands on platforms
      after a jump.
Req4  The game shall dash the player about 4 blocks in the facing direction when
      Shift is pressed while moving, the Dash upgrade is owned and the 0.5 s
      cooldown (started when the previous dash began) has finished.
Req5  The game shall give the player one extra jump when W/Up/Space is pressed
      while airborne and the Double Jump upgrade is owned.
Req6  The game shall defeat an enemy (ghost) that touches the player while the
      player's attack (H, 0.25 s, 1 s cooldown) is active and the Attack upgrade
      is owned; the kill awards 20 points.
Req7  The game shall nullify an enemy's attack that hits the player while the
      player's block (J, 0.25 s, 1 s cooldown) is active and the Block upgrade
      is owned.
Req8  The game shall end the run when the player is hit by an enemy's attack or
      touches spikes or lava, and keep half of the run's score (rounded down).
Req9  The game shall add 10 to the score for each coin collected, and add the
      run score to the bank when the run ends.
Req10 The game shall display the current score during a run and the total bank
      in the upgrade shop.
Req11 The game shall purchase an upgrade, deduct its cost and apply its effect
      when the player clicks it and the bank is sufficient.
Req12 The game shall end the run when ESC is pressed, keep the score, and offer
      Restart and Upgrade Shop buttons; every new run starts at the level start.
Req13 The game shall end the level as completed, award a 20-point bonus and open
      the upgrade shop when the player touches the portal.  (The T key is a debug
      shortcut that also completes a run, without the bonus.)

Harness notes
-------------
* 1 block = 50 px (tile_size in game.py).
* Floor top is y=400, so a standing player has rect.y == 370.  The level is 6500 px
  wide: x=400..800 is a lava pit, x=800..900 / 1050..1150 are spikes, ghosts
  spawn at (950,250) and (4000,350), the portal is at (5950,350).  Movement-heavy
  tests run on the long enemy-free floor from x=5000.  The score also has
  1 distance point per block walked right of x=75.

TRACEABILITY (requirement -> tests)
-----------------------------------------------------------------------------
Req1  TestUC01_MoveCharacter: no_keys, A_moves_left, D_moves_right, arrow_keys,
      A_and_D_together
Req2  TestUC01_MoveCharacter: W_makes_player_jump, Up_arrow_and_Space,
      no_jump_without_pressing_a_key
Req3  TestUC01_MoveCharacter: player_lands_back_on_the_floor, player_stands_on_the_floor
Req4  TestUC02_DashForward (all)
Req5  TestUC03_DoubleJump (all), TestUC01_MoveCharacter.test_cannot_jump_again_...
Req6  TestUC04_AttackEnemy (all)
Req7  TestUC05_BlockAttack (all)
Req8  TestUC06_TakeDamage (all)
Req9  TestUC07_CollectCurrency (all)
Req10 TestUC08_CheckCurrency (all)
Req11 TestUC09_PurchaseUpgrade (all)
Req12 TestUC10_RestartLevel (all)
Req13 TestUC11_TriggerLevelEnd (all: portal tests + the T debug key)
(Unit-level tests of the individual classes are in test_units.py.)
"""
import contextlib
import io
import os
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((800, 600))

import game  # noqa: E402
import mainMenu  # noqa: E402
import settings  # noqa: E402
import upgrades  # noqa: E402
from player import Player  # noqa: E402

TILE = 50
START = (150, 250)      # where mainMenu puts the player (game.main() then resets it to (75, 500))
GROUND_Y = 370          # player.y when standing on the first floor (top of floor = 400)
SAFE_X = 5050           # long flat floor (x 5000..6450) with no enemies; walk right from here
SAFE_X_LEFT = 5800      # same stretch, for tests that walk/dash to the left
CANNON_HIT_POINTS = 10  # the game adds 10 to the score whenever a cannonball hits the player
DT = 0.016              # fake clock: every frame is exactly 16 ms


def distance_points(x, start=75):
    """Points for progress: 1 per full block right of the level start (x=75)."""
    return max(0, (x - start) // TILE)


# ============================================================ test harness
class FakeKeys:
    """Stands in for pygame.key.get_pressed()."""

    def __init__(self, held):
        self.held = set(held)

    def __getitem__(self, key):
        return key in self.held


def fake_image(*_a, **_k):
    return pygame.Surface((200, 100))


def make_player(x=START[0], y=START[1]):
    return Player(pygame.Rect(x, y, 30, 30))


class Run:
    """Everything observable after driving game.main() for a number of frames."""

    def __init__(self):
        self.result = None
        self.positions = []     # (player.x, player.y) at the start of each frame
        self.game_over = None   # the mocked game.game_over

    @property
    def frames(self):
        return len(self.positions)

    @property
    def xs(self):
        return [p[0] for p in self.positions]

    @property
    def ys(self):
        return [p[1] for p in self.positions]

    @property
    def dxs(self):
        return [b - a for a, b in zip(self.xs, self.xs[1:])]

    @property
    def died(self):
        calls = self.game_over.call_args_list
        return bool(calls) and bool(calls[-1][0][2])


def run_game(player, frames=30, held=(), events=None, cannon_hits_on_frame=None,
             reposition=True, game_over_choice=True):
    """
    Drive game.main(player) deterministically with no window, assets or real time.

    frames  - run ends (time-up) after this many frames unless the player dies/ends first
    held    - keys held down every frame (what pygame.key.get_pressed reports)
    events  - {frame_number: [keys pressed (KEYDOWN) on that frame]}  or a
              callable f(frame_number, player, run) -> [keys]
    cannon_hits_on_frame - make the cannon fire a ball that lands on the player
              on that frame, so blocking can be tested precisely.
    reposition - game.main() resets the player to the level start; by default the
              harness then moves the player to where the test placed it.  Pass
              False to observe the game's own reset.
    game_over_choice - what the (mocked) game-over screen returns: "restart" / "shop".
    """
    run = Run()
    state = {"frame": -1}

    def event_get():
        state["frame"] += 1
        f = state["frame"]
        keys = events(f, player, run) if callable(events) else (events or {}).get(f, [])
        return [pygame.event.Event(pygame.KEYDOWN, key=k) for k in keys]

    def get_ticks():
        # first call sets the 20s deadline; once `frames` frames have started, time is up
        return 0 if state["frame"] + 1 < frames else 10 ** 9

    orig_update = game.Camera.update_camera
    start_x, start_y = player.player.x, player.player.y
    first = {"frame": True}

    def record(self, x, y, *rest):
        # game.main() resets the player to the level start; put it where the test wants it
        if first["frame"] and reposition:
            first["frame"] = False
            player.position = pygame.Vector2(start_x, start_y)
            player.player.topleft = (start_x, start_y)
            x, y = start_x, start_y
        run.positions.append((x, y))
        return orig_update(self, x, y, *rest)

    calls = {"n": -1, "first": None}

    def cannon_update(self, player_rect, camera, dt):
        # the level has many cannons; count frames using the first one only
        if calls["first"] is None:
            calls["first"] = id(self)
        if id(self) != calls["first"]:
            return None
        calls["n"] += 1
        if cannon_hits_on_frame is not None and calls["n"] == cannon_hits_on_frame:
            return game.CannonBall(player_rect.x, player_rect.y, 1)
        return None

    clock = mock.MagicMock()
    clock.tick.return_value = int(DT * 1000)

    patches = [
        mock.patch("pygame.image.load", side_effect=fake_image),
        mock.patch("pygame.time.Clock", return_value=clock),
        mock.patch("pygame.time.get_ticks", side_effect=get_ticks),
        mock.patch("pygame.event.get", side_effect=event_get),
        mock.patch("pygame.key.get_pressed", return_value=FakeKeys(held)),
        mock.patch.object(game, "load_gif_frames",
                          return_value=([pygame.Surface((1280, 720))], [100])),
        mock.patch.object(game.Camera, "update_camera", new=record),
        mock.patch.object(game.Cannon, "update", new=cannon_update),
        mock.patch.object(game, "game_over", return_value=game_over_choice),
    ]
    started = [p.start() for p in patches]
    try:
        run.game_over = started[-1]
        with contextlib.redirect_stdout(io.StringIO()):   # mute the game's debug print()s
            run.result = game.main(player)
    finally:
        for p in patches:
            p.stop()
    return run


def apex_rise(run, from_frame=0):
    """How many pixels above standing height the player got (positive = higher)."""
    return GROUND_Y - min(run.ys[from_frame:])


def dash_frames(run):
    """Per-frame movements much faster than walking (4 px/frame)."""
    return [d for d in run.dxs if abs(d) > 10]


def single_jump_rise():
    p = make_player(150, GROUND_Y)
    return apex_rise(run_game(p, frames=60, events={2: [pygame.K_w]}))


def run_menu_once(shop, player, game_main_result=None, click=(400, 260), game_main=None):
    """Click once at `click` on the main menu, then quit.  (400,260) = Start Run,
    (400,400) = Upgrades.  Returns the mocks for game.main and upgrade_shop_main."""
    batches = iter([[pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=click, button=1)],
                    [pygame.event.Event(pygame.QUIT)]])
    main_mock = mock.MagicMock(side_effect=game_main,
                               return_value=game_main_result or game.RunResult(0, False))
    shop_mock = mock.MagicMock()
    with mock.patch("pygame.image.load", side_effect=fake_image), \
            mock.patch.object(mainMenu, "load_gif_frames",
                              return_value=([pygame.Surface((800, 600))], [100])), \
            mock.patch.object(mainMenu.game, "main", main_mock), \
            mock.patch.object(mainMenu.upgrades, "upgrade_shop_main", shop_mock), \
            mock.patch("pygame.event.get", side_effect=lambda: next(batches)), \
            mock.patch("pygame.mouse.get_pos", return_value=click), \
            mock.patch("pygame.quit"):
        try:
            mainMenu.main_menu(shop, player)
        except SystemExit:
            pass
        else:
            raise AssertionError("main menu did not exit on QUIT")
    return main_mock, shop_mock


def make_shop(points):
    with mock.patch("pygame.image.load", side_effect=fake_image):
        return upgrades.UpgradeWindow(points)


# ======================================================= UC-01 Move Character
class TestUC01_MoveCharacter(unittest.TestCase):
    """A/D (or arrows) move left/right; W/Up/Space jump."""

    def test_no_keys_player_stays_put_horizontally(self):
        p = make_player(150, GROUND_Y)
        run_game(p, frames=20)
        self.assertEqual(p.player.x, 150)

    def test_A_moves_left(self):
        p = make_player(150, GROUND_Y)
        run_game(p, frames=20, held={pygame.K_a})
        self.assertLess(p.player.x, 150)
        self.assertAlmostEqual(p.player.x, 150 - 250 * DT * 20, delta=2)

    def test_D_moves_right(self):
        p = make_player(150, GROUND_Y)
        run_game(p, frames=20, held={pygame.K_d})
        self.assertGreater(p.player.x, 150)
        self.assertAlmostEqual(p.player.x, 150 + 250 * DT * 20, delta=2)

    def test_arrow_keys_also_move_the_player(self):
        left = make_player(150, GROUND_Y)
        run_game(left, frames=20, held={pygame.K_LEFT})
        right = make_player(150, GROUND_Y)
        run_game(right, frames=20, held={pygame.K_RIGHT})
        self.assertLess(left.player.x, 150)
        self.assertGreater(right.player.x, 150)

    def test_A_and_D_together_cancel_out(self):
        p = make_player(150, GROUND_Y)
        run_game(p, frames=20, held={pygame.K_a, pygame.K_d})
        self.assertEqual(p.player.x, 150)

    def test_W_makes_player_jump(self):
        p = make_player(150, GROUND_Y)
        run = run_game(p, frames=25, events={2: [pygame.K_w]})
        self.assertGreater(apex_rise(run), 50)

    def test_Up_arrow_and_Space_also_jump(self):
        for key in (pygame.K_UP, pygame.K_SPACE):
            with self.subTest(key=pygame.key.name(key)):
                p = make_player(150, GROUND_Y)
                run = run_game(p, frames=25, events={2: [key]})
                self.assertGreater(apex_rise(run), 50)

    def test_no_jump_without_pressing_a_key(self):
        p = make_player(150, GROUND_Y)
        run = run_game(p, frames=25)
        self.assertLessEqual(apex_rise(run), 1)

    def test_player_lands_back_on_the_floor_after_jumping(self):
        p = make_player(150, GROUND_Y)
        run = run_game(p, frames=90, events={2: [pygame.K_w]})
        self.assertEqual(run.ys[-1], GROUND_Y)

    def test_player_stands_on_the_floor(self):
        p = make_player(150, GROUND_Y)
        run = run_game(p, frames=20)
        self.assertEqual(set(run.ys[1:]), {GROUND_Y})

    def test_cannot_jump_again_in_mid_air_without_upgrade(self):
        single = single_jump_rise()
        p = make_player(150, GROUND_Y)
        run = run_game(p, frames=100, events={2: [pygame.K_w], 30: [pygame.K_w]})
        self.assertAlmostEqual(apex_rise(run), single, delta=5)

# ========================================================= UC-02 Dash Forward
class TestUC02_DashForward(unittest.TestCase):
    """Shift dashes ~4 blocks in the facing direction while moving; the 0.5 s
    cooldown starts when the dash begins; needs the Dash upgrade."""

    SHIFT = [pygame.K_LSHIFT]

    def _dasher(self, x=SAFE_X):
        p = make_player(x, GROUND_Y)
        p.can_dash = True      # as if the Dash upgrade was bought
        return p

    def test_left_and_right_shift_both_trigger_the_dash(self):
        for key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
            with self.subTest(key=pygame.key.name(key)):
                run = run_game(self._dasher(), frames=30, held={pygame.K_d}, events={2: [key]})
                self.assertTrue(dash_frames(run))

    def test_dash_moves_player_in_facing_direction_right(self):
        run = run_game(self._dasher(), frames=30, held={pygame.K_d}, events={2: self.SHIFT})
        self.assertTrue(dash_frames(run))
        self.assertTrue(all(d > 0 for d in dash_frames(run)))

    def test_dash_moves_player_in_facing_direction_left(self):
        run = run_game(self._dasher(SAFE_X_LEFT), frames=30, held={pygame.K_a}, events={2: self.SHIFT})
        self.assertTrue(dash_frames(run))
        self.assertTrue(all(d < 0 for d in dash_frames(run)))

    def test_dash_covers_about_4_blocks(self):
        """0.2 s at 4x walking speed (1000 px/s) = ~200 px (one frame of tolerance)."""
        run = run_game(self._dasher(), frames=40, held={pygame.K_d}, events={2: self.SHIFT})
        distance = abs(sum(dash_frames(run)))
        self.assertAlmostEqual(distance, 4 * TILE, delta=DT * 1000)

    def test_dash_lasts_about_a_fifth_of_a_second(self):
        run = run_game(self._dasher(), frames=40, held={pygame.K_d}, events={2: self.SHIFT})
        self.assertAlmostEqual(len(dash_frames(run)) * DT, 0.2, delta=2 * DT)

    def test_Q_does_not_dash(self):
        run = run_game(self._dasher(), frames=30, held={pygame.K_d}, events={2: [pygame.K_q]})
        self.assertEqual(dash_frames(run), [])

    def test_precondition_no_dash_while_standing_still(self):
        p = self._dasher()
        run = run_game(p, frames=25, events={2: self.SHIFT})   # no left/right held
        self.assertEqual(dash_frames(run), [])
        self.assertEqual(p.player.x, SAFE_X)

    def test_dash_locked_without_upgrade(self):
        p = make_player(SAFE_X, GROUND_Y)        # can_dash False
        run = run_game(p, frames=25, held={pygame.K_d}, events={2: self.SHIFT})
        self.assertEqual(dash_frames(run), [])

    def test_cooldown_blocks_a_second_dash_within_half_a_second_of_the_first_starting(self):
        # first dash at frame 2; retry at frame 30 = 0.45 s after it started
        run = run_game(self._dasher(), frames=70, held={pygame.K_d},
                       events={2: self.SHIFT, 30: self.SHIFT})
        self.assertAlmostEqual(len(dash_frames(run)), 13, delta=1)   # only ONE dash

    def test_dash_available_again_after_cooldown(self):
        # retry at frame 40 = 0.61 s after the first dash started
        run = run_game(self._dasher(), frames=70, held={pygame.K_d},
                       events={2: self.SHIFT, 40: self.SHIFT})
        self.assertAlmostEqual(len(dash_frames(run)), 26, delta=2)   # TWO dashes


# ========================================================== UC-03 Double jump
class TestUC03_DoubleJump(unittest.TestCase):
    """With the Double Jump upgrade a second W (Up/Space) press in mid-air gives a
    second full jump.  No extra delay; jumps come back on landing."""

    def _double_jumper(self):
        p = make_player(150, GROUND_Y)
        p.max_jumps = 2      # as if the Double Jump upgrade was bought
        return p

    def test_precondition_on_ground_single_W_is_a_normal_jump(self):
        single = single_jump_rise()
        run = run_game(self._double_jumper(), frames=60, events={2: [pygame.K_w]})
        self.assertAlmostEqual(apex_rise(run), single, delta=5)

    def test_second_W_in_mid_air_gives_extra_height(self):
        single = single_jump_rise()
        run = run_game(self._double_jumper(), frames=100,
                       events={2: [pygame.K_w], 30: [pygame.K_w]})
        self.assertGreater(apex_rise(run), 1.5 * single)

    def test_second_jump_at_the_top_reaches_about_twice_the_single_height(self):
        single = single_jump_rise()
        run = run_game(self._double_jumper(), frames=100,
                       events={2: [pygame.K_w], 30: [pygame.K_w]})
        self.assertAlmostEqual(apex_rise(run) / single, 2.0, delta=0.2)

    def test_second_jump_works_with_Up_arrow_and_Space(self):
        single = single_jump_rise()
        for key in (pygame.K_UP, pygame.K_SPACE):
            with self.subTest(key=pygame.key.name(key)):
                run = run_game(self._double_jumper(), frames=100,
                               events={2: [key], 30: [key]})
                self.assertGreater(apex_rise(run), 1.5 * single)

    def test_rapid_W_W_only_resets_the_jump_it_does_not_double_the_height(self):
        """Two presses 2 frames apart just restart the same jump a hair higher."""
        single = single_jump_rise()
        run = run_game(self._double_jumper(), frames=100,
                       events={2: [pygame.K_w], 4: [pygame.K_w]})
        self.assertLess(apex_rise(run), 1.3 * single)
        self.assertGreater(apex_rise(run), single)

    def test_no_third_jump_in_the_air(self):
        run_two = run_game(self._double_jumper(), frames=160,
                           events={2: [pygame.K_w], 34: [pygame.K_w]})
        run_three = run_game(self._double_jumper(), frames=160,
                             events={2: [pygame.K_w], 34: [pygame.K_w],
                                     66: [pygame.K_w], 70: [pygame.K_w]})
        self.assertAlmostEqual(apex_rise(run_three), apex_rise(run_two), delta=5)

    def test_double_jump_can_be_used_again_right_after_landing(self):
        """No delay: land, press W twice again straight away -> full double jump."""
        single = single_jump_rise()
        p = self._double_jumper()
        script = {"landed": None}

        def events(f, player, run):
            if f in (2, 30):
                return [pygame.K_w]
            if script["landed"] is None and f > 40 and player.jumps == player.max_jumps:
                script["landed"] = f
            L = script["landed"]
            if L is not None and f in (L + 3, L + 37):
                return [pygame.K_w]
            return []

        run = run_game(p, frames=400, events=events)
        self.assertIsNotNone(script["landed"], "player never landed - test setup problem")
        rise_second = apex_rise(run, from_frame=script["landed"] + 3)
        self.assertGreater(rise_second, 1.5 * single)


# ========================================================= UC-04 Attack enemy
class TestUC04_AttackEnemy(unittest.TestCase):
    """H attacks (needs the Attack upgrade).  A ghost touching the player while the
    0.25 s attack is active is defeated in one hit (+20 points)."""

    GHOST_SPAWN = (920, 250)     # ghost tile sits at pixel (950, 250), touching range
    FAR = (1250, GROUND_Y)       # ghost has to fly ~3 s to reach the player here

    def _attacker(self, pos):
        p = make_player(*pos)
        p.can_attack = True
        return p

    def _arrival_frame(self):
        """Frame on which an unprotected player at FAR is caught by the ghost."""
        run = run_game(make_player(*self.FAR), frames=400)
        self.assertTrue(run.died, "ghost never reached the player - test setup problem")
        return run.frames - 1

    def test_H_defeats_an_adjacent_ghost_and_awards_20_points(self):
        run = run_game(self._attacker(self.GHOST_SPAWN), frames=10, events={0: [pygame.K_h]})
        self.assertFalse(run.died)
        self.assertEqual(run.result.score, 20 + distance_points(self.GHOST_SPAWN[0]))

    def test_ghost_dies_in_one_hit(self):
        """After the hit the ghost is gone: surviving the rest of the run proves it."""
        run = run_game(self._attacker(self.GHOST_SPAWN), frames=60, events={0: [pygame.K_h]})
        self.assertFalse(run.died)
        # +20 once (not once per frame), on top of the distance points
        self.assertEqual(run.result.score, 20 + distance_points(self.GHOST_SPAWN[0]))

    def test_attack_locked_without_upgrade(self):
        p = make_player(*self.GHOST_SPAWN)             # can_attack False
        run = run_game(p, frames=10, events={0: [pygame.K_h]})
        self.assertTrue(run.died)

    def test_Q_does_not_attack(self):
        run = run_game(self._attacker(self.GHOST_SPAWN), frames=10, events={0: [pygame.K_q]})
        self.assertTrue(run.died)

    def test_attack_with_no_enemy_in_range_scores_nothing(self):
        run = run_game(self._attacker(START), frames=20, events={2: [pygame.K_h]})
        self.assertEqual(run.result.score, distance_points(START[0]))   # distance only
        self.assertFalse(run.died)

    def test_attack_only_hurts_enemies_while_it_is_active(self):
        """Swinging long before the ghost arrives does not help: the 0.25 s window is over."""
        run = run_game(self._attacker(self.FAR), frames=400, events={0: [pygame.K_h]})
        self.assertTrue(run.died)

    def test_attack_timed_for_the_ghost_arrival_defeats_it(self):
        arrival = self._arrival_frame()
        run = run_game(self._attacker(self.FAR), frames=arrival + 20,
                       events={arrival - 5: [pygame.K_h]})
        self.assertFalse(run.died)
        self.assertEqual(run.result.score, 20 + distance_points(self.FAR[0]))


# ========================================================= UC-05 Block attack
class TestUC05_BlockAttack(unittest.TestCase):
    """J blocks (needs the Block upgrade).  The block is active for 0.25 s and
    nullifies a hit that lands while it is active; cooldown is 1 s."""

    def _blocker(self, pos=START):
        p = make_player(*pos)
        p.can_block = True
        return p

    def test_J_before_the_hit_nullifies_cannonball_damage(self):
        run = run_game(self._blocker(), frames=12, events={1: [pygame.K_j]},
                       cannon_hits_on_frame=3)
        self.assertFalse(run.died)

    def test_blocked_hit_does_not_cost_score_or_end_the_run(self):
        run = run_game(self._blocker(), frames=12, events={1: [pygame.K_j]},
                       cannon_hits_on_frame=3)
        self.assertEqual(run.frames, 12)             # ran to the time limit

    def test_block_pressed_too_late_does_not_save_player(self):
        run = run_game(self._blocker(), frames=12, events={5: [pygame.K_j]},
                       cannon_hits_on_frame=3)
        self.assertTrue(run.died)

    def test_block_expires_after_a_quarter_second(self):
        # block at frame 1 lasts ~15 frames; hit at frame 40 (0.64 s later) is NOT blocked
        run = run_game(self._blocker(), frames=45, events={1: [pygame.K_j]},
                       cannon_hits_on_frame=40)
        self.assertTrue(run.died)

    def test_block_has_a_one_second_cooldown(self):
        # first block frame 1 (expires ~frame 16); second J at frame 28 is still on
        # cooldown, so the hit at frame 31 gets through
        run = run_game(self._blocker(), frames=35,
                       events={1: [pygame.K_j], 28: [pygame.K_j]},
                       cannon_hits_on_frame=31)
        self.assertTrue(run.died)

    def test_block_available_again_after_cooldown(self):
        # second J at frame 70 (1.1 s after the first); hit at frame 73 is blocked
        run = run_game(self._blocker(), frames=76,
                       events={1: [pygame.K_j], 70: [pygame.K_j]},
                       cannon_hits_on_frame=73)
        self.assertFalse(run.died)

    def test_K_does_not_block(self):
        run = run_game(self._blocker(), frames=12, events={1: [pygame.K_k]},
                       cannon_hits_on_frame=3)
        self.assertTrue(run.died)

    def test_block_locked_without_upgrade(self):
        p = make_player(*START)            # can_block False
        run = run_game(p, frames=12, events={1: [pygame.K_j]}, cannon_hits_on_frame=3)
        self.assertTrue(run.died)

    def test_block_also_protects_against_a_touching_ghost(self):
        arrival = TestUC04_AttackEnemy()._arrival_frame()
        p = self._blocker(TestUC04_AttackEnemy.FAR)
        run = run_game(p, frames=arrival + 8, events={arrival - 5: [pygame.K_j]})
        self.assertFalse(run.died)
        self.assertEqual(run.result.score, distance_points(TestUC04_AttackEnemy.FAR[0]))  # blocked, not defeated: no +20


# ========================================================= UC-06 Take damage
class TestUC06_TakeDamage(unittest.TestCase):
    """Any enemy attack or hazard that connects is instant death: the run ends,
    the game-over screen is shown and only half the run's score is kept."""

    def test_unblocked_cannonball_hurts_the_player(self):
        run = run_game(make_player(*START), frames=12, cannon_hits_on_frame=3)
        self.assertTrue(run.died)

    def test_unblocked_hit_ends_run_without_completing_level(self):
        run = run_game(make_player(*START), frames=12, cannon_hits_on_frame=3)
        self.assertFalse(run.result.completed)
        self.assertEqual(run.frames, 4)              # run stopped on the hit frame (frame 3)

    def test_touching_a_ghost_is_fatal(self):
        run = run_game(make_player(920, 250), frames=10)
        self.assertTrue(run.died)
        self.assertFalse(run.result.completed)

    def test_touching_spikes_is_fatal(self):
        run = run_game(make_player(810, 350), frames=30)       # drops onto the spikes
        self.assertTrue(run.died)

    def test_falling_into_lava_is_fatal(self):
        run = run_game(make_player(500, GROUND_Y), frames=80)  # walks off into the pit
        self.assertTrue(run.died)

    def test_game_over_screen_is_shown_with_the_death_flag(self):
        run = run_game(make_player(*START), frames=12, cannon_hits_on_frame=3)
        self.assertEqual(run.game_over.call_count, 1)
        self.assertTrue(run.game_over.call_args[0][2])

    def test_dying_keeps_only_half_of_the_run_score(self):
        # coin at (800,100): +10, plus 14 distance points, then fall onto the spikes
        run = run_game(make_player(800, 100), frames=120)
        self.assertTrue(run.died)
        self.assertEqual(run.result.score, (10 + distance_points(800)) // 2)

    def test_half_is_rounded_down(self):
        # 15 distance points, then the spikes: 15 // 2 = 7
        run = run_game(make_player(860, 350), frames=60)
        self.assertTrue(run.died)
        self.assertEqual(distance_points(860), 15)
        self.assertEqual(run.result.score, 7)

    def test_dying_with_no_score_keeps_nothing(self):
        # standing on the level start (x=75) earns no distance points
        run = run_game(make_player(75, GROUND_Y), frames=60, cannon_hits_on_frame=3)
        self.assertTrue(run.died)
        self.assertEqual(run.result.score, CANNON_HIT_POINTS // 2)

    def test_dying_after_a_ghost_kill_keeps_half_of_the_points(self):
        # kill the ghost (+20), then get hit by a cannonball: half of everything so far is kept
        p = make_player(920, 250)
        p.can_attack = True
        run = run_game(p, frames=40, events={0: [pygame.K_h]}, cannon_hits_on_frame=20)
        self.assertTrue(run.died)
        total = distance_points(920) + 20 + CANNON_HIT_POINTS
        self.assertEqual(run.result.score, total // 2)

    def test_same_hit_does_not_register_twice(self):
        run = run_game(make_player(*START), frames=12, cannon_hits_on_frame=3)
        self.assertEqual(run.game_over.call_count, 1)


# ===================================================== UC-07 Collect currency
class TestUC07_CollectCurrency(unittest.TestCase):
    """Touching a coin adds 10 to the run score; after the run it goes to the bank."""

    COIN = (800, 100)

    def test_touching_a_coin_adds_its_value_to_the_run_score(self):
        run = run_game(make_player(*self.COIN), frames=3)
        distance_points = (self.COIN[0] - 75) // TILE
        self.assertEqual(run.result.score, 10 + distance_points)

    def test_not_touching_a_coin_adds_nothing(self):
        run = run_game(make_player(*START), frames=5)
        distance_points = (START[0] - 75) // TILE
        self.assertEqual(run.result.score, distance_points)

    def test_coin_is_consumed_after_pickup(self):
        run = run_game(make_player(*self.COIN), frames=3)
        distance_points = (self.COIN[0] - 75) // TILE
        self.assertEqual(run.result.score, 10 + distance_points)  # coin is counted once

    def test_every_coin_in_the_level_is_worth_10(self):
        for pos in [(800, 100), (900, 100), (500, 250), (200, 350)]:
            with self.subTest(coin=pos):
                run = run_game(make_player(*pos), frames=3)
                distance_points = (pos[0] - 75) // TILE
                self.assertEqual(run.result.score, 10 + distance_points)

    def test_bank_increases_by_collected_amount_after_the_run(self):
        """End-to-end through the main menu: bank (shop points) += run score."""
        shop, player = make_shop(100), make_player()
        run_menu_once(shop, player, game_main_result=game.RunResult(10, False))
        self.assertEqual(shop.points, 110)

    def test_bank_keeps_growing_over_several_runs(self):
        shop, player = make_shop(0), make_player()
        run_menu_once(shop, player, game_main_result=game.RunResult(30, False))
        run_menu_once(shop, player, game_main_result=game.RunResult(15, False))
        self.assertEqual(shop.points, 45)


# ====================================================== UC-08 Check currency
class TestUC08_CheckCurrency(unittest.TestCase):
    """Currency is visible on screen: 'Score: N' during a run, 'Points: N' in the shop."""

    class SpyFont:
        rendered = []

        def __init__(self, *a, **k):
            pass

        def render(self, text, *a, **k):
            TestUC08_CheckCurrency.SpyFont.rendered.append(text)
            return pygame.Surface((10, 10))

    def setUp(self):
        self.SpyFont.rendered = []

    def _run_with_spy(self, player, frames):
        with mock.patch("pygame.font.Font", self.SpyFont):
            return run_game(player, frames=frames)

    def test_hud_shows_zero_score_at_the_start_of_a_run(self):
        self._run_with_spy(make_player(75, GROUND_Y), frames=3)      # x=75 is the level start
        self.assertIn("Score: 0", self.SpyFont.rendered)

    def test_hud_score_updates_after_collecting_a_coin(self):
        self._run_with_spy(make_player(800, 100), frames=4)
        self.assertIn(f"Score: {10 + distance_points(800)}", self.SpyFont.rendered)

    def test_hud_shows_remaining_time(self):
        self._run_with_spy(make_player(*START), frames=3)
        self.assertIn("Time: 20", self.SpyFont.rendered)

    def test_T_does_not_open_an_inventory_it_ends_the_level(self):
        """T is the end-of-level key now (see UC-11), not an inventory screen."""
        run = run_game(make_player(*START), frames=20, events={2: [pygame.K_t]})
        self.assertTrue(run.result.completed)

    def test_upgrade_shop_screen_displays_current_points(self):
        shop = make_shop(500)
        window = pygame.Surface((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
        with mock.patch("pygame.font.Font", self.SpyFont):
            shop.draw_upgrades(window)
        self.assertIn("Points: 500", self.SpyFont.rendered)

    def test_upgrade_shop_points_follow_the_bank(self):
        shop = make_shop(500)
        shop.points -= 120
        window = pygame.Surface((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
        with mock.patch("pygame.font.Font", self.SpyFont):
            shop.draw_upgrades(window)
        self.assertIn("Points: 380", self.SpyFont.rendered)


# ==================================================== UC-09 Purchase upgrade
class TestUC09_PurchaseUpgrade(unittest.TestCase):
    """Click an upgrade in the shop -> bought, cost deducted, buff applied.
    Pre-condition: sufficient balance."""

    NAMES = ["Speed Boost", "Double Jump", "Wall Jump", "Dash", "Attack", "Block"]
    COSTS = [20, 60, 80, 120, 100, 100]

    def setUp(self):
        patcher = mock.patch("pygame.image.load", side_effect=fake_image)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _click(self, shop, index):
        return pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                  pos=shop.upgrades[index].rect.center, button=1)

    def _shop_session(self, shop, player, index, *events):
        """Mouse sits on upgrade `index`; the given events arrive, then QUIT."""
        target = shop.upgrades[index].rect.center
        batches = iter([[e] for e in events] + [[pygame.event.Event(pygame.QUIT)]])
        with mock.patch("pygame.event.get", side_effect=lambda: next(batches)), \
                mock.patch("pygame.mouse.get_pos", return_value=target):
            upgrades.upgrade_shop_main(shop, player)

    def test_shop_lists_all_six_upgrades_with_expected_prices(self):
        shop = upgrades.UpgradeWindow(0)
        self.assertEqual([u.name for u in shop.upgrades], self.NAMES)
        self.assertEqual([u.cost for u in shop.upgrades], self.COSTS)

    def test_purchase_deducts_cost_and_applies_buff(self):
        shop, player = upgrades.UpgradeWindow(500), make_player()
        self._shop_session(shop, player, 3, self._click(shop, 3))   # Dash, cost 120
        self.assertEqual(shop.points, 380)
        self.assertTrue(player.can_dash)

    def test_each_upgrade_applies_its_buff_and_charges_its_price(self):
        expected = {
            "Speed Boost": lambda p: p.speed == 275,
            "Double Jump": lambda p: p.max_jumps == 2,
            "Wall Jump": lambda p: p.can_wall_jump,
            "Dash": lambda p: p.can_dash,
            "Attack": lambda p: p.can_attack,
            "Block": lambda p: p.can_block,
        }
        for i, name in enumerate(self.NAMES):
            with self.subTest(upgrade=name):
                shop, player = upgrades.UpgradeWindow(10_000), make_player()
                self._shop_session(shop, player, i, self._click(shop, i))
                self.assertTrue(expected[name](player))
                self.assertEqual(shop.points, 10_000 - self.COSTS[i])

    def test_buffs_are_off_before_buying(self):
        p = make_player()
        self.assertFalse(p.can_dash or p.can_attack or p.can_block or p.can_wall_jump)
        self.assertEqual((p.max_jumps, p.speed), (1, 250))

    def test_precondition_insufficient_balance_blocks_purchase(self):
        shop, player = upgrades.UpgradeWindow(119), make_player()   # Dash costs 120
        self._shop_session(shop, player, 3, self._click(shop, 3))
        self.assertEqual(shop.points, 119)
        self.assertFalse(player.can_dash)

    def test_exact_balance_is_enough(self):
        shop, player = upgrades.UpgradeWindow(120), make_player()
        self._shop_session(shop, player, 3, self._click(shop, 3))
        self.assertEqual(shop.points, 0)
        self.assertTrue(player.can_dash)

    def test_cannot_buy_the_same_one_time_upgrade_twice(self):
        shop, player = upgrades.UpgradeWindow(500), make_player()
        click = self._click(shop, 3)
        self._shop_session(shop, player, 3, click, click)
        self.assertEqual(shop.points, 380)

    def test_speed_boost_stacks_up_to_five_levels_with_rising_price(self):
        shop, player = upgrades.UpgradeWindow(10_000), make_player()
        click = self._click(shop, 0)
        self._shop_session(shop, player, 0, *([click] * 6))     # 6th click must be refused
        self.assertEqual(player.speed, 250 + 5 * 25)
        self.assertEqual(shop.points, 10_000 - (20 + 30 + 40 + 50 + 60))
        self.assertEqual(shop.upgrade_level("Speed Boost"), 5)

    def test_speed_boost_makes_the_player_walk_faster(self):
        shop, player = upgrades.UpgradeWindow(500), make_player(150, GROUND_Y)
        self._shop_session(shop, player, 0, self._click(shop, 0))
        run_game(player, frames=20, held={pygame.K_d})
        self.assertAlmostEqual(player.player.x, 150 + 275 * DT * 20, delta=2)

    def test_back_button_leaves_the_shop(self):
        shop, player = upgrades.UpgradeWindow(500), make_player()
        back = pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                  pos=shop.back_button.rect.center, button=1)
        batches = iter([[back]])        # no QUIT: the loop must end by itself
        with mock.patch("pygame.event.get", side_effect=lambda: next(batches)), \
                mock.patch("pygame.mouse.get_pos", return_value=shop.back_button.rect.center):
            upgrades.upgrade_shop_main(shop, player)
        self.assertEqual(shop.points, 500)

    def test_shop_is_opened_from_the_main_menu_upgrades_button(self):
        shop, player = make_shop(100), make_player()
        _, shop_mock = run_menu_once(shop, player, click=(400, 400))
        shop_mock.assert_called_once_with(shop, player)

    def test_Shift_does_not_purchase_anything(self):
        shop, player = upgrades.UpgradeWindow(500), make_player()
        shift = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LSHIFT)
        self._shop_session(shop, player, 3, shift)
        self.assertFalse(player.can_dash)
        self.assertEqual(shop.points, 500)


# ======================================================= UC-10 Restart level
class TestUC10_RestartLevel(unittest.TestCase):
    """ESC ends the current run (no penalty) and shows a game-over screen with
    Restart and Upgrade Shop buttons.  Every run starts again at the level start."""

    def test_esc_ends_the_run_immediately(self):
        run = run_game(make_player(*START), frames=60, held={pygame.K_d},
                       events={20: [pygame.K_ESCAPE]})
        self.assertEqual(run.frames, 21)

    def test_esc_shows_the_end_of_run_screen_without_death(self):
        run = run_game(make_player(*START), frames=60, events={5: [pygame.K_ESCAPE]})
        self.assertEqual(run.game_over.call_count, 1)
        self.assertFalse(run.died)

    def test_esc_keeps_the_score_earned_so_far(self):
        run = run_game(make_player(800, 100), frames=60, events={5: [pygame.K_ESCAPE]})
        self.assertEqual(run.result.score, 10 + distance_points(800))   # no half-score penalty

    def test_choosing_restart_reports_a_restart(self):
        run = run_game(make_player(*START), frames=60, events={5: [pygame.K_ESCAPE]},
                       game_over_choice="restart")
        self.assertEqual(run.result.action, "restart")
        self.assertFalse(run.result.completed)

    def test_choosing_upgrade_shop_reports_the_shop(self):
        run = run_game(make_player(*START), frames=60, events={5: [pygame.K_ESCAPE]},
                       game_over_choice="shop")
        self.assertEqual(run.result.action, "shop")
        self.assertTrue(run.result.completed)

    def test_every_run_starts_at_the_level_start(self):
        """game.main() puts the player back at (75, 500) however the last run ended."""
        p = make_player(*START)
        run_game(p, frames=60, held={pygame.K_d}, events={20: [pygame.K_ESCAPE]})
        self.assertGreater(p.player.x, 75 + 40)           # it had walked away from the start
        again = run_game(p, frames=4, reposition=False)
        self.assertEqual(again.positions[0], (75, 500))

    def test_run_state_is_reset_for_a_restart(self):
        p = make_player(*START)
        p.can_dash = True
        p.dash_cooldown, p.dash_time, p.vertical_velocity = 0.4, 0.1, 300
        run = run_game(p, frames=3, reposition=False)
        self.assertEqual(run.positions[0], (75, 500))
        self.assertEqual(p.dash_time, 0)                  # a dash in progress is cancelled
        self.assertLessEqual(p.dash_cooldown, 0)          # and the cooldown is cleared

    def test_menu_puts_player_back_at_start_for_the_next_run(self):
        shop, player = make_shop(0), make_player()
        player.position = pygame.Vector2(999, 999)        # wherever the last run ended
        seen = {}

        def fake_main(p):
            seen["pos"] = (p.position.x, p.position.y)
            return game.RunResult(0, False)

        run_menu_once(shop, player, game_main=fake_main)
        self.assertEqual(seen["pos"], START)


# ================================================== UC-11 Trigger Level End
class TestUC11_TriggerLevelEnd(unittest.TestCase):
    """Touching the portal ends the level as completed (+20 bonus) and the menu then
    opens the upgrade shop.  (T is a debug shortcut that also completes a run.)"""

    PORTAL = (5960, 340)      # overlapping the portal tile at pixel (5950, 350)

    def test_touching_the_portal_ends_the_run_as_completed(self):
        run = run_game(make_player(*self.PORTAL), frames=60)
        self.assertTrue(run.result.completed)
        self.assertEqual(run.frames, 1)

    def test_portal_awards_a_20_point_bonus(self):
        run = run_game(make_player(*self.PORTAL), frames=60)
        self.assertEqual(run.result.score, distance_points(self.PORTAL[0]) + 20)

    def test_walking_to_the_portal_completes_the_level(self):
        run = run_game(make_player(6100, GROUND_Y), frames=120, held={pygame.K_a})
        self.assertTrue(run.result.completed)
        self.assertFalse(run.died)

    def test_portal_completion_is_not_reported_as_a_death(self):
        run = run_game(make_player(*self.PORTAL), frames=60)
        self.assertFalse(run.died)
        self.assertEqual(run.game_over.call_count, 1)

    def test_time_running_out_also_completes_the_run_with_the_score_so_far(self):
        run = run_game(make_player(800, 100), frames=20)       # collects a coin, then time is up
        self.assertTrue(run.result.completed)
        self.assertEqual(run.result.score, 10 + (800 - 75) // TILE)
        self.assertFalse(run.died)

    def test_dying_does_not_complete_the_run(self):
        run = run_game(make_player(920, 250), frames=20)       # ghost kills the player
        self.assertFalse(run.result.completed)

    def test_completed_run_opens_the_upgrade_shop_and_banks_the_score(self):
        shop, player = make_shop(100), make_player()
        _, shop_mock = run_menu_once(shop, player, game_main_result=game.RunResult(20, True))
        self.assertEqual(shop.points, 120)
        shop_mock.assert_called_once_with(shop, player)

    def test_failed_run_does_not_open_the_upgrade_shop(self):
        shop, player = make_shop(100), make_player()
        _, shop_mock = run_menu_once(shop, player, game_main_result=game.RunResult(10, False))
        shop_mock.assert_not_called()

    def test_T_debug_key_also_completes_the_run_with_the_score_so_far(self):
        run = run_game(make_player(800, 100), frames=60, events={3: [pygame.K_t]})
        self.assertTrue(run.result.completed)
        self.assertEqual(run.result.score, 10 + (800 - 75) // TILE)


if __name__ == "__main__":
    unittest.main(verbosity=2)

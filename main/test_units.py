"""
Unit tests for NEOPTIMIZER: each class is tested in isolation, without running
the game loop.  (Requirement-level tests that drive game.main() are in
test_requirements.py.)

Run next to the game files:

    python -m unittest test_units -v

TEST INDEX (class under test -> test class)
-----------------------------------------------------------------------------
player.Player ............ TestPlayer
game.Ghost ............... TestGhost
game.Cannon .............. TestCannon
game.CannonBall .......... TestCannonBall
game.Camera .............. TestCamera
game.RunResult ........... TestRunResult
game.game_over ........... TestGameOverScreen
button.Button ............ TestButton
upgrades.Upgrade ......... TestUpgrade
upgrades.UpgradeWindow ... TestUpgradeWindow
upgrades.load_gif_frames . TestUpgradesGifLoader
mainMenu.load_gif_frames . TestMainMenuHelpers
"""
import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((800, 600))

import button  # noqa: E402
import game  # noqa: E402
import mainMenu  # noqa: E402
import settings  # noqa: E402
import upgrades  # noqa: E402
from player import Player  # noqa: E402


class FakeKeys:
    def __init__(self, held):
        self.held = set(held)

    def __getitem__(self, key):
        return key in self.held


def fake_image(*_a, **_k):
    return pygame.Surface((200, 100))


def make_player(x=100, y=100):
    return Player(pygame.Rect(x, y, 30, 30))


# =================================================================== Player
class TestPlayer(unittest.TestCase):
    def test_defaults(self):
        p = make_player()
        self.assertEqual((p.speed, p.jump_speed, p.gravity, p.max_fall_speed),
                         (250, 550, 1200, 800))
        self.assertEqual(p.max_jumps, 1)
        self.assertFalse(p.can_dash or p.can_attack or p.can_block or p.can_wall_jump)
        self.assertEqual(p.dash_speed, 4 * p.speed)

    def test_position_starts_at_rect_topleft(self):
        p = make_player(40, 60)
        self.assertEqual((p.position.x, p.position.y), (40, 60))

    def test_jump_sets_upward_velocity_and_uses_a_jump(self):
        p = make_player()
        p.jumps = 2
        p.jump()
        self.assertEqual(p.vertical_velocity, -550)
        self.assertEqual(p.jumps, 1)

    def test_direction_reads_wasd_and_arrows(self):
        cases = [({pygame.K_d}, 1), ({pygame.K_RIGHT}, 1), ({pygame.K_a}, -1),
                 ({pygame.K_LEFT}, -1), ({pygame.K_a, pygame.K_d}, 0), (set(), 0)]
        for held, expected in cases:
            with self.subTest(held=held):
                p = make_player()
                with mock.patch("pygame.key.get_pressed", return_value=FakeKeys(held)):
                    p.direction()
                self.assertEqual(p.direction_x, expected)

    def test_gravity_accelerates_the_player_downward(self):
        p = make_player()
        p.apply_gravity(0.1)
        self.assertAlmostEqual(p.vertical_velocity, 120)
        self.assertGreater(p.player.y, 100)

    def test_fall_speed_is_capped(self):
        p = make_player()
        p.vertical_velocity = 5000
        p.apply_gravity(0.016)
        self.assertEqual(p.vertical_velocity, 800)

    def test_dash_moves_by_dash_speed_and_spends_dash_time(self):
        p = make_player(200, 100)
        p.dash_time = 0.2
        p.vertical_velocity = 300
        p.dash(1, 0.01)
        self.assertAlmostEqual(p.position.x, 210)
        self.assertAlmostEqual(p.dash_time, 0.19)
        self.assertEqual(p.vertical_velocity, 0)          # dash is level

    def test_dash_left_moves_left(self):
        p = make_player(200, 100)
        p.dash_time = 0.2
        p.dash(-1, 0.01)
        self.assertAlmostEqual(p.position.x, 190)

    def test_landing_on_a_platform_snaps_to_its_top_and_restores_jumps(self):
        p = make_player(100, 380)
        p.max_jumps, p.jumps = 2, 0
        p.vertical_velocity = 200
        p.vertical_collision([pygame.Rect(0, 400, 400, 50)])
        self.assertEqual(p.player.bottom, 400)
        self.assertEqual(p.jumps, 2)
        self.assertEqual(p.vertical_velocity, 0)

    def test_hitting_a_ceiling_stops_the_rise(self):
        p = make_player(100, 440)
        p.vertical_velocity = -300
        p.vertical_collision([pygame.Rect(0, 400, 400, 50)])
        self.assertEqual(p.player.top, 450)
        self.assertEqual(p.vertical_velocity, 0)

    def test_no_platform_overlap_changes_nothing(self):
        p = make_player(100, 100)
        p.vertical_velocity = 50
        p.vertical_collision([pygame.Rect(0, 400, 400, 50)])
        self.assertEqual((p.player.y, p.vertical_velocity), (100, 50))

    def test_walking_right_into_a_wall_stops_at_its_left_edge(self):
        p = make_player(190, 100)
        p.direction_x = 1
        p.horizontal_collision([pygame.Rect(200, 90, 50, 100)])
        self.assertEqual(p.player.right, 200)
        self.assertEqual(p.position.x, 170)

    def test_walking_left_into_a_wall_stops_at_its_right_edge(self):
        p = make_player(240, 100)
        p.direction_x = -1
        p.horizontal_collision([pygame.Rect(200, 90, 50, 100)])
        self.assertEqual(p.player.left, 250)

    def test_wall_jump_upgrade_slows_the_fall_and_restores_jumps(self):
        p = make_player(190, 100)
        p.direction_x, p.can_wall_jump = 1, True
        p.max_jumps, p.jumps, p.vertical_velocity = 2, 0, 700
        p.horizontal_collision([pygame.Rect(200, 90, 50, 100)])
        self.assertEqual(p.vertical_velocity, 200)        # max_fall_speed / 4
        self.assertEqual(p.jumps, 2)

    def test_wall_contact_without_the_upgrade_does_not_restore_jumps(self):
        p = make_player(190, 100)
        p.direction_x = 1
        p.max_jumps, p.jumps, p.vertical_velocity = 2, 0, 700
        p.horizontal_collision([pygame.Rect(200, 90, 50, 100)])
        self.assertEqual((p.vertical_velocity, p.jumps), (700, 0))


# ==================================================================== Ghost
class TestGhost(unittest.TestCase):
    def setUp(self):
        self.camera = game.Camera()          # camera at (0, 0): screen = 800 x 600

    def test_ghost_off_screen_stays_asleep(self):
        g = game.Ghost(pygame.Rect(5000, 5000, 50, 50))
        g.update(pygame.Rect(0, 0, 30, 30), self.camera, 0.5)
        self.assertFalse(g.active)
        self.assertEqual(g.rect.topleft, (5000, 5000))

    def test_ghost_on_screen_wakes_up(self):
        g = game.Ghost(pygame.Rect(300, 300, 50, 50))
        g.update(pygame.Rect(0, 0, 30, 30), self.camera, 0.016)
        self.assertTrue(g.active)

    def test_active_ghost_moves_toward_the_player_at_100_px_per_second(self):
        g = game.Ghost(pygame.Rect(300, 300, 50, 50))
        player = pygame.Rect(100, 300, 50, 50)           # straight to the left
        g.update(player, self.camera, 0.5)
        self.assertEqual(g.rect.x, 250)                  # 100 px/s * 0.5 s
        self.assertEqual(g.rect.y, 300)

    def test_ghost_on_top_of_the_player_does_not_move(self):
        g = game.Ghost(pygame.Rect(300, 300, 50, 50))
        g.update(pygame.Rect(300, 300, 50, 50), self.camera, 0.5)
        self.assertEqual(g.rect.topleft, (300, 300))


# =================================================================== Cannon
class TestCannon(unittest.TestCase):
    def setUp(self):
        self.camera = game.Camera()

    def test_cannon_off_screen_does_not_fire(self):
        c = game.Cannon(pygame.Rect(5000, 300, 50, 50))
        self.assertIsNone(c.update(pygame.Rect(0, 0, 30, 30), self.camera, 0.016))

    def test_on_screen_cannon_fires_toward_the_player(self):
        c = game.Cannon(pygame.Rect(400, 300, 50, 50))
        right = c.update(pygame.Rect(700, 300, 30, 30), self.camera, 0.016)
        self.assertEqual(right.direction, 1)
        self.assertEqual(right.rect.x, 450)              # spawns at the cannon's right edge
        c2 = game.Cannon(pygame.Rect(400, 300, 50, 50))
        left = c2.update(pygame.Rect(10, 300, 30, 30), self.camera, 0.016)
        self.assertEqual(left.direction, -1)
        self.assertEqual(left.rect.x, 400 - game.CannonBall.SIZE)

    def test_cannon_waits_1_5_seconds_between_shots(self):
        c = game.Cannon(pygame.Rect(400, 300, 50, 50))
        player = pygame.Rect(10, 300, 30, 30)
        self.assertIsNotNone(c.update(player, self.camera, 0.016))
        self.assertIsNone(c.update(player, self.camera, 1.0))
        self.assertIsNotNone(c.update(player, self.camera, 0.6))


# ============================================================== CannonBall
class TestCannonBall(unittest.TestCase):
    def test_moves_at_300_px_per_second_in_its_direction(self):
        right = game.CannonBall(100, 100, 1)
        right.update(0.1)
        self.assertEqual(right.rect.x, 130)
        left = game.CannonBall(100, 100, -1)
        left.update(0.1)
        self.assertEqual(left.rect.x, 70)

    def test_size_is_25_by_25(self):
        b = game.CannonBall(0, 0, 1)
        self.assertEqual(b.rect.size, (25, 25))


# ==================================================== Camera and RunResult
class TestCamera(unittest.TestCase):
    def test_camera_centres_on_the_player(self):
        c = game.Camera()
        c.update_camera(1000, 700)
        self.assertEqual((c.camera_x, c.camera_y), (600, 400))

    def test_camera_stops_at_the_left_and_top_edges_of_the_level(self):
        c = game.Camera()
        c.update_camera(100, 100, 5500, 700)
        self.assertEqual((c.camera_x, c.camera_y), (0, 0))

    def test_camera_stops_at_the_right_and_bottom_edges_of_the_level(self):
        c = game.Camera()
        c.update_camera(9000, 900, 5500, 700)
        self.assertEqual((c.camera_x, c.camera_y), (5500 - 800, 700 - 600))

    def test_camera_follows_the_player_inside_the_level(self):
        c = game.Camera()
        c.update_camera(2000, 400, 5500, 700)
        self.assertEqual((c.camera_x, c.camera_y), (1600, 100))

    def test_level_smaller_than_the_window_pins_the_camera_at_zero(self):
        c = game.Camera()
        c.update_camera(500, 500, 400, 300)
        self.assertEqual((c.camera_x, c.camera_y), (0, 0))


class TestRunResult(unittest.TestCase):
    def test_stores_score_and_completed_flag(self):
        r = game.RunResult(30, True)
        self.assertEqual((r.score, r.completed), (30, True))

    def test_action_defaults_to_menu_and_can_be_set(self):
        self.assertEqual(game.RunResult(0, False).action, "menu")
        self.assertEqual(game.RunResult(0, False, action="restart").action, "restart")


class TestDistancePoints(unittest.TestCase):
    def test_awards_one_point_per_full_tile_of_progress(self):
        self.assertEqual(game._distance_points(100, 149, 50), 0)
        self.assertEqual(game._distance_points(100, 150, 50), 1)
        self.assertEqual(game._distance_points(100, 200, 50), 2)

    def test_progress_behind_the_start_does_not_award_points(self):
        self.assertEqual(game._distance_points(100, 50, 50), 0)


# ============================================================ game_over()
class TestGameOverScreen(unittest.TestCase):
    CENTER = (settings.WINDOW_WIDTH // 2, settings.WINDOW_HEIGHT // 2)
    RESTART = (CENTER[0] - 105, CENTER[1] + 55)
    SHOP = (CENTER[0] + 105, CENTER[1] + 55)

    def setUp(self):
        self.window = pygame.Surface((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
        self.saved_high_score = settings.HIGH_SCORE
        self.addCleanup(setattr, settings, "HIGH_SCORE", self.saved_high_score)
        settings.HIGH_SCORE = 0
        clock = mock.MagicMock()
        for p in (mock.patch("pygame.time.Clock", return_value=clock),
                  mock.patch("pygame.display.flip"),
                  mock.patch("pygame.mouse.get_pos", return_value=self.RESTART)):
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def _click(pos):
        return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1)

    def _show(self, batches, score=10, death=False):
        with mock.patch("pygame.event.get", side_effect=batches):
            return game.game_over(self.window, score, death)

    def test_restart_button_returns_restart(self):
        self.assertEqual(self._show([[self._click(self.RESTART)]]), "restart")

    def test_upgrade_shop_button_returns_shop(self):
        self.assertEqual(self._show([[self._click(self.SHOP)]]), "shop")

    def test_clicks_outside_the_buttons_are_ignored(self):
        batches = [[self._click((5, 5))], [self._click(self.CENTER)], [self._click(self.SHOP)]]
        self.assertEqual(self._show(batches), "shop")

    def test_screen_stays_up_until_a_button_is_clicked(self):
        batches = [[] for _ in range(50)] + [[self._click(self.RESTART)]]
        self.assertEqual(self._show(batches), "restart")

    def test_quit_event_exits_the_program(self):
        with mock.patch("pygame.quit"), self.assertRaises(SystemExit):
            self._show([[pygame.event.Event(pygame.QUIT)]])

    def test_higher_score_becomes_the_new_high_score(self):
        self._show([[self._click(self.RESTART)]], score=50)
        self.assertEqual(settings.HIGH_SCORE, 50)

    def test_lower_score_leaves_the_high_score_alone(self):
        settings.HIGH_SCORE = 100
        self._show([[self._click(self.RESTART)]], score=50)
        self.assertEqual(settings.HIGH_SCORE, 100)

    def test_death_and_time_up_show_different_titles_and_the_score(self):
        titles = []
        real_sysfont = pygame.font.SysFont

        class SpyFont:
            def __init__(self, *a, **k):
                self.f = real_sysfont(*a, **k)

            def render(self, text, *a, **k):
                titles.append(text)
                return self.f.render(text, *a, **k)

        with mock.patch("pygame.font.SysFont", SpyFont):
            self._show([[self._click(self.RESTART)]], death=True)
            self._show([[self._click(self.RESTART)]], death=False, score=0)
        self.assertIn("YOU DIED IDIOT", titles)
        self.assertIn("TIMES UP!", titles)
        self.assertIn("Restart", titles)
        self.assertIn("Upgrade Shop", titles)
        self.assertIn("Score: 0", titles)


# ==================================================================== Button
class RecordingFont:
    def __init__(self):
        self.colors = []

    def render(self, text, aa, color):
        self.colors.append(color)
        return pygame.Surface((40, 20))


class TestButton(unittest.TestCase):
    def _button(self, image=True):
        font = RecordingFont()
        img = pygame.Surface((100, 50)) if image else None
        return button.Button(img, (200, 200), "Go", font, "white", "yellow"), font

    def test_rect_is_centred_on_the_position(self):
        b, _ = self._button()
        self.assertEqual(b.rect.center, (200, 200))

    def test_text_only_button_uses_the_text_as_its_image(self):
        b, _ = self._button(image=False)
        self.assertEqual(b.rect.size, (40, 20))

    def test_check_input_inside_and_outside(self):
        b, _ = self._button()
        self.assertTrue(b.check_input((200, 200)))
        self.assertTrue(b.check_input((b.rect.left, b.rect.top)))
        self.assertFalse(b.check_input((b.rect.right, b.rect.centery)))   # edge is exclusive
        self.assertFalse(b.check_input((0, 0)))

    def test_change_color_uses_hover_colour_only_while_hovering(self):
        b, font = self._button()
        b.change_color((200, 200))
        self.assertEqual(font.colors[-1], "yellow")
        b.change_color((0, 0))
        self.assertEqual(font.colors[-1], "white")

    def test_update_draws_the_image_and_the_text(self):
        b, _ = self._button()
        screen = mock.MagicMock()
        b.update(screen)
        self.assertEqual(screen.blit.call_count, 2)


# =================================================================== Upgrade
class TestUpgrade(unittest.TestCase):
    def setUp(self):
        p = mock.patch("pygame.image.load", side_effect=fake_image)
        p.start()
        self.addCleanup(p.stop)

    def test_new_upgrade_starts_at_level_zero(self):
        u = upgrades.Upgrade((100, 100), "Dash", 120, 1)
        self.assertEqual((u.name, u.cost, u.max_level, u.current_level),
                         ("Dash", 120, 1, 0))

    def test_level_up_stops_at_max_level(self):
        u = upgrades.Upgrade((100, 100), "Speed Boost", 20, 2)
        for _ in range(5):
            u.level_up()
        self.assertEqual(u.current_level, 2)

    def test_scale_resizes_the_image(self):
        u = upgrades.Upgrade((100, 100), "Dash", 120, 1)
        u.scale(2)
        self.assertEqual(u.image.get_size(), (400, 200))

    def test_draw_tallies_draws_one_mark_per_level(self):
        u = upgrades.Upgrade((100, 100), "Speed Boost", 20, 5)
        window = mock.MagicMock()
        with mock.patch("pygame.draw.rect") as draw_rect:
            u.draw_tallies((100, 120), window)
        self.assertEqual(draw_rect.call_count, 5)

    def test_get_asset_path_points_into_the_assets_folder(self):
        path = upgrades.get_asset_path("coin.png")
        self.assertEqual(os.path.basename(os.path.dirname(path)), "assets")
        self.assertEqual(os.path.basename(path), "coin.png")


# =========================================================== UpgradeWindow
class TestUpgradeWindow(unittest.TestCase):
    def setUp(self):
        p = mock.patch("pygame.image.load", side_effect=fake_image)
        p.start()
        self.addCleanup(p.stop)
        self.shop = upgrades.UpgradeWindow(500)

    def test_six_upgrades_are_laid_out_in_a_grid(self):
        centres = [u.rect.center for u in self.shop.upgrades]
        self.assertEqual(len(set(centres)), 6)
        self.assertEqual(len({c[1] for c in centres}), 2)    # two rows

    def test_purchase_deducts_cost_and_levels_up(self):
        target = self.shop.upgrades[3]                        # Dash, 120
        result = self.shop.purchase(target.rect.center)
        self.assertIs(result, target)
        self.assertEqual((self.shop.points, target.current_level), (380, 1))

    def test_purchase_with_too_few_points_returns_none(self):
        shop = upgrades.UpgradeWindow(10)
        self.assertIsNone(shop.purchase(shop.upgrades[3].rect.center))
        self.assertEqual(shop.points, 10)

    def test_purchase_at_empty_spot_returns_none(self):
        self.assertIsNone(self.shop.purchase((1, 1)))
        self.assertEqual(self.shop.points, 500)

    def test_purchase_of_maxed_upgrade_is_refused(self):
        target = self.shop.upgrades[3]
        self.shop.purchase(target.rect.center)
        self.assertIsNone(self.shop.purchase(target.rect.center))
        self.assertEqual(self.shop.points, 380)

    def test_upgrade_level_looks_up_by_name(self):
        self.shop.purchase(self.shop.upgrades[3].rect.center)
        self.assertEqual(self.shop.upgrade_level("Dash"), 1)
        self.assertEqual(self.shop.upgrade_level("Block"), 0)
        self.assertIsNone(self.shop.upgrade_level("No Such Upgrade"))

    def test_draw_shows_max_instead_of_cost_for_a_bought_upgrade(self):
        self.shop.purchase(self.shop.upgrades[3].rect.center)
        rendered = []

        class SpyFont:
            def __init__(self, *a, **k):
                pass

            def render(self, text, *a, **k):
                rendered.append(text)
                return pygame.Surface((10, 10))

        window = pygame.Surface((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
        with mock.patch("pygame.font.Font", SpyFont):
            self.shop.draw_upgrades(window)
        self.assertIn("MAX", rendered)
        self.assertIn("Upgrade Shop", rendered)


# =================================================== upgrades.load_gif_frames
class TestUpgradesGifLoader(unittest.TestCase):
    def _make_gif(self, folder, frames=3, duration=120):
        from PIL import Image
        images = [Image.new("RGB", (8, 8), c) for c in ("red", "green", "blue")[:frames]]
        path = os.path.join(folder, "t.gif")
        images[0].save(path, save_all=True, append_images=images[1:], duration=duration, loop=0)
        return path

    def test_returns_every_frame_and_its_duration(self):
        with tempfile.TemporaryDirectory() as folder:
            surfaces, durations = upgrades.load_gif_frames(self._make_gif(folder))
        self.assertEqual(len(surfaces), 3)
        self.assertEqual(durations, [120, 120, 120])
        self.assertEqual(surfaces[0].get_size(), (8, 8))

    def test_scales_frames_to_the_target_size(self):
        with tempfile.TemporaryDirectory() as folder:
            surfaces, _ = upgrades.load_gif_frames(self._make_gif(folder), (32, 16))
        self.assertEqual(surfaces[0].get_size(), (32, 16))

    def test_second_load_of_the_same_file_comes_from_the_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self._make_gif(folder)
            first = upgrades.load_gif_frames(path, (10, 10))
            second = upgrades.load_gif_frames(path, (10, 10))
            other_size = upgrades.load_gif_frames(path, (12, 12))
        self.assertIs(first[0], second[0])             # the very same frame list
        self.assertIsNot(first[0], other_size[0])

    def test_works_before_a_display_exists(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch("pygame.display.get_surface", return_value=None):
            surfaces, _ = upgrades.load_gif_frames(self._make_gif(folder), (6, 6))
        self.assertEqual(len(surfaces), 3)


# ======================================================== mainMenu helpers
class TestMainMenuHelpers(unittest.TestCase):
    def test_load_gif_frames_returns_every_frame_and_its_duration(self):
        from PIL import Image
        frames = [Image.new("RGB", (8, 8), c) for c in ("red", "green", "blue")]
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "t.gif")
            frames[0].save(path, save_all=True, append_images=frames[1:],
                           duration=120, loop=0)
            surfaces, durations = mainMenu.load_gif_frames(path)
            scaled, _ = mainMenu.load_gif_frames(path, (16, 16))
        self.assertEqual(len(surfaces), 3)
        self.assertEqual(durations, [120, 120, 120])
        self.assertEqual(surfaces[0].get_size(), (8, 8))
        self.assertEqual(scaled[0].get_size(), (16, 16))

    def test_get_font_returns_a_font_of_the_requested_size(self):
        font = mainMenu.get_font(30)
        self.assertIsInstance(font, pygame.font.Font)


if __name__ == "__main__":
    unittest.main(verbosity=2)

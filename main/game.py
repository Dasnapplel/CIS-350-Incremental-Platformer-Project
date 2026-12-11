"""Actual game"""

import sys
import pygame
import settings
from button import Button
from player import Player
import upgrades
from upgrades import get_asset_path, load_gif_frames


class Camera():
    """Basic camera offset class"""
    def __init__(self):
        self.camera_x = 0
        self.camera_y = 0

    def update_camera(self, player_x, player_y, level_width=None, level_height=None):
        self.camera_x = player_x - (settings.WINDOW_WIDTH // 2)
        self.camera_y = player_y - (settings.WINDOW_HEIGHT // 2)
        if level_width is not None:
            max_x = max(0, level_width - settings.WINDOW_WIDTH)
            self.camera_x = max(0, min(self.camera_x, max_x))
        if level_height is not None:
            max_y = max(0, level_height - settings.WINDOW_HEIGHT)
            self.camera_y = max(0, min(self.camera_y, max_y))

class Ghost:
    """Ghost enemy class"""
    SPEED = 100

    def __init__(self, rect):
        self.rect = rect
        self.position = pygame.Vector2(rect.topleft)
        self.active = False

    def update(self, player_rect, camera, dt):
        """Updates ghost position based on player position"""
        screen_rect = self.rect.move(-camera.camera_x, -camera.camera_y)
        screen_bounds = pygame.Rect(0, 0, settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
        if not self.active and screen_rect.colliderect(screen_bounds):
            self.active = True

        if self.active:
            direction = pygame.Vector2(player_rect.center) - self.rect.center
            if direction.length_squared() > 0:
                direction.scale_to_length(self.SPEED * dt)
                self.position += direction
                self.rect.topleft = (round(self.position.x), round(self.position.y))

class CannonBall:
    """CannonBall projectile class"""
    SPEED = 300
    SIZE = 25

    def __init__(self, x, y, direction):
        self.rect = pygame.Rect(x, y, self.SIZE, self.SIZE)
        self.position = pygame.Vector2(self.rect.topleft)
        self.direction = direction

    def update(self, dt):
        """Updates cannonball position"""
        self.position.x += self.direction * self.SPEED * dt
        self.rect.x = round(self.position.x)

class Cannon:
    """Canon enemy class"""
    FIRE_INTERVAL = 1.5

    def __init__(self, rect):
        self.rect = rect
        self.fire_cooldown = 0

    def update(self, player_rect, camera, dt):
        """Calculates where the CannonBall fires"""
        screen_rect = self.rect.move(-camera.camera_x, -camera.camera_y)
        screen_bounds = pygame.Rect(0, 0, settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
        if not screen_rect.colliderect(screen_bounds):
            return None

        self.fire_cooldown = max(0, self.fire_cooldown - dt)
        if self.fire_cooldown > 0:
            return None

        direction = 1 if player_rect.centerx > self.rect.centerx else -1
        self.fire_cooldown = self.FIRE_INTERVAL
        ball_x = self.rect.right if direction > 0 else self.rect.left - CannonBall.SIZE
        ball_y = self.rect.top + self.rect.height // 4 - CannonBall.SIZE // 2
        return CannonBall(ball_x, ball_y, direction)

class RunResult:
    """This class is to check whether the level was completed"""
    def __init__(self, score, completed, action="menu"):
        self.score = score
        self.completed = completed
        self.action = action


def _distance_points(start_x, furthest_x, tile_size):
    return max(0, (furthest_x - start_x) // tile_size)


def _make_gameover_button(pos, label, font):
    """Create a dark rounded button surface wrapped in a Button."""
    surface = pygame.Surface((175, 48), pygame.SRCALPHA)
    pygame.draw.rect(surface, (20, 20, 20), surface.get_rect(), border_radius=8)
    pygame.draw.rect(surface, (255, 255, 255), surface.get_rect(), width=2, border_radius=8)
    return Button(
        image=surface,
        pos=pos,
        text_input=label,
        font=font,
        base_color="white",
        hovering_color="yellow",
    )

def game_over(window, score, death):
    # Capture frozen game frame so hover redraws don't darken the fade overlay
    backdrop = window.copy()
    game_over_screen_fade = pygame.Surface((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
    game_over_screen_fade.fill((0, 0, 0))
    game_over_screen_fade.set_alpha(160)
    backdrop.blit(game_over_screen_fade, (0, 0))

    center_x = settings.WINDOW_WIDTH // 2
    center_y = settings.WINDOW_HEIGHT // 2

    rect = pygame.Rect(0, 0, 440, 250)
    rect.center = (center_x, center_y)
    pygame.draw.rect(backdrop, "yellow", rect, border_radius=10)
    pygame.draw.rect(backdrop, "black", rect, width=3, border_radius=10)

    title_font = pygame.font.SysFont(None, 48)
    score_font = pygame.font.SysFont(None, 40)
    btn_font = pygame.font.SysFont(None, 30)

    if not death:
        gameover = title_font.render("TIMES UP!", True, (0, 0, 0))
    else:
        gameover = title_font.render("YOU DIED IDIOT", True, (0, 0, 0))
    gameover_rect = gameover.get_rect(center=(center_x, center_y - 75))

    if score > settings.HIGH_SCORE:
        finscore = score_font.render(f"!!NEW HIGH Score: {score}", True, (255, 0, 0))
        settings.HIGH_SCORE = score
    else:
        finscore = score_font.render(f"Score: {score}", True, (255, 0, 0))
    finscore_rect = finscore.get_rect(center=(center_x, center_y - 25))

    backdrop.blit(gameover, gameover_rect)
    backdrop.blit(finscore, finscore_rect)

    restart_btn = _make_gameover_button((center_x - 105, center_y + 55), "Restart", btn_font)
    shop_btn = _make_gameover_button((center_x + 105, center_y + 55), "Upgrade Shop", btn_font)

    clock = pygame.time.Clock()
    while True:
        mouse_pos = pygame.mouse.get_pos()
        window.blit(backdrop, (0, 0))

        for btn in (restart_btn, shop_btn):
            btn.change_color(mouse_pos)
            btn.update(window)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN:
                if restart_btn.check_input(event.pos):
                    return "restart"
                if shop_btn.check_input(event.pos):
                    return "shop"

        pygame.display.flip()
        clock.tick(settings.FPS)


def main(player):
    """Core game loop"""
    pygame.init()

    # Reset run state on the player for a fresh run / restart
    player.position = pygame.Vector2(75, 500)
    player.player.topleft = (75, 500)
    player.vertical_velocity = 0
    player.jumps = player.max_jumps
    player.dash_time = 0
    player.dash_cooldown = 0

    window = pygame.display.set_mode((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
    pygame.display.set_caption("cis350 incremental platformer")
    clock = pygame.time.Clock()

    # Camera
    camera = Camera()

    tile_size = 50  # each tile is 50 pixels

    COIN_VALUE = 10

    #0=empty, 1=solid, 2=coin, 3=exit portal, 4=spikes, 5=lava, 6=ghost, 7=cannon
    level = [
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 1, 0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 6, 0, 0, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 4, 4, 0, 0, 0, 4, 4, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 4, 1, 4, 1, 4, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    ]
    # level[7][30] = 6
    # level[7][40] = 7
    world_bounds = pygame.Rect(0, 0, len(level[0]) * tile_size, len(level) * tile_size)

    # convert solid tiles into rectangles
    platforms = []
    coins = []
    portals = []
    spikes = []
    lavas = []
    ghosts = []
    cannons = []
    cannon_balls = []

    level_width = len(level[0]) * tile_size
    level_height = len(level) * tile_size
    max_camera_x = max(1, level_width - settings.WINDOW_WIDTH)
    max_camera_y = max(1, level_height - settings.WINDOW_HEIGHT)

    # Background GIF scaled proportionally (16:9 -> 1280x720) for distortion-free parallax scrolling
    bg_width, bg_height = 1280, 720
    bg_frames, bg_durations = load_gif_frames(
        get_asset_path("neon_city_title_screen_loop.gif"),
        (bg_width, bg_height),
    )
    frame_duration = bg_durations[0] if bg_durations and bg_durations[0] > 0 else 100

    # Atmospheric dark-indigo gradient veil so foreground neon tiles, coins, and player stand out
    bg_overlay = pygame.Surface((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT), pygame.SRCALPHA)
    for y in range(settings.WINDOW_HEIGHT):
        alpha = 110 + int(30 * (y / settings.WINDOW_HEIGHT))
        pygame.draw.line(bg_overlay, (8, 6, 20, alpha), (0, y), (settings.WINDOW_WIDTH, y))


    # sprite
    METAL = pygame.image.load(get_asset_path("stone_andesite_smooth.png"))
    COIN = pygame.image.load(get_asset_path("coin.png"))
    SPIKE = pygame.image.load(get_asset_path("spike.png"))
    LAVA = pygame.image.load(get_asset_path("lava.png"))
    PORTAL = pygame.image.load(get_asset_path("portal.png"))
    GHOST = pygame.transform.scale(pygame.image.load(get_asset_path("ghost.png")), (tile_size, tile_size))
    PLAYER_SPHERE = pygame.transform.scale(pygame.image.load(get_asset_path("sphere.webp")), player.player.size)
    CANNON = pygame.transform.scale(pygame.image.load(get_asset_path("cannon.webp")), (tile_size, tile_size))
    BLOCK = pygame.image.load(get_asset_path("block.webp"))
    PLAYER_BLOCK = pygame.transform.scale(BLOCK, player.player.size)
    CANNON_BALL = pygame.transform.scale(BLOCK, (CannonBall.SIZE, CannonBall.SIZE))

    # player sprite

    PLAYER_FRONT = pygame.image.load(get_asset_path("Player/playerfront.png"))
    PLAYER_LEFT = pygame.image.load(get_asset_path("Player/playerleft.png"))
    PLAYER_RIGHT = pygame.image.load(get_asset_path("Player/playerright.png"))

    # Score
    score = 0
    score_font = pygame.font.Font(None, 28)
    run_start_x = player.player.x
    furthest_x = run_start_x
    distance_points = 0

    end_time = pygame.time.get_ticks() + 20_000  # Time
    time_font = pygame.font.Font(None, 28)

    for row in range(len(level)):
        for column in range(len(level[row])):
            tile = pygame.Rect(column * tile_size, row * tile_size, tile_size, tile_size)

            if level[row][column] == 1:
                platforms.append(tile)
            elif level[row][column] == 2:
                coins.append(tile)
            elif level[row][column] == 3:
                portals.append(tile)
            elif level[row][column] == 4:
                spikes.append(tile)
            elif level[row][column] == 5:
                lavas.append(tile)
            elif level[row][column] == 6:
                ghosts.append(Ghost(tile))
            elif level[row][column] == 7:
                cannons.append(Cannon(tile))
    # standard game logic
    running = True

    while running:
        dt = min(clock.tick(settings.FPS) / 1000, 0.05)
        camera.update_camera(player.player.x, player.player.y, level_width, level_height)

        player.dash_cooldown -= dt
        player.attack_cooldown -= dt
        player.attack_time = max(0, player.attack_time - dt)
        player.block_cooldown = max(0, player.block_cooldown - dt)
        player.block_time = max(0, player.block_time - dt)

        player.direction()
        direction_x = player.direction_x

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_w, pygame.K_UP, pygame.K_SPACE) and player.jumps > 0:
                    player.jump()

                if event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT) and player.dash_cooldown <= 0 and direction_x != 0:
                    player.dash_cooldown = 0.5
                    player.dash_time = 0.2
                    print("Dashed!")

                if event.key == pygame.K_h and player.can_attack and player.attack_cooldown <= 0:
                    player.attack_time = 0.25
                    player.attack_cooldown = 1.0
                    print("Attacked!")

                if event.key == pygame.K_j and player.can_block and player.block_cooldown <= 0:
                    player.block_time = 0.25
                    player.block_cooldown = 1
                    print("Blocked!")

                if event.key == pygame.K_ESCAPE:
                    choice = game_over(window, score, False)
                    return RunResult(score, choice == "shop", action=choice)

                if event.key == pygame.K_t:
                    choice = game_over(window, score, False)
                    return RunResult(score, True, action=choice)

        # horiz movement
        # keeps track of the horizontal direction while dashing
        if player.dash_time > 0 and player.can_dash:
            player.dash(direction_x, dt)
        # normal horizontal movement when not dashing
        else:
            player.position.x += direction_x * player.speed * dt
        player.player.x = round(player.position.x)

        # removes jump when the player is falling
        if player.vertical_velocity > 0 and player.jumps == player.max_jumps:
            player.jumps -= 1

        # checks for collisions and applies gravity
        player.horizontal_collision(platforms)
        furthest_x = max(furthest_x, min(player.player.x, level_width - player.player.width))
        new_distance_points = _distance_points(run_start_x, furthest_x, tile_size)
        score += new_distance_points - distance_points
        distance_points = new_distance_points
        player.apply_gravity(dt)
        player.vertical_collision(platforms)

        for cannon in cannons:
            cannon_ball = cannon.update(player.player, camera, dt)
            if cannon_ball is not None:
                cannon_balls.append(cannon_ball)

        for cannon_ball in cannon_balls[:]:
            cannon_ball.update(dt)
            if player.player.colliderect(cannon_ball.rect):
                cannon_balls.remove(cannon_ball)
                score += 10
                if player.block_time <= 0:
                    choice = game_over(window, score, True)
                    return RunResult((score // 2), False, action=choice)
                continue
            if not world_bounds.colliderect(cannon_ball.rect):
                cannon_balls.remove(cannon_ball)

        for ghost in ghosts[:]:
            ghost.update(player.player, camera, dt)
            if ghost.active and player.player.colliderect(ghost.rect):
                if player.block_time > 0:
                    continue
                if player.attack_time > 0:
                    ghosts.remove(ghost)
                    score += 20
                else:
                    choice = game_over(window, score, True)
                    return RunResult((score // 2), False, action=choice)

        # remove collected coins so eaach awards points only once per run
        for coin in coins[:]:
            if player.player.colliderect(coin):
                coins.remove(coin)
                score += COIN_VALUE

        for portal in portals:
            if player.player.colliderect(portal):
                choice = game_over(window, score, False)
                return RunResult((score + 20), True, action=choice) # Reach the portal and get 20 extra points, in the future implement bonuses on distance

        for spike in spikes:
            if player.player.colliderect(spike):
                choice = game_over(window, score, True)
                return RunResult((score // 2), False, action=choice) # Die from spike and lose all the money you gained that session

        for lava in lavas:
            if player.player.colliderect(lava):
                choice = game_over(window, score, True)
                return RunResult((score // 2), False, action=choice) # Die from lava and lose all the money you gained.

        # draw the parallax animated background + atmospheric veil, then map and player
        current_time = pygame.time.get_ticks()
        frame_index = (current_time // frame_duration) % len(bg_frames)

        max_bg_x = bg_width - settings.WINDOW_WIDTH
        max_bg_y = bg_height - settings.WINDOW_HEIGHT
        h_travel = min(max_bg_x, round(max_camera_x * 0.45))
        bg_x = -((max_bg_x - h_travel) // 2 + round((camera.camera_x / max_camera_x) * h_travel))
        bg_y = -round((camera.camera_y / max_camera_y) * max_bg_y)

        window.blit(bg_frames[frame_index], (bg_x, bg_y))
        window.blit(bg_overlay, (0, 0))

        for coin in coins:
            screen_coin = coin.move(-camera.camera_x, -camera.camera_y)
            window.blit(COIN, screen_coin)

        for portal in portals:
            screen_portal = portal.move(-camera.camera_x, -camera.camera_y)
            window.blit(PORTAL, screen_portal)

        for platform in platforms:
            screen_rect = platform.move(-camera.camera_x, -camera.camera_y)
            window.blit(METAL, screen_rect)

        for lava in lavas:
            screen_lava = lava.move(-camera.camera_x, -camera.camera_y)
            window.blit(LAVA, screen_lava)

        for spike in spikes:
            screen_spike = spike.move(-camera.camera_x, -camera.camera_y)
            window.blit(SPIKE, screen_spike)

        # Player sprites
        player_screen_rect = player.player.move((-camera.camera_x), (-camera.camera_y))

        if player.block_time > 0:
            window.blit(PLAYER_BLOCK, player_screen_rect)
        elif player.attack_time > 0:
            window.blit(PLAYER_SPHERE, player_screen_rect)
        elif player.direction_x == 0:
            window.blit(PLAYER_FRONT, player_screen_rect)

        elif player.direction_x == -1:
            window.blit(PLAYER_LEFT, player_screen_rect)

        elif player.direction_x == 1:
            window.blit(PLAYER_RIGHT, player_screen_rect)

        for ghost in ghosts:
            screen_ghost = ghost.rect.move(-camera.camera_x, -camera.camera_y)
            window.blit(GHOST, screen_ghost)

        for cannon in cannons:
            screen_cannon = cannon.rect.move(-camera.camera_x, -camera.camera_y)
            window.blit(CANNON, screen_cannon)

        for cannon_ball in cannon_balls:
            screen_cannon_ball = cannon_ball.rect.move(-camera.camera_x, -camera.camera_y)
            window.blit(CANNON_BALL, screen_cannon_ball)


        # Score and Time Remaining
        # score_text = score_font.render(f"Score: {score}", True, ("#b68f40"))
        # window.blit(score_text, (10, 10))

        left_ms = max(0, end_time - pygame.time.get_ticks())
        seconds = (left_ms + 999) // 1000

        if left_ms == 0:
            choice = game_over(window, score, False)
            return RunResult(score, True, action=choice)
        else:
            time = seconds

        score_text = score_font.render(f"Score: {score}", True, ("#b68f40"))
        time_text = time_font.render(f"Time: {seconds}", True, ("#b68f40"))

        hud_pad_x, hud_pad_y = 10, 8
        line_gap = 4
        hud_width = max(score_text.get_width(), time_text.get_width()) + hud_pad_x * 2
        hud_height = score_text.get_height() + time_text.get_height() + line_gap + hud_pad_y * 2

        hud_bg = pygame.Surface((hud_width, hud_height), pygame.SRCALPHA)
        pygame.draw.rect(hud_bg, (0, 0, 0, 160), hud_bg.get_rect(), border_radius=6)

        hud_x, hud_y = 8, 8
        window.blit(hud_bg, (hud_x, hud_y))
        window.blit(score_text, (hud_x + hud_pad_x, hud_y + hud_pad_y))
        window.blit(time_text, (hud_x + hud_pad_x, hud_y + hud_pad_y + score_text.get_height() + line_gap))
        pygame.display.flip()

    return RunResult(score, False)


if __name__ == "__main__":
    player = Player(pygame.Rect(150, 250, 30, 30))
    upgrade_shop = upgrades.UpgradeWindow(0)
    while True:
        result = main(player)
        upgrade_shop.points += result.score
        if result.action == "restart":
            continue
        if result.action == "shop":
            upgrades.upgrade_shop_main(upgrade_shop, player)
            continue
        break

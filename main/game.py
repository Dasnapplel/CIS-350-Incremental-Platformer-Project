"""Actual game"""

import sys
import pygame

import settings
from player import Player
from upgrades import get_asset_path


class Camera():
    """Basic camera offset class"""
    def __init__(self):
        self.camera_x = 0
        self.camera_y = 0

    def update_camera(self, player_x, player_y):
        """Updates camera offset based on player position"""
        self.camera_x = player_x - (settings.WINDOW_WIDTH // 2)
        self.camera_y = player_y - (settings.WINDOW_HEIGHT // 2)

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
    def __init__(self, score, completed):
        self.score = score
        self.completed = completed


def game_over(window, score, death):
    """Renders game over screen"""
    # Fade
    game_over_screen_fade = pygame.Surface((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
    game_over_screen_fade.fill((0, 0, 0))
    game_over_screen_fade.set_alpha(160)

    font = pygame.font.SysFont(None, 48)

    # Game Over Screen
    window.blit(game_over_screen_fade, (0, 0))

    rect = pygame.Rect(0, 0, (settings.WINDOW_WIDTH // 2), (settings.WINDOW_HEIGHT // 3))
    rect.center = ((settings.WINDOW_WIDTH // 2), (settings.WINDOW_HEIGHT // 2))
    pygame.draw.rect(window, "yellow", rect)

    if not death:
        gameover = font.render("TIMES UP!", True, (0, 0, 0))
    else:
        gameover = font.render("YOU DIED IDIOT", True, (0, 0, 0))

    gameover_rect = gameover.get_rect(
        center=((settings.WINDOW_WIDTH // 2), (settings.WINDOW_HEIGHT // 2.5)))

    if score > settings.HIGH_SCORE:
        finscore = font.render(f"!!NEW HIGH Score: {score}", True, (255, 0, 0))
        settings.HIGH_SCORE = score
    else:
        finscore = font.render(f"Score: {score}", True, (255, 0, 0))
    finscore_rect = finscore.get_rect(
        center=((settings.WINDOW_WIDTH // 2), (settings.WINDOW_HEIGHT // 2)))

    window.blit(gameover, gameover_rect)
    window.blit(finscore, finscore_rect)

    continue_rect = pygame.Rect(0, 0, 180, 50)
    continue_rect.center = (settings.WINDOW_WIDTH // 2, settings.WINDOW_HEIGHT * 3 // 4)
    continue_font = pygame.font.SysFont(None, 32)
    continue_text = continue_font.render("Continue", True, (0, 0, 0))
    continue_text_rect = continue_text.get_rect(center=continue_rect.center)
    end_time = pygame.time.get_ticks() + 5_000
    clock = pygame.time.Clock()

    while pygame.time.get_ticks() < end_time:
        button_color = "#b68f40" if continue_rect.collidepoint(pygame.mouse.get_pos()) else "yellow"
        pygame.draw.rect(window, button_color, continue_rect)
        window.blit(continue_text, continue_text_rect)
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.MOUSEBUTTONDOWN and continue_rect.collidepoint(event.pos):
                return True

        clock.tick(settings.FPS)

    return False


def main(player):
    """Core game loop"""
    pygame.init()

    window = pygame.display.set_mode((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
    pygame.display.set_caption("cis350 incremental platformer")
    clock = pygame.time.Clock()

    # Camera
    camera = Camera()

    tile_size = 50  # each tile is 50 pixels

    COIN_VALUE = 10

    #0=empty, 1=solid, 2=coin, 3=exit portal, 4=spikes, 5=lava, 6=ghost, 7=cannon
    level = [
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 4, 4, 0, 0, 0, 4, 4, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    ]
    level[7][30] = 6
    level[7][40] = 7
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
        camera.update_camera(player.player.x, player.player.y)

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

                if event.key == pygame.K_f and player.can_attack and player.attack_cooldown <= 0:
                    player.attack_time = 0.25
                    player.attack_cooldown = 1.0
                    print("Attacked!")

                if event.key == pygame.K_r and player.can_block and player.block_cooldown <= 0:
                    player.block_time = 0.25
                    player.block_cooldown = 1
                    print("Blocked!")

                if event.key == pygame.K_ESCAPE:
                    game_over(window, score, False)
                    running = False

                if event.key == pygame.K_t:
                    game_over(window, score, False)
                    return RunResult(score, True)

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
                if player.block_time <= 0:
                    game_over(window, score, True)
                    return RunResult((score // 2), False)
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
                    game_over(window, score, True)
                    return RunResult((score // 2), False)

        # remove collected coins so eaach awards points only once per run
        for coin in coins[:]:
            if player.player.colliderect(coin):
                coins.remove(coin)
                score += COIN_VALUE

        for portal in portals:
            if player.player.colliderect(portal):
                game_over(window, score, False)
                return RunResult((score + 20), True) # Reach the portal and get 20 extra points, in the future implement bonuses on distance

        for spike in spikes:
            if player.player.colliderect(spike):
                game_over(window, score, True)
                return RunResult((score // 2), False) # Die from spike and lose all the money you gained that session

        for lava in lavas:
            if player.player.colliderect(lava):
                game_over(window, score, True)
                return RunResult((score // 2), False) # Die from lava and lose all the money you gained.

        # draw the map and player
        window.fill(settings.BACKGROUND)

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
        score_text = score_font.render(f"Score: {score}", True, ("#b68f40"))
        window.blit(score_text, (10, 10))

        left_ms = max(0, end_time - pygame.time.get_ticks())
        seconds = (left_ms + 999) // 1000

        if left_ms == 0:
            game_over(window, score, False)
            return RunResult(score, False)
        else:
            time = seconds

        time_text = time_font.render(f"Time: {time}", True, ("#b68f40"))
        window.blit(time_text, (10, 30))
        pygame.display.flip()

    return RunResult(score, False)


if __name__ == "__main__":
    player = Player(pygame.Rect(150, 250, 30, 30))
    main(player)

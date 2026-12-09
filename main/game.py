import pygame
import settings
import sys
from player import Player
from upgrades import get_asset_path

class Camera():
    def __init__(self):
        self.camera_x = 0
        self.camera_y = 0

    def update_camera(self, player_x, player_y):
        self.camera_x = player_x - (settings.WINDOW_WIDTH // 2)
        self.camera_y = player_y - (settings.WINDOW_HEIGHT // 2)

class RunResult: # this is to check whether the level was completed
    def __init__(self, score, completed):
        self.score = score
        self.completed = completed

def GameOver(window, score, death):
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

    if death == False:
        gameover = font.render("TIMES UP!", True, (0, 0, 0))
    else:
        gameover = font.render("YOU DIED IDIOT", True, (0, 0, 0))
    
    gameover_rect = gameover.get_rect(center=((settings.WINDOW_WIDTH // 2), (settings.WINDOW_HEIGHT // 2.5)))

    if score > settings.HIGH_SCORE:
        finscore = font.render(f"!!NEW HIGH Score: {score}", True, (255, 0, 0))
        settings.HIGH_SCORE = score
    else:
        finscore = font.render(f"Score: {score}", True, (255, 0, 0))
    finscore_rect = finscore.get_rect(center=((settings.WINDOW_WIDTH // 2), (settings.WINDOW_HEIGHT // 2)))

    window.blit(gameover, gameover_rect)
    window.blit(finscore, finscore_rect)

    pygame.display.flip()

def main(player):
    pygame.init()


    window = pygame.display.set_mode((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
    pygame.display.set_caption("cis350 incremental platformer")
    clock = pygame.time.Clock()

    # Camera
    camera = Camera()

    tile_size = 50 # each tile is 50 pixels

    COIN_VALUE = 10

    #0=empty, 1=solid, 2=coin, 3=exit portal, 4=spikes, 5=lava
    level = [
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 4, 4, 0, 0, 0, 4, 4, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        [1, 1, 1, 1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5, 5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    ]


    # convert solid tiles into rectangles
    platforms = []
    coins = []
    portals = []
    spikes = []
    lavas = []

    # sprite
    METAL = pygame.image.load(get_asset_path("stone_andesite_smooth.png"))
    COIN = pygame.image.load(get_asset_path("coin.png"))
    SPIKE = pygame.image.load(get_asset_path("spike.png"))
    LAVA = pygame.image.load(get_asset_path("lava.png"))
    PORTAL = pygame.image.load(get_asset_path("portal.png"))

    # player sprite

    PLAYER_FRONT = pygame.image.load(get_asset_path("Player/playerfront.png"))
    PLAYER_LEFT = pygame.image.load(get_asset_path("Player/playerleft.png"))
    PLAYER_RIGHT = pygame.image.load(get_asset_path("Player/playerright.png"))    

    # Score
    score = 0
    score_font = pygame.font.Font(None, 28)

    end_time = pygame.time.get_ticks() + 20_000 # Change the number to change how long it takes for time to run out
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

    # standard game logic
    running = True

    while running:
        dt = min(clock.tick(settings.FPS) / 1000, 0.05)
        camera.update_camera(player.player.x, player.player.y)

        player.dash_cooldown -= dt

        player.direction()
        direction_x = player.direction_x

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_w, pygame.K_UP) and player.jumps > 0:
                    player.jump()

                if event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT) and player.dash_cooldown <= 0 and direction_x != 0:
                    player.dash_cooldown = 0.5
                    player.dash_time = 0.2
                    print("Dashed!")

                if event.key == pygame.K_ESCAPE:
                    GameOver(window, score, False)
                    pygame.time.wait(5_000)
                    running = False
                
                if event.key == pygame.K_t:
                    GameOver(window, score, False)
                    pygame.time.wait(5_000)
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

        # remove collected coins so eaach awards points only once per run
        for coin in coins[:]:
            if player.player.colliderect(coin):
                coins.remove(coin)
                score += COIN_VALUE

        for portal in portals:
            if player.player.colliderect(portal):
                GameOver(window, score, False)
                pygame.time.wait(5_000)    
                return RunResult((score + 20), True) # Reach the portal and get 20 extra points, in the future implement bonuses on distance

        for spike in spikes:
            if player.player.colliderect(spike):
                GameOver(window, score, True)
                pygame.time.wait(5_000)
                return RunResult((score // 2), False) # Die from spike and lose all the money you gained that session

        for lava in lavas:
            if player.player.colliderect(lava):
                GameOver(window, score, True)
                pygame.time.wait(5_000)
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
        
        if player.direction_x == 0:
            window.blit(PLAYER_FRONT, player_screen_rect)
        
        elif player.direction_x == -1:
            window.blit(PLAYER_LEFT, player_screen_rect)
        
        elif player.direction_x == 1:
            window.blit(PLAYER_RIGHT, player_screen_rect)

        # Score and Time Remaining
        score_text = score_font.render(f"Score: {score}", True, ("#b68f40"))
        window.blit(score_text, (10,10))

        left_ms = max(0, end_time - pygame.time.get_ticks())
        seconds = (left_ms + 999) // 1000

        if left_ms == 0:
            GameOver(window, score, False)
            pygame.time.wait(5_000)
            return RunResult(score, False)
        else:
            time = seconds

        time_text = time_font.render(f"Time: {time}", True,("#b68f40"))
        window.blit(time_text, (10,30))
        pygame.display.flip()

    return RunResult(score, False)

if __name__ == "__main__":
    player = Player(pygame.Rect(150, 250, 30, 30))
    main(player)


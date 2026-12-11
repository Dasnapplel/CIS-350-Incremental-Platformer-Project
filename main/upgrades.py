import os

import pygame
from PIL import Image, ImageSequence
import settings
import button
from player import Player

pygame.init()

_gif_cache = {}

def get_asset_path(filename):
    """Gets filepath"""
    return os.path.join(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets"), filename)

def load_gif_frames(filepath, target_size=None):
    """Load all frames of an animated GIF and convert them to Pygame surfaces."""
    cache_key = (os.path.abspath(filepath), target_size)
    if cache_key in _gif_cache:
        return _gif_cache[cache_key]

    pil_img = Image.open(filepath)
    frames = []
    durations = []

    for frame in ImageSequence.Iterator(pil_img):
        frame_rgba = frame.convert("RGBA")
        surface = pygame.image.fromstring(
            frame_rgba.tobytes(), frame_rgba.size, frame_rgba.mode
        )
        if pygame.display.get_surface() is not None:
            surface = surface.convert_alpha()

        if target_size:
            surface = pygame.transform.scale(surface, target_size)

        frames.append(surface)
        durations.append(frame.info.get("duration", 100))

    _gif_cache[cache_key] = (frames, durations)
    return frames, durations


class UpgradeWindow:
    """Upgrade window"""
    def __init__(self, points):
        self.points = points
        self.background = pygame.transform.scale(
            pygame.image.load(get_asset_path("upgrade_shop.png")),
            (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
        # Define the upgrades available in the shop as tuples of (name, cost, max_level)
        self.upgrades = [("Speed Boost", 20, 5), ("Double Jump", 100, 1), ("Wall Jump", 110, 1), ("Dash", 120, 1), ("Attack", 100, 1), ("Block", 100, 1)]
        # planned upgrades: ("Extra Time", 50, 10)
        self.create_upgrade()
        self.back_button_image = pygame.transform.scale(
            pygame.image.load(get_asset_path("back.png")),
            (100, 50)
        )
        self.back_button = button.Button(
            self.back_button_image,
            (settings.WINDOW_WIDTH // 2, settings.WINDOW_HEIGHT - 50),
            "",
            pygame.font.Font(None, 36),
            (0, 0, 0),
            (0, 0, 0)
        )

    def draw_upgrades(self, window):
        """Draws the upgrades within the upgrade menu"""
        # Draws the background image
        window.blit(self.background, (0, 0))
        # Labels the upgrade shop at the top of the window
        menu_text = pygame.font.Font(None, 36).render("Upgrade Shop", True, "#b68f40")
        menu_rect = menu_text.get_rect(center=(settings.WINDOW_WIDTH // 2, 50))
        window.blit(menu_text, menu_rect)
        # Displays the player's points in the top right corner
        points = pygame.font.Font(None, 28).render(f"Points: {self.points}", True, (255, 255, 255))
        window.blit(points, points.get_rect(topright=(window.get_width() - 10, 10)))

        # draws every upgrade in a grid
        for upgrade in self.upgrades:
            upgrade.update(window)
            name = pygame.font.Font(None, 36).render(upgrade.name, True, (255, 255, 255))
            window.blit(name, name.get_rect(center=(upgrade.x_pos, upgrade.y_pos - 5)))
            upgrade.draw_tallies((upgrade.x_pos, upgrade.y_pos + 20), window)

            # Draws cost of the upgrade
            if upgrade.current_level < upgrade.max_level:
                cost_text = pygame.font.Font(None, 22).render(f"{upgrade.cost}", True, (255, 215, 0))
            else:
                cost_text = pygame.font.Font(None, 18).render("MAX", True, (255, 0, 0))
            window.blit(cost_text, cost_text.get_rect(right=upgrade.rect.right - 14, centery=upgrade.y_pos + 30))
            # Draws the back button
            self.back_button.update(window)

    def upgrade_level(self, upgrade_name):
        """Returns current upgrade levels"""
        for upgrade in self.upgrades:
            if upgrade.name == upgrade_name:
                return upgrade.current_level

    def purchase(self, position):
        """Purchases upgrade if possible"""
        # checks for clicks on the upgrade buttons and purchases if possible
        for upgrade in self.upgrades:
            if upgrade.check_input(position):
                if upgrade.current_level < upgrade.max_level and self.points >= upgrade.cost:
                    self.points -= upgrade.cost
                    upgrade.level_up()
                    return upgrade

    def create_upgrade(self):
        """Creates upgrades"""
        for i, upgrade in enumerate(self.upgrades):
            self.upgrades[i] = Upgrade(((i % 3 + 0.5)*round(settings.WINDOW_WIDTH/3), (i // 3 + 1) * 120), upgrade[0], upgrade[1], upgrade[2])


class Upgrade(button.Button):
    """Creates upgrade button"""
    def __init__(self, pos, name, cost, max_level):
        self.image = pygame.image.load(get_asset_path("upgrade.png"))
        self.scale(1)
        super().__init__(self.image, pos, "", pygame.font.Font(None, 36), (200, 200, 200), (150, 150, 150))
        self.name = name
        self.cost = cost
        self.max_level = max_level
        self.current_level = 0

    def scale(self, scale):
        """Resizes the upgrade button image based on the given scale factor"""
        self.image = pygame.transform.scale(self.image, (200 * scale, 100 * scale))

    def level_up(self):
        """Levels upgrade"""
        if self.current_level < self.max_level:
            self.current_level += 1

    def draw_tallies(self, position, window):
        """Draws the tallies of the upgrades"""
        tally_height = 12
        tally_width = 6
        for i in range(self.max_level):
            tally = pygame.Rect(0, 0, tally_width, tally_height)
            # Calculates the center x of each tally based on the total number of tallies
            tally.centerx = (i + 0.5)*(tally_width + tally_width // 1.2) - (self.max_level * (tally_width + tally_width // 1.2)) // 2 + position[0]
            tally.y = position[1]
            if i < self.current_level:
                pygame.draw.rect(window, (255, 215, 0), tally)
            else:
                pygame.draw.rect(window, (150, 150, 150), tally)


def upgrade_shop_main(UpgradeWindow, player):
    """Renders upgrade shop"""
    upgrade_shop = UpgradeWindow
    window = pygame.display.set_mode((settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT))
    pygame.display.flip()

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                upgrade = upgrade_shop.purchase(pygame.mouse.get_pos())
                if upgrade:
                    if upgrade.name == "Double Jump":
                        player.max_jumps = 2
                    elif upgrade.name == "Dash":
                        player.can_dash = True
                    elif upgrade.name == "Attack":
                        player.can_attack = True
                    elif upgrade.name == "Block":
                        player.can_block = True
                    elif upgrade.name == "Speed Boost":
                        player.speed += 25
                        upgrade.cost += 10
                    elif upgrade.name == "Wall Jump":
                        player.can_wall_jump = True
                if upgrade_shop.back_button.check_input(pygame.mouse.get_pos()):
                    running = False

        window.fill(settings.BACKGROUND)
        upgrade_shop.draw_upgrades(window)
        pygame.display.flip()


if __name__ == "__main__":
    player = Player(pygame.Rect(75, 1100, 30, 30))
    upgrade_shop_main(UpgradeWindow(100000), player)

import pygame

import settings
from button import Button

class GameOver():
    def __init__(self):
        self.overlay = pygame.Surface((settings.WINDOW_WIDTH // 2), (settings.WINDOW_HEIGHT // 3))

    def draw(self):
        self.overlay.fill(0, 0, 0)
        self.overlay.set_alpha(100)
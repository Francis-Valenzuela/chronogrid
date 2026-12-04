import pygame

pygame.init()

from game import ChronoGridGame

if __name__ == "__main__":
    game = ChronoGridGame()
    game.run()
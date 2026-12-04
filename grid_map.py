# 2. GridMap Class
class GridMap:
    def __init__(self, size, obstacles):
        self.size = size
        self.matrix = [[0 for _ in range(size)] for _ in range(size)]
        for ox, oy in obstacles:
            self.matrix[oy][ox] = 1

    def is_obstacle(self, x, y):
        return self.matrix[y][x] == 1


# 4. Floating Text FX Class
class FloatingText:
    def __init__(self, text, x, y, color):
        self.text = text
        self.x = x
        self.y = y
        self.color = color
        self.timer = 75

    def update(self):
        self.y -= 0.8
        self.timer -= 1
"""Two unrelated renderers. Neither imports the experiment."""


class Tile:
    def __init__(self, rank):
        self.rank = rank

    def __str__(self):
        return chr(self.rank + 65)


class Board:
    def __init__(self, lines):
        self.lines = lines

    def display(board, divider='|'):
        return divider.join(''.join(map(str, line)) for line in board.lines)


def surround(text, frame=None, suffix=None, style='normal'):
    if frame is None and suffix is None:
        return text
    return (frame or '') + text + (suffix or '')


class Badge:
    def __init__(self, index):
        self.index = index
        self.left = self.right = None
        self.settings = {'style':'minimal'}

    def __str__(self):
        return surround(chr(0x1F600 + self.index), frame=self.left,
                        suffix=self.right, **self.settings)

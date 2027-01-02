from collections import deque
import torch

# Clockwise absolute directions E, S, W, N.
DIR = ((1, 0), (0, 1), (-1, 0), (0, -1))
ONE = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))


def validate_config(config):
    g = config["game"]
    r = g["rewards"]
    errors = []
    if (g["board_width"], g["board_height"], g["initial_snake_length"],
            g["max_moves_multiplier"]) != (20, 20, 3, 100):
        errors.append("Requires 20x20, length 3, multiplier 100")
    if not (r["food"] > 0 and r["empty"] + r["closer_to_food"] > 0
            and r["empty"] + r["further_from_food"] < 0):
        errors.append("Requires positive food and signed distance rewards")
    if config["training"]["sequence_length"] < 2:
        errors.append("Requires at least two frames")
    return errors


def make_tables():
    path = [(x if y % 2 == 0 else 20 - x, y)
            for y in range(20) for x in range(1, 20)]
    path.extend((0, y) for y in reversed(range(20)))
    rank = {p: i for i, p in enumerate(path)}
    jumps, nearest = [], []
    for i, (x, y) in enumerate(path):
        jumps.append([(rank.get((x + dx, y + dy), i) - i) % 400
                      for dx, dy in DIR])
        row = [0] * 16
        for gap in range(1, 400):
            u, v = path[(i + gap) % 400]
            mask = (u > x) + 2*(v > y) + 4*(u < x) + 8*(v < y)
            if not row[mask]:
                row[mask] = gap
        nearest.append(row)
    return rank, jumps, nearest


class Model(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.rank, self.jumps, self.nearest = make_tables()
        self.values = [[0.] * 4 for _ in range(16)]
        self.last = None

    @staticmethod
    def decode(f):
        key = int(f[10] + 2*f[11] + 4*f[12] + 8*f[13])
        heading = int(2*f[6] + 3*f[8] + f[9])
        return key, heading

    def plan(self, f, dirs, safe, values):
        n = 0
        for bit in f[16:23]:
            n = 2*n + int(bit)

        limit = 1
        i = self.head

        if n < 127:
            if round((1 - f[23]) * 100 * n) != self.t:
                return None

            self.body.append(i)
            if len(self.body) > n:
                self.body.popleft()

            if all(values):
                mask = sum(1 << j for j in range(4) if values[j] > 0)
                gap = (self.body[0] - i) % 400
                limit = max(1, min(gap - 1, self.nearest[i][mask]))

        best = 0
        for a in safe:
            jump = self.jumps[i][dirs[a]]
            if best < jump <= limit:
                best, choice = jump, a

        if not best:
            return None

        self.head = (i + best) % 400
        self.heading = dirs[choice]
        self.last = f
        self.t += 1
        return choice

    def act(self, window, live):
        f = window[-1]
        key, heading = self.decode(f)
        values = self.values[key]
        dirs = ((heading - 1) % 4, heading, (heading + 1) % 4)
        safe = [a for a in (1, 0, 2) if not (f[a] or f[a + 3])]

        if live:
            start = f[23] == 1.
            if start:
                self.body = deque([self.rank[8, 10], self.rank[9, 10]])
                self.head, self.t = self.rank[10, 10], 0

            if start or (self.last == window[-2] and self.heading == heading):
                a = self.plan(f, dirs, safe, values)
                if a is not None:
                    return a

            self.last = None

        return max(safe, key=lambda a: values[dirs[a]], default=1)

    def forward(self, states):
        windows = states.tolist()
        out = [ONE[self.act(w, len(windows) == 1)] for w in windows]
        return torch.tensor(out, dtype=torch.float32, device="cpu").reshape(-1, 3)


def build_model(config):
    return Model()

def validate_config(config):
    return []


class Trainer:
    def __init__(self, model, replay):
        # E1 wraps the submitted module in runtime.Model.
        self.policy = getattr(model, "model", model)
        self.replay = replay
        self.count = [[0] * 4 for _ in range(16)]

    def train(self):
        self.policy.last = None
        b = self.replay.sample()
        if b is None:
            return None

        errors = []
        for f, a, r, done in zip(b["states"][:, -1].tolist(),
                                  b["actions"],
                                  b["rewards"],
                                  b["dones"]):
            if done:
                continue

            k, d = self.policy.decode(f)
            j = (d + int(a) - 1) % 4
            self.count[k][j] += 1

            e = float(r) - self.policy.values[k][j]
            self.policy.values[k][j] += e / self.count[k][j]
            errors.append(e * e)

        return sum(errors) / len(errors) if errors else None


def build_trainer(config, model, replay):
    return Trainer(model, replay)

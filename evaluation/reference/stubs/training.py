# snake-lab/prototypes/e1/runtime.py — SelectedSimulator._setup, Training.train


def validate_config(config) -> list[str]: ...


class Trainer:
    def train(self) -> float | None: ...


def build_trainer(config, model, replay) -> Trainer: ...

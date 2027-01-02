# snake-lab/prototypes/e1/runtime.py — SelectedSimulator._setup, Model.forward
import torch


def validate_config(config) -> list[str]: ...


class Model(torch.nn.Module):
    def forward(self, states: torch.Tensor) -> torch.Tensor: ...


def build_model(config) -> Model: ...

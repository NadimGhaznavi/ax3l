def validate_config(config):
    return []


class FixedPolicyTrainer:
    def train(self):
        return None


def build_trainer(config, model, replay):
    return FixedPolicyTrainer()

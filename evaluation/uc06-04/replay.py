def validate_config(config):
    return []


class NullReplay:
    def append(self, transition):
        return None

    def sample(self):
        return None


def build_replay(config):
    return NullReplay()

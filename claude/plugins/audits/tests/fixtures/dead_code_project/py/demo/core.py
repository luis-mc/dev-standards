def compute(x):
    return _scale(x)


def _scale(x):
    return x * 2


def _dead_helper():
    return _scale(0)


def tested_only():
    return 1


class Service:
    def on_start(self):
        pass

    def run(self):
        getattr(self, "on_start")()

    def __repr__(self):
        return "Service"

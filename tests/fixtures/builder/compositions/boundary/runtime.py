class Runtime:
    def __init__(self, *, context, config):
        self.calls = []
        self.raise_phase = None
        self.errors = {"input": ValueError("input-phase"), "output": TypeError("output-phase")}
        self.canonical = None
        self.product = None
    def process_input(self, value):
        self.calls.append(("input", value))
        if self.raise_phase == "input": raise self.errors["input"]
        self.canonical = {"canonical": value}
        return self.canonical
    def process_output(self, value):
        self.calls.append(("output", value))
        if self.raise_phase == "output": raise self.errors["output"]
        self.product = value
        return value
    def trace(self): return self.calls

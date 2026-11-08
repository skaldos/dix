class Runtime:
    def __init__(self, *, context, config, boundary, builder):
        self.builder = builder
        self.calls = []
        self.invalid = False
    def make(self, value):
        self.calls.append(value)
        if self.invalid: return []
        if isinstance(value, str): return len(value)
        return {"label": value["name"], "size": value["count"]}
    def validate(self, value): return self.builder.require("validate")(value)
    def create(self, value): return self.builder.require("create")(value)

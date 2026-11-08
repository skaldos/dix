class Runtime:
    def __init__(self, *, context, config, boundary, builder, loom):
        self.builder = builder
        self.loom = loom
        self.calls = []
        self.invalid = False
    def make(self, value):
        self.calls.append(value)
        if self.invalid: return []
        if isinstance(value, str): return len(value)
        return {"label": value["name"], "size": value["count"]}
    def validate(self, value): return self.builder.require("validate")(value)
    def create(self, value): return self.builder.require("create")(value)
    def execute(self, value, object_id=None):
        return self.loom.require("execute")(value, object_id)

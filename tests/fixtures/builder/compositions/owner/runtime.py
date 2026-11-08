class LocalProduct:
    def __init__(self, definition): self.definition = definition

class Runtime:
    def __init__(self, *, context, config, boundary, builder):
        self.boundary, self.builder = boundary, builder
        self.raise_handler = False
        self.failure = LookupError("handler-phase")
        self.local = False
        self.products = []
    def make(self, value):
        self.boundary.require("trace")().append(("handler", value))
        if self.raise_handler: raise self.failure
        product = LocalProduct(value) if self.local else {"built": value}
        self.products.append(product)
        return product
    def validate(self, value): return self.builder.require("validate")(value)
    def create(self, value): return self.builder.require("create")(value)

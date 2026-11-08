# Directed owner-local Builder

`dix/builder/create` places one exposed immediate-owner handler between two directed contract
boundaries. The contract is a composition exposing synchronous `process_input/process_output`;
it may be a Norn Strand, but is not required to be one.

```toml
[composition]
id = "product"

[compositions.boundary]
use = "example/contracts/product"

[compositions.builder]
use = "dix/builder/create"
config = { contract = "boundary", handler = "create_product" }
export = ["validate", "create"]

[functions.create_product]
```

The owner defines its normal source-reflected wrappers **even with explicit exports**:

```python
class Runtime:
    def __init__(self, *, context, config, boundary, builder):
        self.builder = builder

    def validate(self, value):
        return self.builder.require("validate")(value)

    def create(self, value):
        return self.builder.require("create")(value)

    def create_product(self, value):
        return len(value)  # Example contract: string input, integer product.
```

Export metadata describes wrapper origins; it does not synthesize Python methods. The Builder never looks through a parent,
searches a graph, or imports a handler named by data. Missing, private and async bindings fail
during native `composition_owner` finalization before a finished graph is published.

```text
validate(value) = process_input(value)
create(value)   = process_output(create_product(process_input(value)))
```

Config has exactly `contract` and `handler`, both non-empty flat identifiers. Handler names
`validate` and `create` are forbidden. Values are passed unchanged between phases; normalization,
copying/detachment and shape validation belong to the contract. Each create call runs all three
phases again. Exceptions propagate unchanged; a failed phase prevents every later phase.

There is no registry, discovery, cache, product identity, persistence, lifecycle, cleanup or
rollback here. Output validation necessarily happens **after** the handler: concrete handlers
own their effects and failure cleanup. The Builder is an optional first-party module, not a
new Core component, base class or application domain. It adds no runtime dependency.

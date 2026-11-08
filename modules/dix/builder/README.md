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

## Fixed local Loom

Under the **same owner** as `builder`:

```toml
[compositions.flow]
use = "dix/builder/loom"
config = { builder = "builder", create_description = "Create product", product_description = "Local product" }

[functions.execute]
```

Include `flow` in the owner's keyword-only constructor and define its ordinary wrapper:

```python
def execute(self, value, object_id=None):
    return self.flow.require("execute")(value, object_id)
```

Store the injected `flow` as `self.flow`. Then:

```text
execute(definition)           -> [{object_id: "create", description: ..., value: canonical_definition}]
execute(definition, "create") -> [{object_id: "product", description: ..., value: product}]
execute(anything, "product")  -> []
```

Discovery runs only `validate`, once. Selecting `create` runs a fresh full create call; it never
trusts a prior reference. Terminal selection runs nothing, even if the supplied value is invalid.
Other IDs (including empty strings and non-strings) raise `BuilderLoomObjectError`. Underlying
contract, handler and ObjectReference exceptions are never caught or changed into empty results.

The config has exactly `builder`, `create_description`, `product_description`. The builder alias
is a non-empty flat immediate-owner dependency with synchronous `validate/create`; descriptions
must be non-blank strings. Multiple builders use multiple explicit instances, not a registry.
References are closed by **`dix/norn/object_reference`**, not a look-alike local dictionary API.

`ObjectReference.value` may contain a nonserializable Python product with its local identity.
This is **not** JSON, CLI, REST, ROBA, file or IPC transport. A transport consumer must define its
own transportable product/descriptor contract. The adapter introduces no product lifecycle.

## Load, package and maintain

The existing loader validates all module definitions together. Because the bundled Loom declares
its Norn ObjectReference dependency, load `dix/norn` before the complete `dix/builder` module:

```python
from dix.core import ModuleComponent, create_core_component_registry
from dix.modules import first_party_module_path

registry = create_core_component_registry()
modules = registry.require("module", ModuleComponent)
for module_id in ("dix/norn", "dix/builder"):
    modules.load_module(first_party_module_path(module_id), module_id=module_id)
# Load your owner module explicitly, then create its normal composition instance.
```

This module-load ordering does not force a Norn contract on `create`: its manifest/runtime depend
only on composition_owner and the two owner-local functions. Both Norn and Builder are bundled
source data, require no new Python dependency, and are included in Source, sdist and wheel.
Unloading uses the ordinary DIX lifecycle; destroy owner instances before unloading modules in
reverse order. No runtime class imports or sys.modules cleanup are required from consumers.

The explicit test/maintainer module in `tests/fixtures/builder` supplies a custom instrumented
contract, a string-to-integer Norn contract and a modeled definition-to-product Norn contract.
`delivery.py source` traverses direct and Loom surfaces and verifies native unload. Package tests
execute that graph again from an extracted sdist and from an isolated base-wheel installation.
These are test examples, not a new application, CLI, domain, builder palette or plugin protocol.

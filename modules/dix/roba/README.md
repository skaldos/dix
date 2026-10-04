# dix/roba

Optional DIX adapter for the independent ROBA package. Load `dix/state`, `dix/cli`,
`dix/norn`, then `dix/roba` explicitly. The DIX Core, Norn Core, State Core and ROBA
itself are not modified by this adapter.

[Deutsch](README.de.md)

## Run an isolated daemon

From a DIX checkout with the pinned ROBA checkout beside it:

```sh
uv sync --frozen --extra roba --extra dev
uv run --frozen --extra roba python -m dix.bootstrap build \
  examples/launchers/dix_roba.toml --output /tmp/dix-roba-cli.py --replace
export DIX_ROBA_RUNTIME_ROOT="${XDG_RUNTIME_DIR:?}/dix-roba"
export DIX_ROBA_LOGS_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/dix-roba/logs"
uv run --frozen --extra roba python /tmp/dix-roba-cli.py managed start --daemon_id work
```

`managed start` creates **only** a daemon and `dix.control`; it does not create a data
Context. A raw `daemon start` can instead be attached explicitly with `control bootstrap
--control_locator id:work --control_token CONTROL_TOKEN`. `control credentials` reads the
bootstrap credentials through the root administrative capability socket. Neither path
silently adopts an existing daemon. `daemon status` and `daemon stop` remain separate.

```sh
uv run --frozen --extra roba python /tmp/dix-roba-cli.py context create \
  --daemon_id work --context_id sample
uv run --frozen --extra roba python /tmp/dix-roba-cli.py context list --daemon_id work
uv run --frozen --extra roba python /tmp/dix-roba-cli.py context credentials \
  --daemon_id work --context_id sample
```

`context create` returns `context_locator`, the one-time `owner_token`, and the scoped
`credential_socket`. DIX stores that generated Owner in a registry Instance inside
`dix.control`; the scoped socket can read only its matching Instance. `context list`
returns public ROBA metadata, never Owner secrets. `context credentials` requires a
previously registered Context; it cannot recover a foreign Owner.

## Instance topology, direct data and native principals

Supply a concrete absolute `unix:` Context locator and a nonempty token, **or** a
concrete capability-socket locator with no `--token`. No ambient ROBA token, instance
scope or Control credential is used as fallback. These examples use placeholders;
do not paste real secrets into documentation or shared command logs.

```sh
uv run --frozen --extra roba python /tmp/dix-roba-cli.py token create \
  --locator unix:/absolute/context/ctx.sock --token OWNER \
  --token_id writer --write context
uv run --frozen --extra roba python /tmp/dix-roba-cli.py socket create \
  --locator unix:/absolute/context/ctx.sock --token OWNER \
  --socket_id inbox --write context
uv run --frozen --extra roba python /tmp/dix-roba-cli.py data set \
  --locator unix:/absolute/context/sockets/inbox.sock \
  --key example --value_json '"hello"'
uv run --frozen --extra roba python /tmp/dix-roba-cli.py data get \
  --locator unix:/absolute/context/ctx.sock --token OWNER --key example
uv run --frozen --extra roba python /tmp/dix-roba-cli.py instance create \
  --locator unix:/absolute/context/ctx.sock --token OWNER \
  --instance_id work --state_json '{"started":true}'
uv run --frozen --extra roba python /tmp/dix-roba-cli.py instance snapshot \
  --locator unix:/absolute/context/ctx.sock --token READER --instance_id work
uv run --frozen --extra roba python /tmp/dix-roba-cli.py instance delete \
  --locator unix:/absolute/context/ctx.sock --token OWNER --instance_id work
```

`data get` prints one JSON value, including JSON `null` and quoted strings. `data set`
parses exactly one JSON value before writing; strings, numbers, booleans, lists, objects
and null are accepted. Direct `data set/delete` issue **one native key operation with no
pre-read**. Add `--instance_id EXISTING_ID` to address one existing Instance's state.
The direct data API does not create Instances or provide partial-model updates or patches.

`instance create` uses native ROBA topology. It requires `manage` on `context`; its
optional `--name` defaults to `--instance_id`, and `--state_json` accepts exactly one
initial JSON object (default `{}`). Invalid JSON, arrays, scalars, `NaN` and other
non-finite numbers fail before remote creation. `instance snapshot` requires `read`
on `instance:ID`, not Context-wide read. `instance delete` requires `manage` on
`context` **or** `instance:ID`. It returns ROBA's native `deleted`/`revoked_from`
result: grants for that Instance resource are removed from tokens and sockets;
the principals and their other rights remain. Recreating the same ID does not
restore those grants. Create does **not** mint a token or socket or grant access.
All three operations accept the same explicit token or tokenless capability-socket
access as direct data; no Control/Owner fallback or inferred State scope is used.

`token` and `socket` each expose `create`, `list`, `info`, `access`, `delete`.
`--read`, `--write`, `--manage` and `--grant` are repeatable options accepting native
`context` or `instance:ID` resources. `access` **replaces** the whole ACL; omitted
capabilities are removed. Write does not imply read. Native ROBA Owner/grant checks
apply. `token create` returns its secret once; `list/info` cannot reconstruct it.
`socket create` returns the socket path. DIX keeps no second credential store.

A token passed to a capability socket is rejected by ROBA. A write-only token or socket
can set/delete but cannot read. A read-only principal cannot write. Unlike the direct
one-key API, `dix/roba/state` validates a complete model and reads its current state
before writing changed fields; it requires Read **and** Write and is not atomic.

## Composition interfaces and Norn

- `dix/roba/control`: `bootstrap`, `credentials`; Control is the only Context-creation
  authority. `dix/roba/context`: `create`, `list`, `credentials` plus technical config.
- `dix/roba/context_access`: `resolve({context_locator, token})` and
  `from_context(context_id)`. Token may be `null` for a capability socket. The direct
  resolver does not consult Control.
- `dix/roba/instance`: native `create/snapshot/delete` on one Context;
  initial `state` must be a JSON object. `dix/roba/data`: native `get/set/delete`
  for one key. `dix/roba/token` and `dix/roba/socket` expose native principal
  operations. Each Domain Composition owns its request Strands, operation Knot,
  `execute`, direct workhorse functions, and `handle_*` boundaries.
- Domain `execute` processes supplied known fields in spec order; unknown root fields
  are ignored. Earlier effects are not rolled back if a later field fails. The direct
  functions preserve their existing explicit request and error contracts.
- Apps `daemon`, `managed`, `control`, `context`, `instance`, `data`, `token`, and
  `socket` are composed by `dix/roba/cli`. The CLI remains argument-based;
  `--value_json` encodes one data value and `--state_json` one initial Instance object.
- `dix/roba/loom` is the only ROBA Loom entry. It combines daemon lifecycle with one
  recursive native Store: Control authority resolves Contexts, direct Context authority resolves
  Instances, and all children remain sparse reusable connections.

The modeled State composition still accepts exactly one of `context_id` (Owner from the
DIX registry) or explicit `access`, plus a relative owner-local model path. Direct
State access also accepts tokenless sockets, but its full-model `set` needs Read.

## Follow the recursive ROBA Store in a Python REPL

<!-- ROBA_CONNECTION_LOOM_REPL -->

`dix/roba/loom` is the single in-process ROBA Loom entry. A basic connection offers only
`daemon`; a running capability connection offers `daemon` and `store`. Every Store-capable
connection follows the same rhythm: `connection -> store -> connect`. Control authority resolves
native Context Stores, while direct Context authority resolves native Instance Stores. Existing
children are returned as `connection` references; `create` and `delete` remain separate effects.
The walkthrough uses only the public Loom `execute` function and the closed
`object_id`/`description`/`value` reference contract. It imports no ROBA client class and prints no
credential value.

Start a clean Python REPL with `uv run --frozen --extra roba --extra dev python` and paste this
single expression. The walkthrough pauses before every externally relevant step. Press **Enter**
to continue or enter **q** to stop; the `finally` block always stops a started daemon and removes
the temporary graph. All diagnostic output is English and every token value is replaced with
`<redacted>`:

```python
exec(r'''
from pathlib import Path
from pprint import pprint
from tempfile import TemporaryDirectory

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


def pick(references, object_id):
    matches = [item for item in references if item["object_id"] == object_id]
    if len(matches) != 1:
        raise RuntimeError(
            f"expected exactly one {object_id!r} reference, got {len(matches)}"
        )
    return matches[0]


def redact(value):
    if isinstance(value, dict):
        return {
            key: "<redacted>" if key == "token" or key.endswith("_token") else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def show(references):
    for index, reference in enumerate(references):
        print(f"  [{index}] {reference['object_id']} — {reference['description']}")
        pprint(redact(reference["value"]), indent=4, sort_dicts=True)


def confirm(number, title):
    answer = input(
        f"\nSTEP {number:02d} — {title}\n"
        "Press ENTER to execute, or q to stop and clean up: "
    )
    if answer.strip().lower() == "q":
        raise SystemExit(0)


temporary = TemporaryDirectory(prefix="dix-roba-store-review-")
root = Path(temporary.name)
registry = create_core_component_registry()
modules = registry.require("module", ModuleComponent)
compositions = registry.require("composition", CompositionComponent)
loaded = []
composition_created = False
start_attempted = False
cleanup_errors = []
seed = {
    "daemon_id": "manual-review",
    "runtime_root": str(root / "runtime"),
    "logs_root": str(root / "logs"),
    "timeout": 5.0,
}

try:
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
        loaded.append(module_id)
    instance = compositions.create_instance(
        CompositionInstanceSpec("roba_loom", "dix/roba/loom", {}, root),
        owner_scope_id="manual-review",
    )
    composition_created = True
    execute = instance.api.require("execute")

    confirm(1, "Enter the Loom through one basic connection")
    connection = pick(execute(seed), "connection")
    print("entry:", connection["object_id"])
    show([connection])

    confirm(2, "Select and connect the daemon target")
    daemon = pick(execute(connection["value"], connection["object_id"]), "daemon")
    daemon_connect = pick(execute(daemon["value"], daemon["object_id"]), "connect")
    stopped = execute(daemon_connect["value"], daemon_connect["object_id"])
    print("stopped offers:", [item["object_id"] for item in stopped])
    show(stopped)

    confirm(3, "Start the daemon and receive its capability connection")
    start_attempted = True
    capability = pick(execute(pick(stopped, "start")["value"], "start"), "connection")
    print("capability fields:", sorted(capability["value"]))
    show([capability])

    confirm(4, "Select the recursive Store from the capability connection")
    targets = execute(capability["value"], capability["object_id"])
    print("targets:", [item["object_id"] for item in targets])
    daemon = pick(targets, "daemon")
    store = pick(targets, "store")
    store_connect = pick(execute(store["value"], store["object_id"]), "connect")

    confirm(5, "Discover an empty Context Store and its create request")
    contexts = execute(store_connect["value"], store_connect["object_id"])
    print("context inventory:", [item["object_id"] for item in contexts])
    show(contexts)

    confirm(6, "Fill and execute the Context create request")
    context_request = dict(pick(contexts, "create")["value"])
    context_request.update(context_id="project", name="Project")
    context = pick(execute(context_request, "create"), "connection")
    print("context result fields:", sorted(context["value"]))
    show([context])

    confirm(7, "Select the Store from the direct Context connection")
    context_store = pick(execute(context["value"], context["object_id"]), "store")
    context_connect = pick(
        execute(context_store["value"], context_store["object_id"]), "connect"
    )
    instances = execute(context_connect["value"], context_connect["object_id"])
    print("instance inventory:", [item["object_id"] for item in instances])
    show(instances)

    confirm(8, "Fill and execute the Instance create request")
    instance_request = dict(pick(instances, "create")["value"])
    instance_request.update(instance_id="work", name="Work", state={"position": 1})
    child = pick(execute(instance_request, "create"), "connection")
    print("instance result fields:", sorted(child["value"]))
    show([child])

    confirm(9, "Resolve and execute Instance delete")
    child_store = pick(execute(child["value"], child["object_id"]), "store")
    child_connect = pick(execute(child_store["value"], child_store["object_id"]), "connect")
    instance_delete = pick(
        execute(child_connect["value"], child_connect["object_id"]), "delete"
    )
    context = pick(execute(instance_delete["value"], "delete"), "connection")
    print("instance delete parent fields:", sorted(context["value"]))
    show([context])

    confirm(10, "Rediscover the Context through the Control-authorized Store")
    contexts = execute(store_connect["value"], store_connect["object_id"])
    selected = next(
        item
        for item in contexts
        if item["object_id"] == "connection"
        and item["value"].get("context_id") == "project"
    )
    print("context inventory:", [item["object_id"] for item in contexts])
    show(contexts)

    confirm(11, "Resolve and execute Context delete")
    selected_store = pick(execute(selected["value"], selected["object_id"]), "store")
    selected_connect = pick(
        execute(selected_store["value"], selected_store["object_id"]), "connect"
    )
    context_delete = pick(
        execute(selected_connect["value"], selected_connect["object_id"]), "delete"
    )
    capability = pick(execute(context_delete["value"], "delete"), "connection")
    print("context delete parent fields:", sorted(capability["value"]))
    show([capability])

    confirm(12, "Reuse the daemon branch and inspect status")
    daemon_connect = pick(execute(daemon["value"], daemon["object_id"]), "connect")
    running = execute(daemon_connect["value"], daemon_connect["object_id"])
    print("running offers:", [item["object_id"] for item in running])
    status = pick(running, "status")
    status_result = pick(execute(status["value"], status["object_id"]), "daemon_status")
    print("status:", status_result["object_id"], status_result["value"]["contexts"])
    show([status_result])

    confirm(13, "Stop the daemon and discard its capability")
    stop = pick(running, "stop")
    connection = pick(execute(stop["value"], stop["object_id"]), "connection")
    start_attempted = False
    print("after stop:", connection["object_id"], sorted(connection["value"]))
    print("control token retained:", "control_token" in connection["value"])
    show([connection])

    confirm(14, "Destroy the DIX graph and temporary workspace")
finally:
    print("\nCLEANUP")
    if start_attempted and composition_created:
        try:
            cleanup_connection = pick(execute(seed), "connection")
            cleanup_daemon = pick(
                execute(cleanup_connection["value"], cleanup_connection["object_id"]),
                "daemon",
            )
            cleanup_connect = pick(
                execute(cleanup_daemon["value"], cleanup_daemon["object_id"]),
                "connect",
            )
            cleanup_offers = execute(cleanup_connect["value"], cleanup_connect["object_id"])
            cleanup_stops = [item for item in cleanup_offers if item["object_id"] == "stop"]
            if cleanup_stops:
                execute(cleanup_stops[0]["value"], cleanup_stops[0]["object_id"])
                print("  daemon stopped")
        except Exception as error:
            cleanup_errors.append(error)
    if composition_created:
        try:
            compositions.destroy_instance("manual-review", "roba_loom")
            print("  composition destroyed")
        except Exception as error:
            cleanup_errors.append(error)
    for module_id in reversed(loaded):
        try:
            modules.unload_module(module_id)
        except Exception as error:
            cleanup_errors.append(error)
    temporary.cleanup()
    print("  temporary workspace removed")
    if cleanup_errors:
        raise ExceptionGroup("ROBA Store walkthrough cleanup failed", cleanup_errors)
''')
```

Context Create returns the one-time native owner capability as an exact direct Context connection;
it does not create `dix.control`, a registry Instance, or a credential socket. Instance Create
returns the same direct parent fields plus `instance_id`. Successful deletes return only their
canonical surviving parent connection. Inventory, effects, authority errors, collisions, and stale
references are evaluated by the provider again at the selected step; a forbidden request is never
reported as an empty inventory or a missing Store.

## Boundaries

The administrative root socket is a capability to read Control credentials. Protect
its filesystem access. Generated Owner/token secrets and explicit `--token` arguments
are visible in terminal output, shell history and potentially process lists; do not
expose them to untrusted users or run logs. No token persistence, automatic
reconstruction, role assignment, proxy, migration of running Alpha daemons or UI is
provided here. A freshly created daemon is the supported transition boundary.

Context registration spans ROBA calls. DIX compensates only resources it knows it
created; a creation failure before the ownership response can have an unknown outcome.
No distributed transaction, crash recovery or concurrent-writer guarantee is claimed.

```sh
uv run --frozen --extra roba python /tmp/dix-roba-cli.py daemon stop --daemon_id work
```

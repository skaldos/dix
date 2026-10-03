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
  resolver does not consult Control. `dix/roba/context_access_strand` exposes the same
  explicit boundary through Norn.
- `dix/roba/instance`: native `create/snapshot/delete` on one Context;
  initial `state` must be a JSON object. `dix/roba/data`: native `get/set/delete`
  for one key. `dix/roba/token` and
  `dix/roba/socket`: native principal operations. These compositions can be consumed
  directly with an explicit access value, independent of the CLI.
- `dix/roba/{context,instance,data,token,socket}_operations`: owner-local Knots with known
  request Strands and exposed `handle_*` functions. They validate direct handler calls
  too. `execute` processes supplied known fields in spec order; unknown root fields
  are ignored. Earlier effects are not rolled back if a later field fails.
- Apps `daemon`, `managed`, `control`, `context`, `instance`, `data`, `token`, `socket` are composed
  by `dix/roba/cli`. The CLI is argument-based; no generic JSON request file is
  required. `--value_json` is only the encoding of **one** data value;
  `--state_json` is only **one** initial Instance object.

The modeled State composition still accepts exactly one of `context_id` (Owner from the
DIX registry) or explicit `access`, plus a relative owner-local model path. Direct
State access also accepts tokenless sockets, but its full-model `set` needs Read.

## Follow the daemon Loom in a Python REPL

`dix/roba/daemon_loom` is an in-process Composition, not a CLI. It exposes only
`execute(value, object_id=None)`. Both forms return closed dictionaries containing exactly
`object_id`, `description`, and `value`; the value is the complete input for a selected follow-up
call. Start a clean Python REPL from the repository:

```sh
uv run --frozen --extra roba --extra dev python
```

Paste the following single `exec(...)` expression. It loads every module explicitly, uses an
isolated temporary runtime, prints no credential value, follows every lifecycle step through Loom
references, and guarantees visible cleanup in `finally`:

```python
exec(r'''
from pathlib import Path
from tempfile import TemporaryDirectory

from dix.core import CompositionComponent, ModuleComponent, create_core_component_registry
from dix.core.composition import CompositionInstanceSpec
from dix.modules import first_party_module_path


def pick(references, object_id):
    matches = [item for item in references if item["object_id"] == object_id]
    if len(matches) != 1:
        raise RuntimeError(f"expected one {object_id!r} reference, got {len(matches)}")
    return matches[0]


temporary = TemporaryDirectory(prefix="dix-roba-loom-repl-")
root = Path(temporary.name)
registry = create_core_component_registry()
modules = registry.require("module", ModuleComponent)
compositions = registry.require("composition", CompositionComponent)
loaded = []
composition_created = False
start_attempted = False
cleanup_errors = []
seed = {
    "daemon_id": "loom-repl",
    "runtime_root": str(root / "runtime"),
    "logs_root": str(root / "logs"),
    "timeout": 5.0,
}

try:
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
        loaded.append(module_id)
    instance = compositions.create_instance(
        CompositionInstanceSpec(
            "daemon_loom",
            "dix/roba/daemon_loom",
            {},
            root,
        ),
        owner_scope_id="repl",
    )
    composition_created = True
    execute = instance.api.require("execute")

    daemon = pick(execute(seed), "daemon")
    print("entry:", daemon["object_id"], daemon["description"])
    start = pick(execute(daemon["value"], daemon["object_id"]), "start")
    print("stopped offer:", start["object_id"])

    start_attempted = True
    connection = pick(execute(start["value"], start["object_id"]), "connection")
    token = connection["value"]["control_token"]
    print("connection:", connection["object_id"], type(token).__name__, bool(token))

    daemon = pick(execute(connection["value"], connection["object_id"]), "daemon")
    running = execute(daemon["value"], daemon["object_id"])
    print("running offers:", [item["object_id"] for item in running])
    status = pick(running, "status")
    daemon_status = pick(execute(status["value"], status["object_id"]), "daemon_status")
    print("status:", daemon_status["object_id"], daemon_status["value"]["contexts"])

    stop = pick(running, "stop")
    daemon = pick(execute(stop["value"], stop["object_id"]), "daemon")
    start_attempted = False
    print("after stop:", daemon["object_id"])
finally:
    if start_attempted and composition_created:
        try:
            cleanup_daemon = pick(execute(seed), "daemon")
            cleanup_offers = execute(
                cleanup_daemon["value"], cleanup_daemon["object_id"]
            )
            cleanup_stops = [item for item in cleanup_offers if item["object_id"] == "stop"]
            if cleanup_stops:
                execute(cleanup_stops[0]["value"], cleanup_stops[0]["object_id"])
        except Exception as error:
            cleanup_errors.append(error)
    if composition_created:
        try:
            compositions.destroy_instance("repl", "daemon_loom")
        except Exception as error:
            cleanup_errors.append(error)
    for module_id in reversed(loaded):
        try:
            modules.unload_module(module_id)
        except Exception as error:
            cleanup_errors.append(error)
    temporary.cleanup()
    if cleanup_errors:
        raise ExceptionGroup("daemon Loom REPL cleanup failed", cleanup_errors)
''')
```

The connection value contains the one-time Control capability in memory. The example proves only
that it is a non-empty string and never prints the value. Loom does not persist, redact, retry, or
recover that capability.

## Follow the connection-centered ROBA Loom in a Python REPL

<!-- ROBA_CONNECTION_LOOM_REPL -->

`dix/roba/loom` is the broader in-process entry built on the unchanged daemon Loom. A basic
connection offers only `daemon`; a running capability connection offers `daemon` and `control`.
Following `control -> connect` discovers the currently visible Contexts and returns one closed
`context` reference per Context, sorted by `context_id`. The native Control API below is used only
to create two fixtures. Discovery, selection, terminal reuse, lifecycle cleanup, and every printed
result go through the public Loom `execute` function. Capability values remain in memory and are
never printed.

Start the same clean Python REPL shown above and paste this single expression. The walkthrough
pauses before every externally relevant step. Press **Enter** to continue or enter **q** to stop;
the `finally` block always stops a started daemon and removes the temporary graph. All diagnostic
output is English and every token value is replaced with `<redacted>`:

```python
exec(r'''
from pathlib import Path
from pprint import pprint
from tempfile import TemporaryDirectory

from roba import RobaClient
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
    if not references:
        print("  (no references)")
        return
    for index, reference in enumerate(references):
        print(
            f"  [{index}] {reference['object_id']} — {reference['description']}"
        )
        pprint(redact(reference["value"]), indent=4, sort_dicts=True)


def confirm(number, title):
    answer = input(
        f"\nSTEP {number:02d} — {title}\n"
        "Press ENTER to execute, or q to stop and clean up: "
    )
    if answer.strip().lower() == "q":
        raise SystemExit(0)


temporary = TemporaryDirectory(prefix="dix-roba-control-review-")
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

    confirm(1, "Inspect the seed and enter the Loom")
    print("seed:")
    pprint(seed, indent=4, sort_dicts=True)
    references = execute(seed)
    print("entry:", references[0]["object_id"])
    show(references)

    confirm(2, "Follow the basic connection")
    connection = pick(references, "connection")
    references = execute(connection["value"], connection["object_id"])
    print("basic targets:", [item["object_id"] for item in references])
    show(references)
    daemon = pick(references, "daemon")

    confirm(3, "Follow the daemon target")
    references = execute(daemon["value"], daemon["object_id"])
    print("target:", daemon["object_id"])
    print("resolver:", references[0]["object_id"])
    show(references)
    daemon_connect = pick(references, "connect")

    confirm(4, "Resolve the stopped daemon")
    stopped = execute(daemon_connect["value"], daemon_connect["object_id"])
    print("stopped offers:", [item["object_id"] for item in stopped])
    show(stopped)

    confirm(5, "Start the daemon")
    start_attempted = True
    connection = pick(
        execute(pick(stopped, "start")["value"], "start"),
        "connection",
    )
    token = connection["value"]["control_token"]
    print("capability:", connection["object_id"], type(token).__name__, bool(token))
    print("capability fields:", sorted(connection["value"]))
    show([connection])

    confirm(6, "Resolve the capability connection targets")
    targets = execute(connection["value"], connection["object_id"])
    print("targets:", [item["object_id"] for item in targets])
    show(targets)
    daemon = pick(targets, "daemon")
    control = pick(targets, "control")

    confirm(7, "Follow the Control target")
    control_references = execute(control["value"], control["object_id"])
    print("control offers:", [item["object_id"] for item in control_references])
    show(control_references)
    control_connect = pick(control_references, "connect")

    confirm(8, "Discover an empty Context inventory")
    contexts = execute(control_connect["value"], control_connect["object_id"])
    print("empty contexts:", contexts)
    show(contexts)

    confirm(9, "Create zeta and alpha as native test fixtures")
    environment = {
        "ROBA_RUNTIME_ROOT": seed["runtime_root"],
        "ROBA_LOGS_ROOT": seed["logs_root"],
    }
    control_api = RobaClient(
        env=environment,
        timeout=seed["timeout"],
    ).control(
        locator=f"unix:{connection['value']['control_socket']}",
        token=token,
    )
    zeta_created = control_api.context_create(context_id="zeta", name="Zeta")
    alpha_created = control_api.context_create(context_id="alpha", name="Alpha")
    print("created fixtures:", zeta_created["context_id"], alpha_created["context_id"])

    confirm(10, "Discover multiple Context references through Loom")
    contexts = execute(control_connect["value"], control_connect["object_id"])
    print("context refs:", [item["object_id"] for item in contexts])
    print("contexts:", [item["value"]["context_id"] for item in contexts])
    show(contexts)

    confirm(11, "Inspect one exact Context target")
    selected = contexts[0]
    print("selected context:", selected["value"]["context_id"])
    print("selected fields:", sorted(selected["value"]))
    print("selected target:", selected["value"]["target"])
    print("selected locator:", selected["value"]["context_locator"])
    forbidden = {"owner_token", "state", "instances", "tokens", "sockets", "access"}
    print("forbidden fields present:", sorted(forbidden & set(selected["value"])))
    show([selected])

    confirm(12, "Follow the terminal Context target")
    terminal = execute(selected["value"], selected["object_id"])
    print("terminal:", terminal)
    show(terminal)

    confirm(13, "Reuse the daemon branch and inspect status")
    daemon_connect = pick(execute(daemon["value"], daemon["object_id"]), "connect")
    running = execute(daemon_connect["value"], daemon_connect["object_id"])
    print("running offers:", [item["object_id"] for item in running])
    show(running)
    status = pick(running, "status")
    daemon_status = pick(execute(status["value"], status["object_id"]), "daemon_status")
    print("status:", daemon_status["object_id"], daemon_status["value"]["contexts"])
    show([daemon_status])

    confirm(14, "Stop the daemon and discard the capability")
    stop = pick(running, "stop")
    connection = pick(execute(stop["value"], stop["object_id"]), "connection")
    start_attempted = False
    print("after stop:", connection["object_id"], sorted(connection["value"]))
    print("control token retained:", "control_token" in connection["value"])
    show([connection])

    confirm(15, "Destroy the DIX graph and temporary workspace")
finally:
    print("\nCLEANUP")
    if start_attempted and composition_created:
        try:
            cleanup_connection = pick(execute(seed), "connection")
            cleanup_daemon = pick(
                execute(
                    cleanup_connection["value"],
                    cleanup_connection["object_id"],
                ),
                "daemon",
            )
            cleanup_connect = pick(
                execute(cleanup_daemon["value"], cleanup_daemon["object_id"]),
                "connect",
            )
            cleanup_offers = execute(
                cleanup_connect["value"], cleanup_connect["object_id"]
            )
            cleanup_stops = [
                item for item in cleanup_offers if item["object_id"] == "stop"
            ]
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
        raise ExceptionGroup("ROBA Control walkthrough cleanup failed", cleanup_errors)
''')
```

The two native `context_create` calls are fixture setup, not exposed Loom operations. Loom projects
only public Context metadata into exact Context target values. No owner token, Context state,
instance inventory, token inventory, or socket inventory is exposed. `context` is terminal in this
slice. Invalid, unreachable, or stale Control authority raises the provider error instead of being
reported as an empty Context inventory.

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

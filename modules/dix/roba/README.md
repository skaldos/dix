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
- `dix/roba/loom` is the only ROBA Loom entry. It combines daemon lifecycle with recursive native
  Store, Data and target-bound Connections views. Direct token-based Context and Instance
  connections inventory public token/socket principals and create exact target-bound token or
  tokenless socket connections. Existing token records remain terminal because their one-time
  secret cannot be reconstructed. Store and Data also accept the exact tokenless socket variants.

The modeled State composition still accepts exactly one of `context_id` (Owner from the
DIX registry) or explicit `access`, plus a relative owner-local model path. Direct
State access also accepts tokenless sockets, but its full-model `set` needs Read.

## Follow recursive ROBA Store, Data and Connections in a Python REPL

<!-- ROBA_CONNECTION_LOOM_REPL -->

`dix/roba/loom` is the single in-process ROBA Loom entry. A basic connection offers only
`daemon`; a running capability connection offers `daemon`, `store`, and `data`. Direct token-based
Context and Instance connections additionally offer `connections`; tokenless capability-socket
connections deliberately offer only `store` and `data`. Store traverses native topology, Data
exposes only key operations allowed by the authenticated native principal, and Connections
inventories or creates principals for exactly the selected Context or Instance. The common rhythm
is `connection -> store|data|connections -> connect`.

The walkthrough's `follow` function is deliberately domain-blind: it knows only `execute` and the
closed `object_id`/`description`/`value` reference shape. The surrounding review script chooses
references and fills their returned values. It imports no ROBA client class. Existing principals,
new principal creation and the resulting usable connections all travel through the same Loom.

Start a clean Python REPL with `uv run --frozen --extra roba --extra dev python` and paste this
single expression. The walkthrough pauses before every effect. Press **Enter** to continue or
enter **q** to stop; the `finally` block always stops a started daemon, destroys the DIX
compositions, unloads the modules, and removes the temporary workspace. Diagnostic output is
English in both language variants so that the executable proof stays byte-identical. The
walkthrough deliberately prints its ephemeral credentials so that every connection can be
inspected during this local test. Do not paste its output into shared logs or documentation:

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


def show(references):
    for index, reference in enumerate(references):
        if tuple(reference) != ("object_id", "description", "value"):
            raise RuntimeError("Loom reference violates its closed public contract")
        print(f"  [{index}] {reference['object_id']} — {reference['description']}")
        pprint(reference["value"], indent=4, sort_dicts=True)


step_number = 0


def confirm(title):
    global step_number
    step_number += 1
    print()
    print(f"STEP {step_number:02d} — {title}")
    print("Press ENTER to execute, or q to stop and clean up:")
    answer = input("> ")
    print()
    if answer.strip().lower() == "q":
        raise SystemExit(0)


temporary = TemporaryDirectory(prefix="d56-")
root = Path(temporary.name)
registry = create_core_component_registry()
modules = registry.require("module", ModuleComponent)
compositions = registry.require("composition", CompositionComponent)
loaded = []
created = []
start_attempted = False
cleanup_errors = []
seed = {
    "daemon_id": "review",
    "runtime_root": str(root / "runtime"),
    "logs_root": str(root / "logs"),
    "timeout": 5.0,
}

try:
    for module_id in ("dix/state", "dix/cli", "dix/norn", "dix/roba"):
        modules.load_module(first_party_module_path(module_id), module_id=module_id)
        loaded.append(module_id)
    loom = compositions.create_instance(
        CompositionInstanceSpec("roba_loom", "dix/roba/loom", {}, root),
        owner_scope_id="manual-review",
    )
    created.append("roba_loom")
    execute = loom.api.require("execute")

    # This is the entire domain-blind consumer. It knows only the public reference keys.
    def follow(reference, **changes):
        if tuple(reference) != ("object_id", "description", "value"):
            raise RuntimeError("invalid Loom reference")
        value = reference["value"]
        if changes:
            if not isinstance(value, dict):
                raise TypeError("only mapping values can be filled")
            value = {**value, **changes}
        return execute(value, reference["object_id"])

    def effect(title, reference, **changes):
        confirm(title)
        result = follow(reference, **changes)
        show(result)
        return result

    def data_offers(connection_reference):
        data = pick(follow(connection_reference), "data")
        connect = pick(follow(data), "connect")
        return follow(connect)

    def connection_inventory(connection_reference):
        connections = pick(follow(connection_reference), "connections")
        connect = pick(follow(connections), "connect")
        return follow(connect)

    def create_scoped(title, parent, object_id, connection_id, **capabilities):
        form = pick(connection_inventory(parent), object_id)
        return pick(
            effect(
                title,
                form,
                connection_id=connection_id,
                name=connection_id.replace("-", " ").title(),
                **capabilities,
            ),
            "connection",
        )

    def connection_for(secret, *, instance_id=None):
        value = {
            "context_id": context["value"]["context_id"],
            "context_locator": context["value"]["context_locator"],
            "token": secret,
            "timeout": context["value"]["timeout"],
        }
        if instance_id is not None:
            value["instance_id"] = instance_id
        return {
            "object_id": "connection",
            "description": "Use one explicitly delegated native ROBA connection.",
            "value": value,
        }

    confirm("Enter the Loom through one basic connection")
    connection = pick(execute(seed), "connection")
    print("entry:", connection["object_id"])
    show([connection])

    daemon = pick(follow(connection), "daemon")
    daemon_connect = pick(follow(daemon), "connect")
    stopped = follow(daemon_connect)
    print("stopped offers:", [item["object_id"] for item in stopped])

    start_attempted = True
    capability = pick(effect("Start the daemon", pick(stopped, "start")), "connection")
    targets = follow(capability)
    print("targets:", [item["object_id"] for item in targets])

    store_connect = pick(follow(pick(targets, "store")), "connect")
    contexts = follow(store_connect)
    context = pick(
        effect(
            "Create Context project",
            pick(contexts, "create"),
            context_id="project",
            name="Project",
        ),
        "connection",
    )
    owner_access = {
        "context_locator": context["value"]["context_locator"],
        "token": context["value"]["token"],
    }

    context_store = pick(follow(context), "store")
    instance_inventory = follow(pick(follow(context_store), "connect"))
    child = pick(
        effect(
            "Create Instance work with nested initial State",
            pick(instance_inventory, "create"),
            instance_id="work",
            name="Work",
            state={"nested": {"items": [1, 2]}, "plain": 7},
        ),
        "connection",
    )

    print("direct context targets:", [item["object_id"] for item in follow(context)])
    print("direct instance targets:", [item["object_id"] for item in follow(child)])

    scoped_context_token = create_scoped(
        "Create target-bound Context token connection",
        context,
        "create_token",
        "pair",
        read=True,
        write=True,
    )
    print("created token connection has secret:", "token" in scoped_context_token["value"])
    scoped_context_socket = create_scoped(
        "Create target-bound Context socket connection with the same public ID",
        context,
        "create_socket",
        "pair",
        read=True,
        write=True,
    )
    print("created socket connection has token:", "token" in scoped_context_socket["value"])
    scoped_instance_token = create_scoped(
        "Create target-bound Instance token connection",
        child,
        "create_token",
        "ip",
        read=True,
        write=True,
    )
    scoped_instance_socket = create_scoped(
        "Create target-bound Instance socket connection with the same public ID",
        child,
        "create_socket",
        "ip",
        read=True,
        write=True,
    )

    current_context_inventory = connection_inventory(context)
    print(
        "context connection inventory:",
        [
            (item["object_id"], item["value"].get("id", item["value"].get("record", {}).get("id", "")))
            for item in current_context_inventory
        ],
    )
    existing_token = next(
        item for item in current_context_inventory
        if item["object_id"] == "token" and item["value"]["id"] == "pair"
    )
    print("existing token has secret:", "token" in existing_token["value"])
    print("existing token terminal:", follow(existing_token))
    existing_socket = next(
        item for item in current_context_inventory
        if item["object_id"] == "socket" and item["value"]["record"]["id"] == "pair"
    )
    reused_socket = pick(follow(existing_socket), "connection")
    print(
        "existing socket connection reused:",
        reused_socket["value"] == scoped_context_socket["value"],
    )
    print(
        "tokenless socket targets:",
        [item["object_id"] for item in follow(reused_socket)],
    )
    print(
        "instance connection inventory:",
        [
            (item["object_id"], item["value"].get("id", item["value"].get("record", {}).get("id", "")))
            for item in connection_inventory(child)
        ],
    )

    scoped_context_token_data = data_offers(scoped_context_token)
    effect(
        "Write through the newly created Context token connection",
        pick(scoped_context_token_data, "write"),
        key="scoped-token",
        value={"usable": True},
    )
    scoped_context_socket_data = data_offers(reused_socket)
    socket_readback = pick(
        effect(
            "Read through the existing tokenless Context socket connection",
            pick(scoped_context_socket_data, "read"),
            key="scoped-token",
        ),
        "value",
    )
    print("socket readback:", socket_readback["value"])
    scoped_instance_token_data = data_offers(scoped_instance_token)
    instance_readback = pick(
        effect(
            "Read through the newly created Instance token connection",
            pick(scoped_instance_token_data, "read"),
            key="nested",
        ),
        "value",
    )
    print("scoped instance readback:", instance_readback["value"])
    scoped_instance_socket_data = data_offers(scoped_instance_socket)
    effect(
        "Write through the new tokenless Instance socket connection",
        pick(scoped_instance_socket_data, "write"),
        key="scoped-socket",
        value=11,
    )
    confirm("Verify that adding a token to a capability-socket connection is rejected")
    try:
        data_offers(
            {
                "object_id": "connection",
                "description": "Deliberately invalid token-at-socket probe.",
                "value": {
                    **reused_socket["value"],
                    "token": scoped_context_token["value"]["token"],
                },
            }
        )
    except Exception as error:
        print("expected token-at-socket rejection:", type(error).__name__)
    else:
        raise RuntimeError("token-at-socket connection unexpectedly succeeded")

    owner_data = data_offers(context)
    print("owner context offers:", [item["object_id"] for item in owner_data])
    effect(
        "Write atomic Context Data",
        pick(owner_data, "write"),
        key="atomic",
        value=7,
    )
    effect(
        "Write nested Context Data",
        pick(owner_data, "write"),
        key="nested",
        value={"items": [1, {"ok": True}]},
    )
    listed = pick(effect("List Context keys without values", pick(owner_data, "list")), "keys")
    print("context keys only:", listed["value"])
    nested = pick(
        effect("Read nested Context Data", pick(owner_data, "read"), key="nested"),
        "value",
    )
    print("nested value:", nested["value"])

    context_ro = create_scoped(
        "Create Context read-only principal", context, "create_token", "context-ro", read=True
    )["value"]["token"]
    context_wo = create_scoped(
        "Create Context write-only principal", context, "create_token", "context-wo", write=True
    )["value"]["token"]
    instance_ro = create_scoped(
        "Create Instance read-only principal", child, "create_token", "instance-ro", read=True
    )["value"]["token"]
    instance_wo = create_scoped(
        "Create Instance write-only principal", child, "create_token", "instance-wo", write=True
    )["value"]["token"]
    instance_rw = create_scoped(
        "Create Instance read-write principal",
        child,
        "create_token",
        "instance-rw",
        read=True,
        write=True,
    )["value"]["token"]

    delegated = {
        "context-ro": connection_for(context_ro),
        "context-wo": connection_for(context_wo),
        "instance-ro": connection_for(instance_ro, instance_id="work"),
        "instance-wo": connection_for(instance_wo, instance_id="work"),
        "instance-rw": connection_for(instance_rw, instance_id="work"),
    }
    rights = {
        name: [item["object_id"] for item in data_offers(reference)]
        for name, reference in delegated.items()
    }
    print("rights matrix:", rights)

    context_ro_offers = data_offers(delegated["context-ro"])
    ro_keys = pick(effect("List through Context read-only", pick(context_ro_offers, "list")), "keys")
    print("read-only keys:", ro_keys["value"])

    context_wo_offers = data_offers(delegated["context-wo"])
    effect(
        "Write through Context write-only without readback",
        pick(context_wo_offers, "write"),
        key="write-only",
        value={"accepted": True},
    )
    effect(
        "Delete through Context write-only",
        pick(context_wo_offers, "delete"),
        key="write-only",
    )

    instance_ro_offers = data_offers(delegated["instance-ro"])
    instance_nested = pick(
        effect(
            "Read nested Instance Data through Instance-only read",
            pick(instance_ro_offers, "read"),
            key="nested",
        ),
        "value",
    )
    print("instance nested value:", instance_nested["value"])

    instance_wo_offers = data_offers(delegated["instance-wo"])
    effect(
        "Write through Instance write-only without Context read",
        pick(instance_wo_offers, "write"),
        key="write-only",
        value=["submitted"],
    )
    effect(
        "Delete through Instance write-only",
        pick(instance_wo_offers, "delete"),
        key="write-only",
    )

    instance_rw_offers = data_offers(delegated["instance-rw"])
    stale_right = pick(instance_rw_offers, "read")
    confirm("Revoke the Instance read-write principal")
    # Principal mutation intentionally remains outside the Connections Loom. This direct
    # native workhorse call exists only to prove that a previously selected request goes stale.
    token_mutation = compositions.create_instance(
        CompositionInstanceSpec("token_mutation", "dix/roba/token", {}, root),
        owner_scope_id="manual-review",
    )
    created.append("token_mutation")
    token_mutation.api.require("access")(
        context_access=owner_access, token_id="instance-rw",
        read=[], write=[], manage=[], grant=[],
    )
    confirm("Verify that the revoked read request is rejected")
    try:
        follow(stale_right, key="plain")
    except Exception as error:
        print("expected revoked-access rejection:", type(error).__name__)
    else:
        raise RuntimeError("revoked request unexpectedly succeeded")

    stale_key = pick(instance_ro_offers, "read")
    owner_child_data = data_offers(child)
    effect("Delete the Instance key selected by a stale request", pick(owner_child_data, "delete"), key="plain")
    confirm("Verify that the stale key read is rejected")
    try:
        follow(stale_key, key="plain")
    except Exception as error:
        print("expected stale-key rejection:", type(error).__name__)
    else:
        raise RuntimeError("stale key unexpectedly succeeded")

    capability_store_children = follow(store_connect)
    capability_data_connect = pick(follow(pick(targets, "data")), "connect")
    capability_data_children = follow(capability_data_connect)
    store_project = next(
        item for item in capability_store_children
        if item["object_id"] == "connection" and item["value"].get("context_id") == "project"
    )
    data_project = next(
        item for item in capability_data_children
        if item["object_id"] == "connection" and item["value"].get("context_id") == "project"
    )
    context_store_children = follow(pick(follow(context), "store"))
    # The selected Store target still needs its explicit connect edge.
    context_store_children = follow(pick(context_store_children, "connect"))
    store_work = next(
        item for item in context_store_children
        if item["object_id"] == "connection" and item["value"].get("instance_id") == "work"
    )
    data_work = next(
        item for item in owner_data
        if item["object_id"] == "connection" and item["value"].get("instance_id") == "work"
    )
    print("context Store/Data equal:", store_project["value"] == data_project["value"])
    print("instance Store/Data equal:", store_work["value"] == data_work["value"])

    child_store_connect = pick(follow(pick(follow(child), "store")), "connect")
    child_delete = pick(follow(child_store_connect), "delete")
    context = pick(effect("Delete Instance work through Store", child_delete), "connection")

    contexts = follow(store_connect)
    selected = next(
        item for item in contexts
        if item["object_id"] == "connection" and item["value"].get("context_id") == "project"
    )
    selected_store_connect = pick(follow(pick(follow(selected), "store")), "connect")
    context_delete = pick(follow(selected_store_connect), "delete")
    capability = pick(effect("Delete Context project through Store", context_delete), "connection")

    daemon = pick(follow(capability), "daemon")
    running = follow(pick(follow(daemon), "connect"))
    connection = pick(effect("Stop the daemon", pick(running, "stop")), "connection")
    start_attempted = False
    print("after stop:", connection["object_id"], sorted(connection["value"]))
    print("control token retained:", "control_token" in connection["value"])

    confirm("Destroy the DIX graph and temporary workspace")
finally:
    print("\nCLEANUP")
    if start_attempted and "roba_loom" in created:
        try:
            cleanup_connection = pick(execute(seed), "connection")
            cleanup_daemon = pick(follow(cleanup_connection), "daemon")
            cleanup_offers = follow(pick(follow(cleanup_daemon), "connect"))
            cleanup_stops = [item for item in cleanup_offers if item["object_id"] == "stop"]
            if cleanup_stops:
                follow(cleanup_stops[0])
                print("  daemon stopped")
        except Exception as error:
            cleanup_errors.append(error)
    for instance_id in reversed(created):
        try:
            compositions.destroy_instance("manual-review", instance_id)
            print(f"  composition destroyed: {instance_id}")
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
        raise ExceptionGroup("ROBA Data walkthrough cleanup failed", cleanup_errors)
''')
```

Successful Store effects return only canonical surviving connections. Data `list` returns a
sorted keys-only terminal reference; `read` and `write` return one arbitrary terminal value; and
`delete` returns only the deleted key. Write performs no readback. Discovery and effects are
re-evaluated at the selected step, so stale or revoked authority and stale keys fail at the native
boundary. Data deletion never changes Context or Instance topology. Connections discovery returns
public records in deterministic token/socket order followed by the two create forms. Token create
returns its secret only in the newly created in-memory connection; later inventory cannot recover
it. Socket create and existing sockets return tokenless connections that derive their authority
solely from the capability-socket locator.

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

### Value-free enumeration

`dix/roba/data.keys()` uses native `ContextApi.keys()` and never loads a State/snapshot.
`dix/roba/instance.list()` returns only `id`, `name`, `created_at`, `updated_at`, sorted by ID.
This is an intentional narrowing: use the explicit snapshot operation when State is required.
There is no legacy alias, old-server snapshot fallback, or owner/environment fallback.
The public ROBA Loom requests, Object IDs and references stay unchanged. Instance metadata
listing still requires Context read/owner and exposes only natively visible Instances.
The Instance CLI remains create/snapshot/delete; no new CLI list command is introduced.

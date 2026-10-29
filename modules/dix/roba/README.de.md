# dix/roba

Optionaler DIX-Adapter fuer das eigenstaendige ROBA. Module explizit in der Reihenfolge
`dix/state`, `dix/cli`, `dix/norn`, `dix/roba` laden. DIX-Core, Norn-Core,
State-Core und ROBA werden von diesem Adapter nicht geaendert.

[English](README.md)

## Isolierten Daemon starten

Aus dem DIX-Checkout mit benachbartem, gepinntem ROBA-Checkout:

```sh
uv sync --frozen --extra roba --extra dev
uv run --frozen --extra roba python -m dix.bootstrap build \
  examples/launchers/dix_roba.toml --output /tmp/dix-roba-cli.py --replace
export DIX_ROBA_RUNTIME_ROOT="${XDG_RUNTIME_DIR:?}/dix-roba"
export DIX_ROBA_LOGS_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/dix-roba/logs"
uv run --frozen --extra roba python /tmp/dix-roba-cli.py managed start --daemon_id work
```

`managed start` erzeugt **nur** Daemon und `dix.control`, keinen Daten-Context.
Alternativ einen rohen `daemon start` per `control bootstrap --control_locator
id:work --control_token CONTROL_TOKEN` anbinden. `control credentials` liest die
Bootstrap-Credentials ueber den administrativen Root-Capability-Socket. Ein bereits
laufender Daemon wird nicht still uebernommen. `daemon status/stop` bleiben separat.

```sh
uv run --frozen --extra roba python /tmp/dix-roba-cli.py context create \
  --daemon_id work --context_id sample
uv run --frozen --extra roba python /tmp/dix-roba-cli.py context list --daemon_id work
uv run --frozen --extra roba python /tmp/dix-roba-cli.py context credentials \
  --daemon_id work --context_id sample
```

`context create` liefert `context_locator`, den einmaligen `owner_token` und den
scoped `credential_socket`. DIX haelt den erzeugten Owner in einer Registry-Instanz
in `dix.control`; der Socket darf nur seine zugehoerige Instanz lesen. `context list`
zeigt nur oeffentliche ROBA-Metadaten. `context credentials` braucht eine bereits
vorhandene DIX-Registry und beschafft keinen fremden Owner nachtraeglich.

## Instanztopologie, direkte Daten und native Principals

Ein konkreter absoluter `unix:`-Context-Locator mit nichtleerem Token **oder** ein
Capability-Socket-Locator ohne `--token` ist noetig. Kein geerbter ROBA-Token,
Instanz-Scope oder Control-Zugang dient als Fallback. Die folgenden Werte sind
Platzhalter; echte Secrets gehoeren weder in Doku noch in geteilte Command-Logs.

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

`data get` gibt genau einen JSON-Wert aus, auch `null` und Strings mit Anfuehrungszeichen.
`data set` parst **einen** JSON-Wert vor dem Write: String, Zahl, Boolean, Liste,
Objekt und null. Direktes `data set/delete` ist jeweils genau eine native Key-Operation
**ohne vorheriges Lesen**. `--instance_id EXISTING_ID` waehlt den State einer
vorhandenen Instanz. Die direkte Daten-API erzeugt keine Instanz und kennt weder
Modell-Patch noch Teilpfad-Mutation.

`instance create` nutzt die native ROBA-Topologie und braucht `manage` auf
`context`. Optionales `--name` hat `--instance_id` als Default; `--state_json`
nimmt genau **ein initiales JSON-Objekt** (Default `{}`). Ungueltiges JSON,
Listen, Skalare, `NaN` und andere nicht-endliche Zahlen scheitern vor der
Remote-Erzeugung. `instance snapshot` braucht `read` auf `instance:ID`, nicht
Context-weites Read. `instance delete` braucht `manage` auf `context` **oder**
`instance:ID`. Das native Ergebnis enthaelt `deleted` und `revoked_from`:
Grants fuer genau diese Instanzressource verschwinden aus Tokens und Sockets,
die Principals und andere Rechte bleiben. Erzeugung derselben ID stellt die
Grants nicht wieder her. Create vergibt selbst keine Tokens, Sockets oder
Rechte. Alle drei Operationen verwenden nur den expliziten Token- oder
tokenlosen Capability-Socket-Zugang, ohne Control-/Owner-Fallback oder
impliziten State-Scope.

`token` und `socket` haben je `create`, `list`, `info`, `access`, `delete`.
`--read`, `--write`, `--manage`, `--grant` sind wiederholbare Optionen fuer native
Ressourcen `context` und `instance:ID`. `access` **ersetzt** die gesamte ACL;
nicht angegebene Rechte entfallen. Write impliziert kein Read. ROBA prueft
Owner-/Grant-Grenzen unveraendert. `token create` gibt das Secret einmal aus;
`list/info` koennen es nicht rekonstruieren. `socket create` liefert den Socketpfad.
DIX fuehrt keine zweite Credential-Ablage.

Ein Token am Capability-Socket wird von ROBA abgewiesen. Write-only kann setzen und
loeschen, aber nicht lesen; Read-only darf nicht schreiben. Anders als die direkte
Key-API validiert `dix/roba/state` ein Vollmodell und liest vor dem Schreiben
geaenderter Felder den aktuellen State: Es benoetigt Read **und** Write und ist
nicht atomar.

## Kompositionen und Norn

- `dix/roba/control`: `bootstrap`, `credentials`; Control bleibt die einzige
  Context-Erzeugungsautoritaet. `dix/roba/context`: `create`, `list`, `credentials`
  plus technische Konfiguration.
- `dix/roba/context_access`: `resolve({context_locator, token})` und
  `from_context(context_id)`. Token `null` ist fuer Capability-Sockets zulaessig.
  Der direkte Resolver fragt Control nicht.
- `dix/roba/instance`: natives `create/snapshot/delete` in einem Context;
  initiales `state` muss ein JSON-Objekt sein. `dix/roba/data`: natives
  `get/set/delete` fuer einen Key. `dix/roba/token` und `dix/roba/socket` exponieren
  native Principal-Operationen. Jede Domain-Composition besitzt ihre Request-Strands,
  ihren Operations-Knot, `execute`, direkte Workhorse-Funktionen und `handle_*`-Grenzen.
- Domain-`execute` verarbeitet vorhandene bekannte Felder in Spec-Reihenfolge;
  unbekannte Root-Felder bleiben unbeachtet. Fruehere Effekte werden bei spaeterem
  Fehler nicht rueckgaengig gemacht. Direkte Funktionen behalten ihre expliziten
  Request- und Fehlervertraege.
- Apps `daemon`, `managed`, `control`, `context`, `instance`, `data`, `token`, `socket`
  werden in `dix/roba/cli` zusammengesetzt. Die CLI bleibt argumentbasiert;
  `--value_json` kodiert einen Datenwert und `--state_json` ein initiales Instanzobjekt.
- `dix/roba/loom` ist der einzige ROBA-Loom-Einstieg. Er vereint Daemon-Lifecycle mit rekursiven
  nativen Store-, Data- und targetgebundenen Connections-Blicken. Direkte tokenbasierte Context-
  und Instance-Connections inventarisieren oeffentliche Token-/Socket-Principals und erzeugen
  exakte targetgebundene Token- oder tokenlose Socket-Connections. Vorhandene Token-Records
  bleiben terminal, weil ihr einmaliges Secret nicht rekonstruierbar ist. Store und Data
  akzeptieren auch die exakten tokenlosen Socket-Varianten.

Die modellierte State-Komposition akzeptiert weiterhin exakt `context_id` (Owner aus
der DIX-Registry) **oder** explizites `access` plus relativen owner-lokalen Modellpfad.
Der direkte State-Zugang erlaubt auch tokenlose Sockets; das Vollmodell-`set`
braucht dennoch Read.

## Rekursiven ROBA-Store, Data und Connections in einer Python-REPL verfolgen

<!-- ROBA_CONNECTION_LOOM_REPL -->

`dix/roba/loom` ist der einzige In-Process-Einstieg in den ROBA-Loom. Eine Basic-Connection bietet
nur `daemon`; eine laufende Capability-Connection bietet `daemon`, `store` und `data`. Direkte
tokenbasierte Context- und Instance-Connections bieten zusaetzlich `connections`; tokenlose
Capability-Socket-Connections bewusst nur `store` und `data`. Store durchlaeuft die native
Topologie, Data exponiert nur die Key-Operationen des authentifizierten Principals und Connections
inventarisiert oder erzeugt Principals exakt fuer den gewaehlten Context oder die gewaehlte
Instance. Der gemeinsame Rhythmus lautet `connection -> store|data|connections -> connect`.

Die Funktion `follow` des Walkthroughs ist bewusst fachlich blind: Sie kennt nur `execute` und die
geschlossene Reference-Form `object_id`/`description`/`value`. Das umgebende Review-Skript waehlt
References und befuellt deren zurueckgegebene Werte. Es importiert keine ROBA-Clientklasse.
Vorhandene Principals, neue Principal-Erzeugung und die daraus entstandenen nutzbaren Connections
laufen durch denselben Loom.

Eine saubere Python-REPL mit `uv run --frozen --extra roba --extra dev python` starten und diesen
einen Ausdruck einfuegen. Der Walkthrough pausiert vor jeder Wirkung. **Enter** setzt fort, **q**
bricht ab; der `finally`-Block stoppt einen gestarteten Daemon immer, zerstoert beide DIX-
Compositions, entlaedt die Module und entfernt den temporaeren Workspace. Die Diagnoseausgabe ist
in beiden Sprachvarianten Englisch, damit der ausfuehrbare Beleg byte-identisch bleibt. Der
Walkthrough gibt seine ephemeren Credentials bewusst aus, damit sich in diesem lokalen Test jede
Connection vollstaendig pruefen laesst. Die Ausgabe darf nicht in geteilte Logs oder Dokumentation
kopiert werden:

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

Erfolgreiche Store-Wirkungen geben nur kanonische ueberlebende Connections zurueck. Data `list`
gibt eine sortierte terminale Keys-only-Reference zurueck; `read` und `write` genau einen
beliebigen terminalen Wert; `delete` nur den geloeschten Key. Write fuehrt keinen Readback aus.
Discovery und Wirkungen werden beim ausgewaehlten Schritt neu bewertet. Stale oder widerrufene
Authority und stale Keys scheitern daher an der nativen Grenze. Data-Delete veraendert niemals
die Context- oder Instance-Topologie. Connections-Discovery liefert oeffentliche Records in
deterministischer Token-/Socket-Reihenfolge, gefolgt von den beiden Create-Formen. Token-Create
liefert sein Secret nur in der neu erzeugten In-Memory-Connection; spaeteres Inventar kann es nicht
rekonstruieren. Socket-Create und vorhandene Sockets liefern tokenlose Connections, deren
Authority ausschliesslich aus dem Capability-Socket-Locator stammt.

## Grenzen

Der administrative Root-Socket ist eine Capability zum Lesen der Control-Credentials.
Dateisystemzugriff darauf schuetzen. Owner-/Token-Secrets und explizite `--token`-
Argumente sind in Terminalausgaben, Shell-History und moeglicherweise Prozesslisten
sichtbar; nicht an fremde Nutzer oder Run-Logs geben. Keine Token-Persistenz,
automatische Rekonstruktion, Rollenvergabe, Proxy, Migration laufender Alpha-Daemons
oder UI in diesem Slice. Uebergang auf einem frischen Daemon testen.

Context-Registrierung umfasst mehrere ROBA-Calls. DIX kompensiert nur Ressourcen,
deren Erzeugung es sicher kennt; ein Fehlschlag vor der Ownership-Antwort kann
ein unbekanntes Ergebnis haben. Keine verteilte Transaktion, Crash-Recovery oder
Concurrent-Writer-Garantie.

```sh
uv run --frozen --extra roba python /tmp/dix-roba-cli.py daemon stop --daemon_id work
```

### Enumeration ohne Value-Transport

`dix/roba/data.keys()` verwendet nativ `ContextApi.keys()`, keinen State/Snapshot.
`dix/roba/instance.list()` liefert nur `id`, `name`, `created_at`, `updated_at`, nach ID sortiert.
Das ist eine bewusste Verengung: State verlangt eine explizite Snapshotoperation. Es gibt keinen
Legacyalias, Snapshot-Fallback fuer alte Server oder Owner-/Environment-Fallback. Oeffentliche
ROBA-Loom-Requests, Object-IDs und References bleiben unveraendert. Die Metadatenliste verlangt
weiterhin Context-Read/Owner und zeigt nur nativ sichtbare Instances. Die Instance-CLI bleibt
create/snapshot/delete; es entsteht kein neues CLI-Listkommando.

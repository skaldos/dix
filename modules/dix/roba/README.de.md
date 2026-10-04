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
- `dix/roba/loom` ist der einzige ROBA-Loom-Einstieg. Er vereint Daemon-Lifecycle mit
  einem rekursiven nativen Store: Control-Authority loest Contexts auf, direkte Context-Authority
  Instances; alle Kinder bleiben sparse wiederverwendbare Connections.

Die modellierte State-Komposition akzeptiert weiterhin exakt `context_id` (Owner aus
der DIX-Registry) **oder** explizites `access` plus relativen owner-lokalen Modellpfad.
Der direkte State-Zugang erlaubt auch tokenlose Sockets; das Vollmodell-`set`
braucht dennoch Read.

## Den rekursiven ROBA-Store in einer Python-REPL verfolgen

<!-- ROBA_CONNECTION_LOOM_REPL -->

`dix/roba/loom` ist der einzige In-Process-Einstieg fuer den ROBA-Loom. Eine Basis-Connection
bietet nur `daemon`; eine laufende Capability-Connection bietet `daemon` und `store`. Jede
Store-faehige Connection folgt demselben Rhythmus: `connection -> store -> connect`. Control-
Authority loest native Context-Stores auf, direkte Context-Authority native Instance-Stores.
Vorhandene Kinder erscheinen als `connection`-References; `create` und `delete` bleiben getrennte
Wirkungen. Der Walkthrough verwendet nur die oeffentliche Loom-Funktion `execute` und den
abgeschlossenen Reference-Vertrag `object_id`/`description`/`value`. Er importiert keine ROBA-
Clientklasse und gibt keinen Credential-Wert aus.

Eine saubere Python-REPL mit `uv run --frozen --extra roba --extra dev python` starten und diesen
einzelnen Ausdruck einfuegen. Der Walkthrough pausiert vor jedem extern relevanten Schritt. Mit
**Enter** geht es weiter, mit **q** wird abgebrochen; der `finally`-Block stoppt einen gestarteten
Daemon und entfernt den temporaeren Graphen in jedem Fall. Alle Diagnoseausgaben sind englisch
und jeder Tokenwert wird durch `<redacted>` ersetzt:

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

Context-Create liefert die einmalige native Owner-Capability als exakte direkte Context-Connection;
es erzeugt weder `dix.control` noch Registry-Instanz oder Credential-Socket. Instance-Create
liefert dieselben direkten Elternfelder plus `instance_id`. Erfolgreiche Deletes liefern nur ihre
kanonische ueberlebende Elternconnection. Inventar, Wirkungen, Authority-Fehler, Kollisionen und
stale References werden beim gewaehlten Schritt erneut durch den Provider bewertet; ein verbotener
Request erscheint nie als leeres Inventar oder fehlender Store.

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

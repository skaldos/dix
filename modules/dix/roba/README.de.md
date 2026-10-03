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
  Der direkte Resolver fragt Control nicht. `dix/roba/context_access_strand`
  bietet dieselbe explizite Grenze ueber Norn.
- `dix/roba/instance`: natives `create/snapshot/delete` in einem Context;
  initiales `state` muss ein JSON-Objekt sein. `dix/roba/data`: natives
  `get/set/delete` fuer einen Key; `dix/roba/token` und
  `dix/roba/socket`: native Principal-Operationen. Direkte Kompositionsnutzung
  benoetigt nur den expliziten Zugang, keine CLI.
- `dix/roba/{context,instance,data,token,socket}_operations`: owner-lokale Knots mit
  bekannten Request-Strands und exponierten `handle_*`-Funktionen. Direkte
  Handler-Aufrufe werden ebenfalls validiert. `execute` verarbeitet vorhandene
  bekannte Felder in Spec-Reihenfolge; unbekannte Root-Felder bleiben unbeachtet.
  Fruehere Effekte werden bei spaeterem Fehler nicht rueckgaengig gemacht.
- Apps `daemon`, `managed`, `control`, `context`, `instance`, `data`, `token`, `socket`
  werden in `dix/roba/cli` zusammengesetzt. Die CLI ist argumentbasiert; kein
  generisches JSON-Requestfile ist noetig. `--value_json` kodiert nur **einen**
  Datenwert, `--state_json` nur **ein** initiales Instanzobjekt.

Die modellierte State-Komposition akzeptiert weiterhin exakt `context_id` (Owner aus
der DIX-Registry) **oder** explizites `access` plus relativen owner-lokalen Modellpfad.
Der direkte State-Zugang erlaubt auch tokenlose Sockets; das Vollmodell-`set`
braucht dennoch Read.

## Den Daemon-Loom in einer Python-REPL verfolgen

`dix/roba/daemon_loom` ist eine In-Process-Composition und keine CLI. Sie exponiert nur
`execute(value, object_id=None)`. Beide Formen liefern geschlossene Dictionaries mit exakt
`object_id`, `description` und `value`; der Wert ist der vollstaendige Input fuer einen
ausgewaehlten Folgeaufruf. Eine saubere Python-REPL aus dem Repository starten:

```sh
uv run --frozen --extra roba --extra dev python
```

Den folgenden einzelnen `exec(...)`-Ausdruck einfuegen. Er laedt jedes Modul explizit, nutzt eine
isolierte temporaere Runtime, gibt keinen Credential-Wert aus, folgt jedem Lifecycle-Schritt durch
Loom-References und garantiert sichtbares Cleanup in `finally`:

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

Der Connection-Wert enthaelt die einmalige Control-Capability im Speicher. Das Beispiel prueft nur,
dass sie ein nichtleerer String ist, und gibt ihren Wert nie aus. Loom persistiert, redigiert,
wiederholt oder rekonstruiert diese Capability nicht.

## Den Connection-zentrierten ROBA-Loom in einer Python-REPL verfolgen

<!-- ROBA_CONNECTION_LOOM_REPL -->

`dix/roba/loom` ist der breitere In-Process-Einstieg auf dem unveraenderten Daemon-Loom. Eine
Basis-Connection bietet nur `daemon`; eine laufende Capability-Connection bietet `daemon` und
`control`. Der Weg `control -> connect` entdeckt die aktuell sichtbaren Contexts und liefert pro
Context eine geschlossene `context`-Reference, sortiert nach `context_id`. Die native Control-API
wird unten nur zum Erzeugen zweier Testobjekte verwendet. Discovery, Auswahl, terminaler
Wiederaufruf, Lifecycle-Cleanup und alle ausgegebenen Resultate laufen ueber die oeffentliche
Loom-Funktion `execute`. Capability-Werte bleiben im Speicher und werden nie ausgegeben.

Dieselbe oben gezeigte saubere Python-REPL starten und diesen einzelnen Ausdruck einfuegen. Der
Walkthrough pausiert vor jedem extern relevanten Schritt. Mit **Enter** geht es weiter, mit **q**
wird abgebrochen; der `finally`-Block stoppt einen gestarteten Daemon und entfernt den temporaeren
Graphen in jedem Fall. Alle Diagnoseausgaben sind englisch und jeder Tokenwert wird durch
`<redacted>` ersetzt:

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

Die beiden nativen `context_create`-Aufrufe dienen nur dem Testaufbau und sind keine exponierten
Loom-Operationen. Loom projiziert ausschliesslich oeffentliche Context-Metadaten in exakte
Context-Zielwerte. Weder Owner-Token noch Context-State, Instanz-, Token- oder Socket-Inventar
werden exponiert. `context` ist in diesem Slice terminal. Ungueltige, nicht erreichbare oder stale
Control-Authority erzeugt den Providerfehler, statt als leerer Context-Bestand zu erscheinen.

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

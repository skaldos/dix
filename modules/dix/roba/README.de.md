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

## Direkte Daten und native Principals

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
```

`data get` gibt genau einen JSON-Wert aus, auch `null` und Strings mit Anfuehrungszeichen.
`data set` parst **einen** JSON-Wert vor dem Write: String, Zahl, Boolean, Liste,
Objekt und null. Direktes `data set/delete` ist jeweils genau eine native Key-Operation
**ohne vorheriges Lesen**. `--instance_id EXISTING_ID` waehlt den State einer
vorhandenen Instanz. Die API erzeugt keine Instanz und kennt weder Modell-Patch
noch Teilpfad-Mutation.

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
- `dix/roba/data`: natives `get/set/delete` fuer einen Key; `dix/roba/token` und
  `dix/roba/socket`: native Principal-Operationen. Direkte Kompositionsnutzung
  benoetigt nur den expliziten Zugang, keine CLI.
- `dix/roba/{context,data,token,socket}_operations`: owner-lokale Knots mit
  bekannten Request-Strands und exponierten `handle_*`-Funktionen. Direkte
  Handler-Aufrufe werden ebenfalls validiert. `execute` verarbeitet vorhandene
  bekannte Felder in Spec-Reihenfolge; unbekannte Root-Felder bleiben unbeachtet.
  Fruehere Effekte werden bei spaeterem Fehler nicht rueckgaengig gemacht.
- Apps `daemon`, `managed`, `control`, `context`, `data`, `token`, `socket`
  werden in `dix/roba/cli` zusammengesetzt. Die CLI ist argumentbasiert; kein
  generisches JSON-Requestfile ist noetig. `--value_json` kodiert nur **einen**
  Datenwert.

Die modellierte State-Komposition akzeptiert weiterhin exakt `context_id` (Owner aus
der DIX-Registry) **oder** explizites `access` plus relativen owner-lokalen Modellpfad.
Der direkte State-Zugang erlaubt auch tokenlose Sockets; das Vollmodell-`set`
braucht dennoch Read.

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

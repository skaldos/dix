# dix/roba

Optionaler DIX-Adapter fuer das eigenstaendige ROBA. Module explizit in dieser Reihenfolge laden:
`dix/state`, `dix/cli`, `dix/norn`, `dix/roba`. Kein Autoloading, keine Aenderung am ROBA-/DIX-Core.

[English](README.md)

## Start und Zugang

Aus einem DIX-Checkout mit benachbartem ROBA-Checkout:

```sh
uv sync --extra roba --extra dev
uv run --extra roba python -m dix.bootstrap build examples/launchers/dix_roba.toml \
  --output /tmp/dix-roba.py --replace
export DIX_ROBA_RUNTIME_ROOT="${XDG_RUNTIME_DIR:?}/dix-roba"
export DIX_ROBA_LOGS_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/dix-roba/logs"
uv run --extra roba python /tmp/dix-roba.py managed start \
  --daemon_id work --manager_id sway-mgm --context_id sway
```

Das Ergebnis liefert `manager.manager_socket` als `unix:`-Locator und `assignment.assignment_id`.
Exakt diese Werte verwenden, keine Default-Pfade raten:

```sh
uv run --extra roba python /tmp/dix-roba.py manager list --daemon_id work
uv run --extra roba python /tmp/dix-roba.py manager get --daemon_id work --assignment_id ASSIGNMENT_ID
uv run --extra roba python /tmp/dix-roba.py access from_manager \
  --manager_socket 'unix:/der/zurueckgegebene/credentials.sock' --assignment_id ASSIGNMENT_ID
```

Der letzte Aufruf gibt **bewusst ein Secret aus**. Der Manager-Socket ist ein privilegierter
Credential-Zugang, kein normaler Daten-Lesesocket. Wer ihn nutzen darf, erhaelt die Rechte der
hinterlegten Zugaenge. Socket und Ausgabe nicht ungewollt teilen oder loggen. `manager list/get`
liefern keine Secrets. `manager credentials --assignment_id ID --daemon_id work` ist ein weiterer
expliziter privilegierter Abruf.

Ohne manager_id erzeugt Start mit context_id nur den registrierten Datencontext; ohne beide IDs
nur Daemon und DIX-Control. Nur manager_id erzeugt nur den Manager. Vorhandene Daemons werden
nicht still uebernommen. Fuer sie Control explizit bootstrapen und die Einzeloperationen nutzen.

## Explizite Requests

JSON etwa als `manager-request.json` speichern:

```json
{
  "create": {"manager_id": "reader-mgm"},
  "assign": {
    "manager_id": "reader-mgm", "context_id": "sway",
    "access_kind": "token", "capabilities": ["read"]
  }
}
```

```sh
uv run --extra roba python /tmp/dix-roba.py manager apply --daemon_id work --file manager-request.json
```

Knot-Reihenfolge: `create`, `create_context`, `assign`, `rebind`, `detach`. Fehlende bekannte und
unbekannte Root-Felder werden uebersprungen. Bekannte Requests werden validiert. Ein spaeter Fehler
nimmt fruehere Feldwirkungen nicht zurueck; kein automatisches Weiterreichen von Ergebnissen.

- create: manager_id, optional name.
- create_context: manager_id, context_id, optional name/access_kind/capabilities.
- assign: wie create_context ohne name, fuer bereits zentral registrierten Context.
- rebind: assignment_id und manager_id; vorhandenen Zugang beim neuen Manager hinterlegen.
- detach: assignment_id; Projektion entfernen, zentralen Record und gueltigen Token behalten.

Default owner verwendet den vorhandenen Owner-Token ohne capabilities. token benoetigt eine
nichtleere Liste aus read/write/manage/grant fuer Ressource **context**. write schliesst read ein;
manage erlaubt Lifecycle, grant ist Delegationsautoritaet. Keine automatische Vererbung auf
Instanzen. Owner ist kein vergebbares ACL-Flag. Eine zweite aktive Manager/Context-Zuordnung
scheitert statt still zu ersetzen.

```json
{"rebind": {"assignment_id": "ZURUECKGEGEBENE_ID", "manager_id": "neuer-manager"}}
```

Den neuen Manager explizit vorher erzeugen. Ein geloeschter alter Manager blockiert rebind nicht;
andere Verbindungs-/Rechtefehler werden nicht als Abwesenheit behandelt. Rebind erzeugt weder
Datencontext noch Token und widerruft keine bereits ausgegebenen Zugriffe. Keine automatische
Rekonstruktion oder Loeschkaskade.

## Kompositionen

- context_access: resolve({context_locator, token}), from_control(context_id),
  from_manager(manager_socket, assignment_id). Direktzugang mit absolutem Unix-Locator;
  keine ambienten ROBA-Token-/Scope-Werte und kein Fallback zum Owner.
- context_access_strand: execute(value) fuer denselben Zugang durch Norn-Grenzen.
- manager: direkte Fachfunktionen plus list/get/credentials/get_config/set_config.
- management: execute(value), einzelne validierende Request-Handler und set_config fuer den
  darunterliegenden Manager. Unmittelbarer Owner bindet Strands und Handler, kein globaler Dispatch.
- manager_request: operation ist explizite lokale Config fuer einen bekannten Request-Typ;
  Requestdaten laden keinen Code. Verwendung unter eigenen lokalen Aliasen ist moeglich.
- state: exakt context_id oder access={context_locator, token}, dazu bisheriger relativer
  Modellpfad. Optional positiver timeout (Default 5). Vollmodell-get/set bleibt bestehen;
  geaenderte Modellfelder werden sequenziell geschrieben, nicht atomar.

Alle IDs besitzen Prefix dix/roba/. Manager-Instanz per set_config mit daemon_id/runtime_root/
logs_root/timeout konfigurieren. Defaults: default, ~/.roba/runtime, ~/.roba/logs, 5.
DIX_ROBA_RUNTIME_ROOT und DIX_ROBA_LOGS_ROOT sind gemeinsame explizite Defaults; benannte
App-Parameter haben Vorrang. Kein Lesen von roba.toml oder beliebigen geerbten ROBA_*-Werten.

## Ownership und Grenzen

Control behaelt Owner-Credentials in den bestehenden Registry-Instanzen. Manager-Metadaten und
Zuordnungen liegen als getrennte praefixierte Context-State-Keys; diese kollidieren nicht mit
legitimen Context-IDs im Instanz-Namensraum. Jede Zuordnung hat eine eigene UUID-basierte ID und
einen eigenen Record. Manager projizieren Zugaenge unter dieser ID; ihr Socket liest diesen State.
Daemon-Ende verwirft diese Daten, es gibt keine neue Persistenz.

Eingeschraenkte Zuordnungen bekommen normalerweise eigene Tokens pro Manager. Gespeicherte Rechte
sind kein garantierter Live-Stand bei externen Aenderungen. Detach behaelt Credentials absichtlich.
Endgueltiges Vergessen und Widerruf sind separate Folgefunktionen. Direkte Konsumenten bleiben
beim Managerverlust lauffaehig, solange ihr Daten-ROBA lebt. Cross-Daemon-Verwaltung ist hier
nicht belegt; direkter Locator-Konsum ist nicht an den Manager-Daemon gebunden.

Validierung erfolgt vor Writes, danach gibt es bestmoegliche Kompensation eigener versuchter
Writes bei Exceptions. Cleanup-Fehler nennen Schritte ohne Secrets. **Keine Transaktion,
Crash-Recovery oder Multiwriter-Garantie.** Manager-Verwaltung in V0 nicht nebenlaeufig mutieren.
Teilfehler koennen Reste hinterlassen; gemeldete Schritte pruefen. Vorhandene/wiederverwendete
Tokens und fremde Contexts sind nie Ziele der Bereinigung.

Scheitert die erste Context-Erzeugung, bevor DIX die Ownership-Antwort erhaelt, kann das Ergebnis
unbekannt sein. DIX loescht keinen Context allein deshalb, weil dessen ID jetzt existiert: Er
koennte fremd sein. Explizit ueber Control pruefen. Spaetere Registrierungsfehler nach erhaltener
Erzeugungsantwort bereinigen dagegen den bekannt neu besessenen Context.


```sh
uv run --extra roba python /tmp/dix-roba.py daemon stop --daemon_id work
```

Nur den eigenen Daemon stoppen. VisiData, tmux, Exec und fachliche Instanzverwaltung folgen separat.

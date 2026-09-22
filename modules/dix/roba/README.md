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

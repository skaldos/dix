# dix/roba

Optional DIX adapter for the independent ROBA package. Load modules explicitly, in order:
`dix/state`, `dix/cli`, `dix/norn`, `dix/roba`. No autoloading, no ROBA/DIX-Core changes.

[Deutsch](README.de.md)

## Start and use a workspace's access

Run from a DIX checkout with the neighboring ROBA checkout (see the repository README):

```sh
uv sync --extra roba --extra dev
uv run --extra roba python -m dix.bootstrap build examples/launchers/dix_roba.toml \
  --output /tmp/dix-roba.py --replace
export DIX_ROBA_RUNTIME_ROOT="${XDG_RUNTIME_DIR:?}/dix-roba"
export DIX_ROBA_LOGS_ROOT="${XDG_STATE_HOME:-$HOME/.local/state}/dix-roba/logs"
uv run --extra roba python /tmp/dix-roba.py managed start \
  --daemon_id work --manager_id sway-mgm --context_id sway
```

The result contains `manager.manager_socket` (a `unix:` locator) and
`assignment.assignment_id`. Use those exact returned values, not a guessed default path:

```sh
uv run --extra roba python /tmp/dix-roba.py manager list --daemon_id work
uv run --extra roba python /tmp/dix-roba.py manager get --daemon_id work --assignment_id ASSIGNMENT_ID
uv run --extra roba python /tmp/dix-roba.py access from_manager \
  --manager_socket 'unix:/the/returned/credentials.sock' --assignment_id ASSIGNMENT_ID
```

The last command **intentionally returns a secret**. The Manager socket is a credential-reading
capability, not an ordinary data reader. Its callers receive the target rights of the stored
credentials. Keep it and command output away from unintended users and logs. `manager list/get`
return metadata only; `manager credentials --assignment_id ID --daemon_id work` is another
explicit privileged credential retrieval.

Without `manager_id`, `managed start --context_id NAME` creates a registered data Context only.
Without either optional ID it retains daemon + DIX-Control startup. `manager_id` alone creates
only the Manager. Existing daemons are not silently adopted by start. Use the standalone Manager
operations below after explicitly bootstrapping Control on an existing daemon.

## Explicit management requests

Save a JSON file, for example `manager-request.json`, then call:

```sh
uv run --extra roba python /tmp/dix-roba.py manager apply --daemon_id work --file manager-request.json
```

```json
{
  "create": {"manager_id": "reader-mgm"},
  "assign": {
    "manager_id": "reader-mgm",
    "context_id": "sway",
    "access_kind": "token",
    "capabilities": ["read"]
  }
}
```

Knot order is `create`, `create_context`, `assign`, `rebind`, `detach`. Missing known fields and
unknown root fields are ignored; each present known request is validated. Failure in a later field
does not undo earlier fields. Results do not feed subsequent fields automatically.

- `create`: `manager_id`, optional `name`.
- `create_context`: `manager_id`, `context_id`, optional `name`, `access_kind`, `capabilities`.
- `assign`: same without `name`, for an already centrally registered Context.
- `rebind`: `assignment_id`, `manager_id`; reuse the existing token and target with a new Manager.
- `detach`: `assignment_id`; remove projection, retain the central record and valid token.

Owner access is the default and uses the original owner token, with no capabilities list.
For a restricted access select `token` and a nonempty list of `read`, `write`, `manage`, `grant`.
These are rights on **context**, not automatically all its Instances. Write implies read;
manage permits lifecycle operations, grant permits delegating resource access. Owner is not an
assignable ACL flag. A second active Manager/Context pair fails; no silent replacement.

```json
{"rebind": {"assignment_id": "RETURNED_ID", "manager_id": "new-manager"}}
```

Create `new-manager` explicitly first. A deleted old Manager does not prevent rebind, but other
connection/permission failures do. Rebind neither creates a data Context/token nor revokes access
already handed to consumers. No automatic reconstruction or cascaded deletion is implemented.

## Composition interfaces

- `dix/roba/context_access`: `resolve({context_locator, token})`, `from_control(context_id)`,
  `from_manager(manager_socket, assignment_id)`. Direct absolute Unix locators only in this ROBA
  version. Direct consumers ignore ambient ROBA token/scope variables and never fall back to owner.
- `dix/roba/context_access_strand`: `execute(value)`, the same access through Norn boundaries.
- `dix/roba/manager`: above direct functions plus `list`, `get`, `credentials`, `get_config`,
  `set_config`. Configure daemon/runtime/log/timeout using `set_config` for this instance.
- `dix/roba/management`: `execute(value)` and individually callable validated request handlers;
  `set_config` binds this graph's Manager. Its Knot uses immediate-owner aliases only.
- `dix/roba/manager_request`: a local `operation` config chooses one known request shape, not
  request-selected code. Reuse it under different local aliases.
- `dix/roba/state`: config chooses exactly one of `context_id` or
  `access = { context_locator = "unix:/absolute/context.sock", token = "..." }`, plus the existing
  owner-local model path. Optional positive `timeout` defaults to 5. Full-model get/set is unchanged;
  changed model fields are written sequentially, not atomically.

Configuration defaults: `daemon_id=default`, `runtime_root=~/.roba/runtime`,
`logs_root=~/.roba/logs`, `timeout=5`. `DIX_ROBA_RUNTIME_ROOT` / `DIX_ROBA_LOGS_ROOT` supply explicit
shared defaults; named application arguments override them. `roba.toml` and arbitrary inherited
`ROBA_*` variables do not configure the DIX administration workflow.

## Ownership, storage and limitations

Control retains Context owner credentials in its existing registry Instances. Technical Manager
metadata and assignment records use separate prefixed **Context state keys**, avoiding collisions
with any legal Context ID in the Instance namespace. Each assignment has a UUID-based ID and its
own record. Manager state projects accesses under the assignment ID; its socket reads this state.
Nothing here persists across daemon termination.

Restricted assignments normally create separate tokens for separate Managers. Central records
keep assigned rights, **not a live rights authority** if another caller later changes the token.
Detach keeps central credentials intentionally. Permanent forgetting and revocation are separate
future operations. Losing a Manager does not invalidate direct consumer tokens while the data
ROBA survives. Manager and data placement is not inherently parent/child; cross-daemon
administration is not covered by this slice, direct locator consumption is independent.

Operations validate before writes, then compensate their own attempted writes on ordinary
exceptions. Cleanup failures identify steps without printing secrets. This is **not** a transaction,
crash recovery, distributed synchronization or concurrent-writer guarantee. Do not concurrently
mutate Manager administration in this version. A failed call can leave partial state; inspect
its reported steps. Existing/reused tokens and foreign Contexts are never compensation targets.


If initial Context allocation fails before its ownership response reaches DIX, its outcome may
be unknown. DIX does not delete a Context merely because that ID now exists: it could be foreign.
Inspect it explicitly through Control. Later registration failures after a received creation
response do compensate the known newly owned Context.

Stop only your owned daemon:

```sh
uv run --extra roba python /tmp/dix-roba.py daemon stop --daemon_id work
```

VisiData, tmux, execution runtimes and public Instance management are later independent slices.

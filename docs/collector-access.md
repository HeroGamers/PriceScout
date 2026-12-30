# Collector access for self-hosters

Every registered collector is public by default. Put operator configuration in the ignored `data/` directory, readable only by the service account. Never serve this directory. Keep plugin code trusted. These controls limit HTTP clients, and local processes with filesystem access can still read the data.

## Configure collectors

Create `data/collectors.toml` before importing private data. Use the complete ID, including quotes around dotted names. Include only the examples you need.

```toml
[collectors."dk.kvickly"]
disabled = true

[collectors."dk.localshop"]
groups = ["family", "friends"]

[collectors."dk.abc"]
replace = true
groups = ["family"]
```

Any listed group grants access. Unlisted collectors remain public. Empty group lists, unknown IDs, duplicate registrations and missing replacements stop publication. Disabling skips collection and inclusion. Discovery still imports trusted modules. Rules apply to registered collectors only. Independent feeds such as flyers and barcode checks can still report the same retailer.

For a patch, add a Python file to [the collector paths](../backend/packages/collectors/README.md#external-collectors). For example, change the built-in cache age while keeping its parser.

```python
from dataclasses import replace
from pricescout_collectors import COLLECTORS as builtins

PRICESCOUT_API = 1
COLLECTORS = {"dk.abc": replace(builtins["dk.abc"], max_age_days=2)}
```

Alternatively export your own implementation with that ID. Only one external replacement per built-in is allowed. It uses a separate cache under `data/plugins/dk.abc/`. Run a live collection to populate a new cache. For an external collector, change its configured checkout to replace it.

Run from `backend/` with the same collector paths as the importer.

```sh
uv run --locked --extra agents pricescout --policy ../data/collectors.toml collectors
uv run --locked --extra agents python catalog.py --cached
```

The importer automatically reads the policy. The standalone CLI takes it explicitly and lists restricted sources for the operator. Rebuild whenever the policy changes. A mismatch returns HTTP 503 until publication. To reset, explicitly use an empty `[collectors]` table and rebuild.

## Grant access

From the repository root, use the self-hosting launcher.

```sh
./pricescout user add alice --group family --group friends
```

Omit `--group` to enter comma-separated groups interactively. Enter the password twice at the hidden prompts. For automation, pipe one password line from a secret manager to `./pricescout user add alice --group family --password-stdin`. Passwords in command arguments are rejected.

The command creates or updates `data/users.toml` with a [scrypt](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) hash. Existing usernames are rejected. Accounts work immediately with the running API. The password stays valid until changed. To reset it, run `uv run --locked --extra agents python access.py` in `backend/` and replace only that user's hash in the file.

```toml
[users.alice]
password_hash = "REPLACE_WITH_GENERATED_HASH"
groups = ["family"]
```

To replace all memberships, list every group the user should retain. The following command grants Alice access to `friends` and `staff` and removes any other memberships.

```sh
./pricescout user set-groups alice --group friends --group staff
```

At least one group is required. Existing sessions use the new memberships on their next request. Reload an open shopping page to fetch the updated catalogue.

Use one API worker and HTTPS. Terminate TLS directly or use a trusted reverse proxy that overwrites forwarded headers and keeps the origin private. Plain HTTP is supported only on loopback for development. The HTTP LAN bridge is for anonymous browsing.

Visit `/login` directly to sign in and `/logout` to sign out. No navigation links appear. The browser uses a Secure, HttpOnly, SameSite=Lax session cookie. Without a users file these pages return 404. Group edits apply on the next request. Changing the password hash or deleting the user revokes access. Sessions expire after 12 hours or a server restart. Login is limited to 12 attempts per minute across the instance.

API clients can POST JSON to `/login` with `username` and `password`. Use the returned `access_token` in `Authorization: Bearer <token>`. POST JSON `{}` to `/logout` with that header to revoke it. The local MCP process accepts the same token via `PRICESCOUT_TOKEN`. Use a separate process per trusted user. Keep tokens out of URLs and logs.

## Publication boundaries

Restricted offers live in `data/restricted.json`. Authorized searches and catalogue downloads include those current offers. Shared historical archives, offline exports and immutable catalogue URLs contain public data only. Private offers have only their current observation. Existing tabs, saved shopping state and downloaded files can retain information after logout. Use separate browser profiles on shared devices.

Before tightening access to previously public data, stop public traffic, rebuild, purge shared caches and review historical archives. Use a fresh data directory if old records are sensitive. Previously downloaded public data cannot be revoked. Configure [cache bypass](cloudflare.md) before enabling login behind a CDN.

# PriceScout on NixOS

Import the [module](../nix/pricescout.nix) from the PriceScout flake. For local testing, add a Git checkout as an input to your host flake, replacing the example path. For a shared configuration use a Git URL that all builders can read. The flake lock pins the application revision.

```nix
inputs.pricescout.url = "git+file:///home/hero/code/openprices";
```

Include `inputs.pricescout.nixosModules.default` in your host's `modules` list or in `imports` if the host receives `inputs` via `specialArgs`. The module builds the package with the host's nixpkgs. Set `services.pricescout.package = inputs.pricescout.packages.${pkgs.stdenv.hostPlatform.system}.default;` to use PriceScout's own nixpkgs pin.

## Local service

```nix
services.pricescout.enable = true;
```

Open [localhost:8765](http://localhost:8765). The service binds to IPv4 loopback. It leaves web servers and firewall rules alone. A first import starts automatically if `dk.gz` is missing. Expect a temporary HTTP 503 until publication. Initial collection can take over an hour. Subsequent refreshes run daily at 10:00 Copenhagen time, independently of the API.

```sh
systemctl status pricescout.service
systemctl list-timers 'pricescout-*'
sudo journalctl -fu pricescout-refresh
sudo systemctl start --no-block pricescout-refresh
```

## Public site

```nix
services.pricescout = {
  enable = true;
  url = "https://pricescout.herogamers.dev";
};
```

Use a direct HTTPS origin without a trailing slash. The `oci-vps` host already uses Caddy. Review source permissions before enabling public access. Verify DNS, including IPv6 if applicable, and allow inbound TCP 80 and 443 in the host and provider firewalls. Keep the application port private.

| `proxy` | With a public URL |
| --- | --- |
| `"auto"` (default) | Reuses enabled nginx or Caddy. Enables Caddy on a host with neither. Requires an explicit choice if both are enabled. |
| `"caddy"` | Configures a Caddy virtual host with automatic HTTPS. |
| `"nginx"` | Configures nginx with HTTPS redirection and ACME. Configure ACME contact details and accept its terms in your host configuration. |
| `null` | Leaves the HTTPS proxy to the operator. |

The supplied proxies preserve the public Host and overwrite `CF-Connecting-IP` with the direct peer address for rate limiting. Use the same behavior on an external loopback proxy. For [Cloudflare Tunnel](cloudflare.md), use `proxy = null;` and point the tunnel to the configured port (8765 by default). Keep authenticated requests out of shared caches. The public URL determines the share origin.

## Optional settings

Public installations with scheduled collection offer opt-in Web Push. To hide it set `services.pricescout.notifications.enable = false;`. The packaged Node worker runs only after a successful live publication with active subscriptions. It skips cached builds and previews. VAPID keys are generated locally on first use. Protect `private/shopping.sqlite` inside the service data directory and exclude it from public exports, logs and support bundles. Restoring the same key preserves active registrations. No application secrets belong in Nix expressions or the store.

```nix
services.pricescout = {
  port = 8765;
  dataDir = "/var/lib/pricescout/data";
  usersFile = config.sops.secrets.pricescout-users.path;
  collectors = {
    browser = true;
    etilbudsavis = true;
    schedule = "*-*-* 10:00:00 Europe/Copenhagen";
    extraPaths = [ "/opt/collectors/shop" ];
    disabled = [ "dk.abc" ];
    restrictions."dk.myshop" = [ "family" ];
    environmentFile = "/run/secrets/pricescout-collector-env";
  };
};
```

- The service owns the dedicated data directory. Back it up, including SQLite history and account configuration. Never serve it through a web server. Set `collectors.enable = false;` for an externally maintained catalogue.
- Enable `collectors.browser` to install Chromium for browser-based feeds. Only load trusted code from system-readable locations outside home directories. External uv projects use separate environments in `/var/cache/pricescout/environments` and may download their own locked dependencies.
- Enable `collectors.etilbudsavis` for direct [weekly offers](etilbudsavis.md) from all supported chains on the refresh service. It defaults to off. To select a subset, set `PRICESCOUT_ETILBUDSAVIS=rema1000,lidl` in the collector environment file instead. After a refresh, check `/api/v1/sources` for the `etilbudsavis` feed and any collection failures.
- For a replacement, add its implementation to `extraPaths` and list the built-in ID in `collectors.replacements`. Choose either Nix collector rules or a local `collectors.toml`. Combining the two fails closed. Refresh after changing rules. To reset the last rule, follow the [explicit reset procedure](collector-access.md). Rules cover registered collectors only. Independent feeds and historical exports require separate review when withdrawing data.
- Without `usersFile`, run `sudo -u pricescout pricescout-user add alice --group family` or `sudo -u pricescout pricescout-user set-groups alice --group friends`. With `usersFile`, manage the [account file](collector-access.md) externally. Systemd loads a credential at startup, so restart the API after rotating it. Keep secrets out of Nix expressions.

## Build, test and upgrade

```sh
nix build --no-link
nix flake check
```

The flake targets x86-64 and ARM64 Linux. The package builds the static site from the npm lock and installs Python 3.13 wheels from the base dependency tree in `backend/uv.lock`. Changes to the npm lock can require updating `npmDepsHash` in [package.nix](../nix/package.nix). The NixOS VM check uses a synthetic import and contacts no retailers.

Update the PriceScout input in your host flake and deploy through your normal NixOS workflow. Rolling back a system generation restores the application code. Data remains in the configured directory.

For migration from the earlier archive module, replace `domain` with `url`, move `browserCollectors` to `collectors.browser`, and remove `archive`. The prior data directory is still the default. Set `port = 8766;` if external clients depend on the old port. There is no longer a preparation service or runtime application build.

## Remote MCP

Set `services.pricescout.mcp.enable = true;` alongside the HTTPS `services.pricescout.url` to serve [read-only MCP tools](local-api.md#remote-clients) at `/mcp`. The default is off. Keep the existing proxy and exclude this route from CDN caching. No extra listener or firewall rule is needed.

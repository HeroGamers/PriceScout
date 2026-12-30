# PriceScout on NixOS with Caddy

The [NixOS module](../nix/pricescout.nix) runs a single API worker on IPv4 loopback, serves the SvelteKit build through FastAPI and schedules a separate daily import. Caddy handles TLS. No Cloudflare account, tunnel or public application port is needed.

## Prepare a release

From a clean PriceScout checkout, archive only the committed application files. The archive excludes the working database, credentials, personal settings and local dependencies.

```sh
git archive --format=tar --output=../pricescout.tar HEAD backend frontend shared
sha256sum ../pricescout.tar
```

Transfer the archive through your usual secure deployment channel. Verify the checksum on the VPS and install it as a root-owned file readable by the service at `/opt/pricescout.tar`. Keep the archive available across reboots. Only deploy trusted code. The service runs build scripts as the unprivileged `pricescout` account.

Copy `nix/pricescout.nix` alongside the host's NixOS configuration. For the `oci-vps` flake host, add it under `nixos/oci-vps/`, include it in Git so the flake sees it, and merge these settings into the existing configuration.

```nix
{
  imports = [ ./pricescout.nix ];
  services.pricescout = {
    enable = true;
    domain = "pricescout.herogamers.dev";
    browserCollectors = true;
  };
}
```

The optional Chromium dependency enables browser-based retailer integrations. Disable it for a smaller closure. The default `port` is 8766. The existing host Caddy module already allows TCP 80 and 443. Check OCI ingress separately. Verify the VPS address before creating DNS records. Only publish an AAAA record if IPv6 works. Use direct DNS with no proxy in front of Caddy.

Evaluate the host with `just check-host oci-vps` in the dotfiles checkout before activation. Keep TLS and public traffic off until you have reviewed source permissions and configured any private collectors. Use a staging hostname or block public ingress during setup.

## First start

On activation, `pricescout-prepare.service` builds the release with Python 3.13, uv and Node 24 on the host architecture. Allow outbound access to package registries. It reuses completed builds when the archive and runtime paths match. The API returns an uncached 503 while the first catalogue is missing.

The persistent state is in `/var/lib/pricescout/data/`. Configure [collector access](collector-access.md) there before the first import. For external collectors, use a root-owned `/etc/pricescout/environment` with systemd environment assignments. The importer can write to existing projects under `/var/lib/pricescout/plugins/` for their uv environments. Home directories are hidden.

```sh
sudo systemctl status pricescout-prepare pricescout
sudo systemctl start --no-block pricescout-refresh
sudo journalctl -fu pricescout-refresh
systemctl list-timers pricescout-refresh.timer
```

The first collection can take over an hour. Subsequent refreshes run daily at 10:00 Copenhagen time. Failed imports leave the prior catalogue available unless an access policy change requires rebuilding. Back up the data directory including SQLite history and account configuration. Never expose this directory through Caddy.

Check the local API on the VPS before inviting visitors.

```sh
curl -fsS -H 'Host: pricescout.herogamers.dev' -H 'CF-Connecting-IP: 127.0.0.1' \
  http://127.0.0.1:8766/api/v1/info
curl -fsS https://pricescout.herogamers.dev/api/v1/info
```

Caddy [overwrites the upstream header](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy) used for rate limiting with the [direct peer address](https://caddyserver.com/docs/caddyfile/concepts). Uvicorn ignores forwarded headers. Keep the loopback port private. The vhost disables access logging and uses no shared response cache.

For account management on the host, run the installed CLI as the service user.

```sh
cd /var/lib
sudo -u pricescout /var/lib/pricescout/current/backend/.venv/bin/python \
  /var/lib/pricescout/current/backend/user_cli.py add alice --group family
```

## Upgrade or roll back

Wait for any active refresh to finish. Keep the previous archive, install the new one under a temporary filename in `/opt`, then rename it over `/opt/pricescout.tar`. Restart `pricescout-prepare.service` and check `pricescout.service`. The API follows the preparation restart. If a build fails, restore the previous archive and start both units again. Code rollback does not roll back data. Review old builds in `/var/lib/pricescout/releases/` and versioned public exports in `data/published/` when budgeting disk space.

To withdraw a source, suspend public access while reviewing all feeds for that retailer. Disable the relevant registered collectors, rerun the refresh and check public search, history and exports. Review old archives and any downstream caches. Changing one collector cannot recall prior downloads or remove independent feeds.

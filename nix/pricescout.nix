# Import this file into a NixOS host. Only the module goes in the Nix store.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.services.pricescout;
  state = "/var/lib/pricescout";
  backend = "${state}/current/backend";
  python = "${backend}/.venv/bin/python";
  origin = "https://${cfg.domain}";
  port = toString cfg.port;
  common = {
    User = "pricescout";
    Group = "pricescout";
    UMask = "0077";
    NoNewPrivileges = true;
    PrivateTmp = true;
    ProtectSystem = "strict";
    ProtectHome = true;
    ProtectKernelTunables = true;
    ProtectKernelModules = true;
    ProtectControlGroups = true;
    ReadWritePaths = [ "${state}/data" ];

  };
  tools = with pkgs; [
    python313
    uv
    nodejs_24
  ];
  env = {
    HOME = state;
    UV_PYTHON = "${pkgs.python313}/bin/python3.13";
    UV_PYTHON_DOWNLOADS = "never";
    PYTHONDONTWRITEBYTECODE = "1";
    SSL_CERT_FILE = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
    LD_LIBRARY_PATH = lib.makeLibraryPath [ pkgs.stdenv.cc.cc.lib ];
  };
  prepared = [ "pricescout-prepare.service" ];
in
{
  options.services.pricescout = {
    enable = lib.mkEnableOption "PriceScout with a direct HTTPS Caddy proxy";
    domain = lib.mkOption { type = lib.types.strMatching "[a-z0-9-]+(\\.[a-z0-9-]+)+"; };
    port = lib.mkOption {
      type = lib.types.port;
      default = 8766;
    };
    archive = lib.mkOption {
      type = lib.types.str;
      default = "/opt/pricescout.tar";
      description = "Absolute path to a trusted git archive on the host.";
    };
    browserCollectors = lib.mkEnableOption "Chromium for the optional browser collectors";
  };

  config = lib.mkIf cfg.enable {
    users.groups.pricescout = { };
    users.users.pricescout = {
      isSystemUser = true;
      group = "pricescout";
      home = state;
    };
    systemd.tmpfiles.rules = [
      "d ${state} 0700 pricescout pricescout -"
      "d ${state}/data 0700 pricescout pricescout -"
    ];
    services.caddy.enable = true;
    services.caddy.virtualHosts."${cfg.domain}" = {
      logFormat = null;
      extraConfig = ''
        request_body {
          max_size 64KiB
        }
        reverse_proxy 127.0.0.1:${port} {
          header_up CF-Connecting-IP {remote_host}
        }
      '';
    };

    systemd.services.pricescout-prepare = {
      description = "Build the locked PriceScout release on the target architecture";
      after = [ "network-online.target" ];
      wants = [ "network-online.target" ];
      path = tools ++ [
        pkgs.gnutar
        pkgs.coreutils
        pkgs.bash
      ];
      environment = env;
      serviceConfig = common // {
        Type = "oneshot";
        RemainAfterExit = true;
        WorkingDirectory = state;
        ReadWritePaths = [ state ];
        TimeoutStartSec = "30min";
      };
      script = ''
        set -euo pipefail
        archive=${lib.escapeShellArg cfg.archive}
        # Pin the open file even if an operator replaces the archive mid-build.
        exec 3< "$archive"
        key=$( { sha256sum /proc/self/fd/3; echo "${pkgs.python313} ${pkgs.nodejs_24} ${pkgs.uv}"; } | sha256sum | cut -d' ' -f1)
        mkdir -p releases data .cache
        if ! test -f "releases/$key/.ready"; then
          mkdir -p "releases/$key"
          cd "releases/$key"
          tar --extract --file=- --no-same-owner backend frontend shared <&3
          ln -sfnT "${state}/data" data
          (cd backend && uv sync --locked --no-dev)
          (cd frontend && npm ci --no-audit --no-fund && npm run build)
          test -s frontend/build/index.html
          test -s frontend/build/portable.template
          (cd backend && PRICESCOUT_PUBLIC_ORIGIN=${lib.escapeShellArg origin} .venv/bin/python -c 'import main')
          touch .ready
          cd ../..
        fi
        ln -sfnT "releases/$key" current.next
        mv -Tf current.next current
      '';
    };

    systemd.services.pricescout = {
      description = "PriceScout API and website";
      wantedBy = [ "multi-user.target" ];
      requires = prepared;
      after = prepared;
      partOf = prepared;
      environment = env // {
        PRICESCOUT_PUBLIC_ORIGIN = origin;
      };
      serviceConfig = common // {
        WorkingDirectory = backend;
        ExecStart = "${python} -m uvicorn main:app --host 127.0.0.1 --port ${port} --no-proxy-headers --no-access-log";
        Restart = "on-failure";
        RestartSec = 10;
      };
    };

    systemd.services.pricescout-refresh = {
      description = "Refresh PriceScout offers and history";
      requires = prepared;
      after = prepared;
      path = tools ++ [ pkgs.poppler-utils ] ++ lib.optional cfg.browserCollectors pkgs.chromium;
      environment = env;
      serviceConfig = common // {
        Type = "oneshot";
        WorkingDirectory = backend;
        EnvironmentFile = "-/etc/pricescout/environment";
        ExecStart = "${python} catalog.py";
        TimeoutStartSec = "4h";
        ReadWritePaths = [
          "${state}/data"
          "${state}/.cache"
          "-${state}/plugins"
        ];
        Nice = 10;
      };
    };
    systemd.timers.pricescout-refresh = {
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = "*-*-* 10:00:00 Europe/Copenhagen";
        Persistent = true;
      };
    };
  };
}

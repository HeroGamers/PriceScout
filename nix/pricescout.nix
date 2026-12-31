{
  config,
  lib,
  pkgs,
  ...
}:
let
  inherit (lib)
    mkOption
    mkEnableOption
    mkIf
    types
    ;
  cfg = config.services.pricescout;
  collectors = cfg.collectors;
  public = cfg.url != null;
  domain = lib.removePrefix "https://" (if public then cfg.url else "");
  upstream = "127.0.0.1:${toString cfg.port}";
  # Reading nginx.enable is safe because only an explicit selection sets it here.
  auto = public && cfg.proxy == "auto";
  nginx = public && (cfg.proxy == "nginx" || (auto && config.services.nginx.enable));
  caddy = public && (cfg.proxy == "caddy" || (auto && !config.services.nginx.enable));
  absolutePath = types.strMatching "/[a-zA-Z0-9_-][a-zA-Z0-9._/-]*";
  rules =
    lib.recursiveUpdate
      (lib.genAttrs collectors.disabled (_: {
        disabled = true;
      }))
      (
        lib.recursiveUpdate (lib.genAttrs collectors.replacements (_: {
          replace = true;
        })) (lib.mapAttrs (_: groups: { inherit groups; }) collectors.restrictions)
      );
  policy = (pkgs.formats.toml { }).generate "collectors.toml" { collectors = rules; };
  environment = {
    PRICESCOUT_DATA_DIR = cfg.dataDir;
    PRICESCOUT_MANAGED = "1";
    HOME = "/var/cache/pricescout";
  }
  // lib.optionalAttrs (public && collectors.enable && cfg.notifications.enable) {
    PRICESCOUT_PUSH_ORIGIN = cfg.url;
  }
  // lib.optionalAttrs (rules != { }) { PRICESCOUT_POLICY_FILE = toString policy; };
  common = {
    User = "pricescout";
    Group = "pricescout";
    WorkingDirectory = cfg.dataDir;
    UMask = "0077";
    NoNewPrivileges = true;
    PrivateTmp = true;
    ProtectSystem = "strict";
    ProtectHome = true;
    ProtectKernelTunables = true;
    ProtectKernelModules = true;
    ProtectControlGroups = true;
    ReadWritePaths = [ cfg.dataDir ];
    CacheDirectory = "pricescout";
    CacheDirectoryMode = "0700";
  };
in
{
  options.services.pricescout = {
    notifications.enable = mkOption {
      type = types.bool;
      default = true;
      description = "Offer opt-in Web Push on public installations with scheduled collection.";
    };
    enable = mkEnableOption "PriceScout grocery price comparison";
    mcp.enable = mkEnableOption "read-only Streamable HTTP MCP at /mcp on the public URL";
    package = mkOption {
      type = types.package;
      description = "PriceScout package to run.";
      default = pkgs.callPackage ./package.nix { };
      defaultText = lib.literalExpression "pkgs.callPackage ./package.nix {}";
    };
    url = mkOption {
      type = types.nullOr (types.strMatching "https://[a-z0-9-]+(\\.[a-z0-9-]+)+");
      default = null;
      example = "https://pricescout.example.org";
      description = "Public HTTPS origin without a trailing slash. Null keeps the service local.";
    };
    proxy = mkOption {
      type = types.nullOr (
        types.enum [
          "auto"
          "nginx"
          "caddy"
        ]
      );
      default = "auto";
      description = "For a public URL, reuse nginx if enabled and otherwise use Caddy. Null leaves proxying to the operator.";
    };
    port = mkOption {
      type = types.port;
      default = 8765;
      description = "Loopback HTTP port.";
    };
    dataDir = mkOption {
      type = absolutePath;
      default = "/var/lib/pricescout/data";
      description = "Private directory for persistent data.";
    };
    usersFile = mkOption {
      type = types.nullOr absolutePath;
      default = null;
      description = "External users.toml read as a systemd credential. Defaults to the live file in dataDir.";
    };
    collectors = {
      enable = mkOption {
        type = types.bool;
        default = true;
        description = "Enable initial and scheduled collection.";
      };
      browser = mkEnableOption "optional Chromium collectors";
      etilbudsavis = mkEnableOption "anonymous weekly eTilbudsavis collection for all supported grocery chains";
      schedule = mkOption {
        type = types.str;
        default = "*-*-* 10:00:00 Europe/Copenhagen";
        description = "Systemd calendar expression for daily collection.";
      };
      extraPaths = mkOption {
        type = types.listOf absolutePath;
        default = [ ];
        description = "Additional trusted collector files or projects.";
      };
      disabled = mkOption {
        type = types.listOf types.str;
        default = [ ];
        description = "Registered collector IDs to disable.";
      };
      replacements = mkOption {
        type = types.listOf types.str;
        default = [ ];
        description = "Built-in IDs to replace from extraPaths.";
      };
      restrictions = mkOption {
        type = types.attrsOf (types.nonEmptyListOf types.str);
        default = { };
        description = "Allowed groups by collector ID. Membership in any listed group grants access.";
      };
      environmentFile = mkOption {
        type = types.nullOr absolutePath;
        default = null;
        description = "Runtime environment file for collector credentials.";
      };
    };
  };

  config = mkIf cfg.enable {
    assertions = [
      {
        assertion = !cfg.mcp.enable || public;
        message = "Set services.pricescout.url to enable remote MCP.";
      }
      {
        assertion =
          !builtins.elem ".." (lib.splitString "/" cfg.dataDir)
          && builtins.length (lib.filter (s: s != "") (lib.splitString "/" cfg.dataDir)) >= 2;
        message = "Use a dedicated subdirectory for services.pricescout.dataDir.";
      }
      {
        assertion = !(auto && config.services.nginx.enable && config.services.caddy.enable);
        message = "Set services.pricescout.proxy explicitly when both web servers are enabled.";
      }
      {
        assertion = lib.intersectLists collectors.disabled collectors.replacements == [ ];
        message = "A PriceScout collector cannot be disabled and replaced simultaneously.";
      }
    ];
    users.groups.pricescout = { };
    users.users.pricescout = {
      isSystemUser = true;
      group = "pricescout";
    };
    environment.systemPackages = lib.optional (cfg.usersFile == null) (
      pkgs.writeShellScriptBin "pricescout-user" ''
        export PRICESCOUT_DATA_DIR=${lib.escapeShellArg cfg.dataDir}
        exec ${cfg.package}/bin/pricescout-user "$@"
      ''
    );
    systemd.tmpfiles.rules = [ "d ${cfg.dataDir} 0700 pricescout pricescout -" ];
    systemd.services.pricescout = {
      path = lib.optional (public && collectors.enable && cfg.notifications.enable) pkgs.nodejs_24;
      description = "PriceScout API and website";
      wantedBy = [ "multi-user.target" ];
      environment =
        environment
        // lib.optionalAttrs public { PRICESCOUT_PUBLIC_ORIGIN = cfg.url; }
        // lib.optionalAttrs cfg.mcp.enable { PRICESCOUT_MCP = "1"; };
      serviceConfig =
        common
        // {
          ExecStart = "${cfg.package}/bin/pricescout-api --host 127.0.0.1 --port ${toString cfg.port}";
          Restart = "on-failure";
          RestartSec = 10;
        }
        // lib.optionalAttrs (cfg.usersFile != null) {
          LoadCredential = "users.toml:${cfg.usersFile}";
          Environment = "PRICESCOUT_USERS_FILE=%d/users.toml";
        };
    };
    systemd.services.pricescout-refresh = mkIf collectors.enable {
      description = "Refresh PriceScout offers and history";
      # Let a running import finish during upgrades. The next run uses the new build.
      restartIfChanged = false;
      after = [ "network-online.target" ];
      wants = [ "network-online.target" ];
      path = [
        pkgs.poppler-utils
      ]
      ++ lib.optional (collectors.browser || (public && cfg.notifications.enable)) pkgs.nodejs_24
      ++ lib.optionals collectors.browser [
        pkgs.chromium
      ]
      ++ lib.optional (collectors.extraPaths != [ ]) pkgs.uv;
      environment =
        environment
        // lib.optionalAttrs collectors.etilbudsavis {
          PRICESCOUT_ETILBUDSAVIS = "all";
        }
        // lib.optionalAttrs (collectors.extraPaths != [ ]) {
          PRICESCOUT_COLLECTOR_PATHS = lib.concatStringsSep ":" collectors.extraPaths;
          UV_PYTHON = "${pkgs.python313}/bin/python3.13";
          UV_PYTHON_DOWNLOADS = "never";
          PRICESCOUT_PLUGIN_ENVS = "/var/cache/pricescout/environments";
        };
      serviceConfig =
        common
        // {
          Type = "oneshot";
          ExecStart = "${cfg.package}/bin/pricescout-collect";
          TimeoutStartSec = "4h";
          Nice = 10;
        }
        // lib.optionalAttrs (collectors.environmentFile != null) {
          EnvironmentFile = collectors.environmentFile;
        };
    };
    systemd.timers = mkIf collectors.enable {
      pricescout-refresh = {
        wantedBy = [ "timers.target" ];
        timerConfig = {
          OnCalendar = collectors.schedule;
          Persistent = true;
        };
      };
      pricescout-first-import = {
        wantedBy = [ "timers.target" ];
        unitConfig.ConditionPathExists = "!${cfg.dataDir}/dk.gz";
        timerConfig = {
          OnActiveSec = "5s";
          Unit = "pricescout-refresh.service";
        };
      };
    };

    services.nginx.enable = mkIf (public && cfg.proxy == "nginx") true;
    services.nginx.virtualHosts = mkIf nginx {
      "${domain}" = {
        forceSSL = true;
        enableACME = true;
        extraConfig = "access_log off;";
        locations."/" = {
          proxyPass = "http://${upstream}";
          recommendedProxySettings = false;
          extraConfig = ''
            client_max_body_size 64k;
            proxy_set_header Host $host;
            proxy_set_header CF-Connecting-IP $remote_addr;
          '';
        };
      };
    };
    services.caddy.enable = mkIf caddy true;
    services.caddy.virtualHosts = mkIf caddy {
      "${domain}" = {
        logFormat = null;
        extraConfig = ''
          request_body {
            max_size 64KiB
          }
          reverse_proxy ${upstream} {
            header_up CF-Connecting-IP {remote_host}
          }
        '';
      };
    };
  };
}

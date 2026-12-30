{ pkgs }:
pkgs.testers.runNixOSTest {
  name = "pricescout-local";
  requiredFeatures.kvm = false;
  nodes.machine = { config, lib, ... }: {
    imports = [ ./pricescout.nix ];
    services.pricescout.enable = true;

    # Test the real first-import timer without contacting retailers.
    systemd.services.pricescout-refresh.serviceConfig.ExecStart = lib.mkForce (
      pkgs.writeShellScript "seed-test-catalogue" ''
        echo '{"day":"2026-12-30","stores":{},"dates":{},"items":[]}' | ${pkgs.gzip}/bin/gzip > dk.gz
      ''
    );
    assertions = [
      {
        assertion = !config.services.nginx.enable && !config.services.caddy.enable;
        message = "Local PriceScout started a public proxy.";
      }
    ];
  };
  testScript = ''
    machine.wait_for_unit("pricescout.service")
    machine.wait_for_unit("pricescout-refresh.timer")
    machine.wait_for_open_port(8765)
    machine.succeed("ss -lnt | grep '127.0.0.1:8765'")
    machine.wait_until_succeeds("curl -fsS http://127.0.0.1:8765/api/v1/info | grep catalogueETag")
    machine.succeed("curl -fsS http://127.0.0.1:8765/ | grep /api/v1/catalog")
    machine.succeed("curl -fsS http://127.0.0.1:8765/api/v1/stores | grep stores")
    machine.succeed("echo demo | sudo -u pricescout pricescout-user add alice --group friends --password-stdin")
    machine.succeed("curl -fsS http://127.0.0.1:8765/login | grep 'Sign in'")
  '';
}

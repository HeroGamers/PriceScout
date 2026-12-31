{ pkgs }:
let
  offer = id: start: price: {
    id = "rema1000-avis-${id}";
    store = "rema1000";
    source = "etilbudsavis";
    sourceDay = "$day";
    edition = "test";
    name = "Kaffe · 250 g";
    inherit price;
    starts = start;
    ends = "$next";
    qty = 250;
    unit = "g";
    codes = [ ];
    h = [ ];
    sale = true;
    flyer = true;
    link = "https://etilbudsavis.dk/REMA-1000?offer=${id}";
  };
  edition = builtins.toJSON {
    store = "rema1000";
    edition = "test";
    day = "$day";
    offers = [
      (offer "today" "$day" 2995)
      (offer "next" "$next" 2495)
    ];
  };
in
pkgs.testers.runNixOSTest {
  name = "pricescout-local";
  requiredFeatures.kvm = false;
  nodes.machine = { config, lib, ... }: {
    imports = [ ./pricescout.nix ];
    services.pricescout.enable = true;
    services.pricescout.collectors.etilbudsavis = true;

    # Run the packaged worker through the real timer without contacting retailers.
    systemd.services.pricescout-refresh.serviceConfig.ExecStart = lib.mkForce (
      pkgs.writeShellScript "seed-test-catalogue" ''
        set -eu
        test "$PRICESCOUT_ETILBUDSAVIS" = all
        export TZ=Europe/Copenhagen
        day=$(date +%F)
        next=$(date -d "$day +7 days" +%F)
        mkdir -p etilbudsavis/direct
        cat > etilbudsavis/direct/offers-rema1000-test.json <<EOF
        ${edition}
        EOF
        exec ${config.services.pricescout.package}/bin/pricescout-collect --cached
      ''
    );
    assertions = [
      {
        assertion = !config.services.nginx.enable && !config.services.caddy.enable;
        message = "Local PriceScout started a public proxy.";
      }
      {
        assertion = !(config.systemd.services.pricescout.environment ? PRICESCOUT_ETILBUDSAVIS);
        message = "The eTilbudsavis setting belongs only on the refresh service.";
      }
    ];
  };
  testScript = ''
    machine.wait_for_unit("pricescout.service")
    machine.wait_for_unit("pricescout-refresh.timer")
    machine.succeed("systemctl show pricescout-refresh.timer -p NextElapseUSecRealtime --value | grep -q '[0-9]'")
    machine.wait_for_open_port(8765)
    machine.succeed("ss -lnt | grep '127.0.0.1:8765'")
    machine.wait_until_succeeds("curl -fsS http://127.0.0.1:8765/api/v1/info | grep catalogueETag")
    machine.succeed("curl -fsS http://127.0.0.1:8765/api/v1/search?q=kaffe | grep rema1000-avis-today")
    machine.succeed("systemctl start pricescout-refresh.service")
    machine.succeed("curl -fsS http://127.0.0.1:8765/api/v1/upcoming?q=kaffe | grep rema1000-avis-next")
    machine.succeed("curl -fsS http://127.0.0.1:8765/ | grep /api/v1/catalog")
    machine.succeed("curl -fsS http://127.0.0.1:8765/api/v1/stores | grep stores")
    machine.succeed("echo demo | sudo -u pricescout pricescout-user add alice --group friends --password-stdin")
    machine.succeed("curl -fsS http://127.0.0.1:8765/login | grep 'Sign in'")
  '';
}

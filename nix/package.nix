{
  lib,
  stdenv,
  buildNpmPackage,
  nodejs_24,
  python313,
  uv,
  fetchurl,
  autoPatchelfHook,
  makeWrapper,
  runCommand,
}:
let
  version = (builtins.fromTOML (builtins.readFile ../backend/pyproject.toml)).project.version;
  web = buildNpmPackage {
    pname = "pricescout-web";
    inherit version;
    nodejs = nodejs_24;
    src = lib.fileset.toSource {
      root = ../frontend;
      fileset = lib.fileset.unions [
        ../frontend/src
        ../frontend/static
        ../frontend/jsconfig.json
        ../frontend/package.json
        ../frontend/package-lock.json
        ../frontend/vite.config.js
        ../frontend/svelte.config.js
        ../frontend/portable.mjs
        ../frontend/publish.mjs
        ../frontend/push.mjs
      ];
    };
    npmDepsHash = "sha256-utwmwOHn/G0NcwHcJo8JuViGTHfp+EA5GWAfM6CTnOo=";
    preBuild = "cp -r ${../shared} ../shared";
    installPhase = ''
      mkdir -p $out/node_modules
      cp -r build package.json $out/
      node_modules/.bin/esbuild push.mjs --platform=node --target=node24 --format=cjs --bundle --outfile=$out/push.cjs
      node $out/push.cjs keys >/dev/null
      cp -r node_modules/{playwright,playwright-core} $out/node_modules/
    '';
  };

  # Include the MCP extra for the optional HTTP endpoint on Linux.
  lock = builtins.fromTOML (builtins.readFile ../backend/uv.lock);
  packages = lib.listToAttrs (map (p: lib.nameValuePair p.name p) lock.package);
  closure = builtins.genericClosure {
    startSet = [
      { key = "pricescout"; }
      { key = "mcp"; }
      # MCP requires pyjwt[crypto].
      { key = "cryptography"; }
    ];
    operator =
      p:
      map (dep: { key = dep.name; }) (
        builtins.filter (
          dep:
          !(builtins.elem dep.name [
            "pywin32"
            "httpx2-jsfetch"
          ])
        ) (packages.${p.key}.dependencies or [ ])
      );
  };
  arch = stdenv.hostPlatform.parsed.cpu.name;
  wheelFor =
    p:
    let
      compatible =
        w:
        lib.hasSuffix "-none-any.whl" w.url
        || (
          (lib.hasInfix "-cp313-cp313-manylinux" w.url || lib.hasInfix "-cp311-abi3-manylinux" w.url)
          && lib.hasSuffix "_${arch}.whl" w.url
        );
      wheel =
        lib.findFirst compatible (throw "Missing Python 3.13 wheel for ${p.key} on ${arch}")
          packages.${p.key}.wheels;
    in
    fetchurl {
      inherit (wheel) url;
      sha256 = lib.removePrefix "sha256:" wheel.hash;
    };
  wheels = map wheelFor (builtins.filter (p: packages.${p.key} ? wheels) closure);
  deps =
    runCommand "pricescout-python-${version}"
      {
        nativeBuildInputs = [
          uv
          autoPatchelfHook
        ];
        buildInputs = [ stdenv.cc.cc.lib ];
      }
      ''
        mkdir wheels
        for f in ${lib.concatStringsSep " " wheels}; do
          name=$(basename "$f")
          ln -s "$f" "wheels/''${name#*-}"
        done
        uv pip install --offline --no-cache --no-deps --python ${python313}/bin/python3.13 --target "$out" wheels/*.whl
      '';
in
runCommand "pricescout-${version}"
  {
    nativeBuildInputs = [ makeWrapper ];
    passthru = { inherit web deps; };
    meta.platforms = [
      "aarch64-linux"
      "x86_64-linux"
    ];
  }
  ''
    mkdir -p "$out/bin"
    cp -r ${
      lib.cleanSourceWith {
        src = ../backend;
        filter =
          path: type:
          let
            name = baseNameOf path;
          in
          if type == "directory" then
            !lib.hasPrefix "." name && name != "__pycache__"
          else
            (lib.hasSuffix ".py" name || lib.hasSuffix ".mjs" name) && !lib.hasPrefix "test_" name;
      }
    } "$out/backend"
    ln -s ${web} "$out/frontend"
    ln -s ${../shared} "$out/shared"
    export PYTHONPATH="$out/backend:$out/backend/packages/collectors/src:${deps}"
    export PYTHONDONTWRITEBYTECODE=1
    ${python313}/bin/python3.13 -c 'import main, remote_mcp, user_cli, uvicorn'
    for name in api collect user; do
      case "$name" in
        api) args="-m uvicorn main:app --no-proxy-headers --no-access-log" ;;
        collect) args="$out/backend/catalog.py" ;;
        user) args="$out/backend/user_cli.py" ;;
      esac
      makeWrapper ${python313}/bin/python3.13 "$out/bin/pricescout-$name" \
        --set PYTHONPATH "$PYTHONPATH" --set PYTHONDONTWRITEBYTECODE 1 --add-flags "$args"
    done
  ''

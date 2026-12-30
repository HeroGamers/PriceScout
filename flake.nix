{
  description = "PriceScout grocery price comparison";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      forLinux = nixpkgs.lib.genAttrs [
        "x86_64-linux"
        "aarch64-linux"
      ];
    in
    {
      packages = forLinux (system: {
        default = nixpkgs.legacyPackages.${system}.callPackage ./nix/package.nix { };
      });
      checks = forLinux (system: {
        local = import ./nix/test.nix { pkgs = nixpkgs.legacyPackages.${system}; };
      });
      nixosModules.default = import ./nix/pricescout.nix;
    };
}

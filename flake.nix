{
  description = "Floating switcher for Zellij sessions, windows, projects and apps";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    blood-nix = {
      url = "github:grisetio/blood-nix/ce933903670d402ed4b2dcd1040fa4c2501c8c09";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = {
    self,
    nixpkgs,
    blood-nix,
  }: let
    forAllSystems = nixpkgs.lib.genAttrs (builtins.attrNames blood-nix.packages);
  in {
    packages = forAllSystems (system: {
      default = blood-nix.lib.${system}.buildBloodPackage {
        pname = "switcher";
        version = "0.1.0";
        src = ./.;
        doLint = true;
      };
    });

    checks = forAllSystems (system: {
      inherit (self.packages.${system}) default;
    });

    devShells = forAllSystems (system: {
      default = blood-nix.lib.${system}.mkDevShell {
        src = ./.;
        packages = [nixpkgs.legacyPackages.${system}.just];
      };
    });
  };
}

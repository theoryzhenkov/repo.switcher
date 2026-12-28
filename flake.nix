{
  description = "Floating switcher for Zellij sessions, windows, projects and apps";

  inputs = {
    theor-project.url = "github:theoryzhenkov/repo.nix_project";
    nixpkgs.follows = "theor-project/nixpkgs";
    blood-nix = {
      url = "github:grisetio/blood-nix/ce933903670d402ed4b2dcd1040fa4c2501c8c09";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs =
    {
      self,
      theor-project,
      blood-nix,
      ...
    }:
    theor-project.lib.mkProject {
      inherit self;

      perSystem =
        { pkgs, system }:
        let
          switcher = blood-nix.lib.${system}.buildBloodPackage {
            pname = "switcher";
            version = "0.1.0";
            src = ./.;
            doLint = true;
          };
        in
        {
          packages.default = switcher;
          checks.default = switcher;
          # blood-nix builds the whole shell, so this one replaces the shared one.
          devShells.default = blood-nix.lib.${system}.mkDevShell {
            src = ./.;
            packages = [
              pkgs.just
              pkgs.nixfmt
              theor-project.inputs.special.packages.${system}.special
            ];
          };
        };
    };
}

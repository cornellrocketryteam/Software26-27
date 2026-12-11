{
  description = "Cornell Rocketry Nix";

  inputs = {
    # nixpkgs is whatever mixos pins, so mixos and our packages share one nixpkgs
    mixos.url = "git+https://codeberg.org/jmbaur/mixos";
    nixpkgs.follows = "mixos/nixpkgs";

    flake-parts.url = "github:hercules-ci/flake-parts";
    import-tree.url = "github:denful/import-tree";
    treefmt-nix.url = "github:numtide/treefmt-nix";
    treefmt-nix.inputs.nixpkgs.follows = "nixpkgs";
  };

  # Every .nix file under nix/flake-modules is a flake-parts module; paths containing `/_` are skipped
  outputs =
    inputs: inputs.flake-parts.lib.mkFlake { inherit inputs; } (inputs.import-tree ./nix/flake-modules);
}

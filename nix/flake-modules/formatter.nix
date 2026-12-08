{ inputs, ... }:
{
  imports = [
    inputs.treefmt-nix.flakeModule
  ];

  perSystem.treefmt = {
    settings.on-unmatched = "info";
    flakeCheck = false;

    # Third-party, generated, and lock files keep their upstream formatting
    settings.global.excludes = [
      "fill-station/vendor/*"
      "rats/StepperPico/AccelStepper-*/*"
      "*/pnpm-lock.yaml"
    ];

    programs.deadnix.enable = true;
    programs.statix.enable = true;
    programs.nixfmt.enable = true;
    # Lower runs first; nixfmt goes last so it has the final say on layout
    settings.formatter.deadnix.priority = 1;
    settings.formatter.statix.priority = 2;
    settings.formatter.nixfmt.priority = 3;

    programs.rustfmt.enable = true;
    programs.taplo.enable = true;
    programs.prettier.enable = true;
    programs.ruff-format.enable = true;
    programs.shfmt.enable = true;
    programs.actionlint.enable = true;
  };
}

{ dockerTools, lib }:
name: pin:
(dockerTools.pullImage {
  inherit (pin) imageName imageDigest sha256;
  os = "linux";
  arch = "amd64";
  finalImageName = "crt-ground-${name}";
  finalImageTag = "sha256-${lib.removePrefix "sha256:" pin.imageDigest}";
}).overrideAttrs
  (old: {
    buildCommand =
      assert lib.hasInfix "copy \\" old.buildCommand;
      lib.replaceStrings [ "copy \\" ] [ "copy --retry-times 3 --retry-delay 5s \\" ] old.buildCommand;
  })

{ config, pkgs, ... }:
let
  inherit (pkgs.pkgsCross.armv7l-hf-multiplatform.crt) ti-uboot-r5;
  inherit (pkgs.pkgsCross.aarch64-multiplatform.crt) ti-uboot-a53;
in
{
  system.build.sdImage = pkgs.callPackage ./build-sd-image.nix {
    tiboot3 = "${ti-uboot-r5}/tiboot3-am64x_sr2-hs-fs-evm.bin";
    tispl = "${ti-uboot-a53}/tispl.bin";
    ubootImg = "${ti-uboot-a53}/u-boot.img";
    fitImage = "${config.system.build.fitImage}/fitImage.itb";
  };
}

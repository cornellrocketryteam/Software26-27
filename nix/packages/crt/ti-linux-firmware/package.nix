{ fetchgit }:
fetchgit {
  url = "https://github.com/TexasInstruments/ti-linux-firmware.git";
  branchName = "ti-linux-firmware";
  # TI release 11.02.07; omit unrelated case-colliding Radeon firmware.
  rev = "b5f45f14e23b927f3ab1f4e00c58eacb47b01d31";
  fetchSubmodules = false;
  sparseCheckout = [
    "ti-connectivity"
    "ti-dm"
    "ti-sysfw"
  ];
  hash = "sha256-7ubAZTszUjv0qUHEJUaI1Y7JI06bLz79JRX0P04thhg=";
}

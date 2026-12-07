{ lib, pkgs, ... }:
let
  # The Mac native Linux builder exposes case-hacked ncurses paths. Copy the
  # four console entries so the resulting initrd also works on ordinary Linux.
  terminfo = pkgs.runCommand "ground-initrd-terminfo" { } ''
    bash ${./copy-initrd-terminfo.sh} ${pkgs.ncurses}/share/terminfo "$out"
  '';
in
{
  boot.initrd.systemd.contents = lib.listToAttrs (
    map
      (
        terminal:
        lib.nameValuePair "/etc/terminfo/${terminal}" {
          source = lib.mkForce "${terminfo}/${terminal}";
        }
      )
      [
        "l/linux"
        "v/vt100"
        "v/vt102"
        "v/vt220"
      ]
  );
}

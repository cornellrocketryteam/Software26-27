{ nixpkgs }:
let
  pkgs = import nixpkgs { system = "x86_64-linux"; };
  inherit (pkgs) lib;
  evaluate =
    extra:
    (import (nixpkgs + "/nixos/lib/eval-config.nix") {
      system = "x86_64-linux";
      modules = [
        ../../nix/nixos-modules/ground-station/starlink.nix
        {
          nixpkgs.pkgs = pkgs;
          system.stateVersion = "26.11";
          fileSystems."/" = {
            device = "/dev/fixture";
            fsType = "ext4";
          };
          boot.loader.grub.enable = false;
        }
        extra
      ];
    }).config;
  base = evaluate { };
  enabled = evaluate {
    groundStation.starlink = {
      enable = true;
      address = "192.168.100.1";
    };
  };
  missing = evaluate { groundStation.starlink.enable = true; };
  service = enabled.systemd.services.ground-starlink;
  checks = {
    disabledNoService = !(base.systemd.services ? ground-starlink);
    disabledResponse =
      lib.hasInfix "disabled"
        base.services.nginx.virtualHosts.ground-station.locations."/starlink-api/".extraConfig;
    explicitAddressRequired = !(lib.all (a: a.assertion) missing.assertions);
    noOnlineBootDependency = !(builtins.elem "network-online.target" (service.after ++ service.wants));
    limitedEgress =
      service.serviceConfig.IPAddressAllow == [
        "localhost"
        "192.168.100.1/32"
      ];
    hardened =
      service.serviceConfig.DynamicUser
      && service.serviceConfig.NoNewPrivileges
      && service.serviceConfig.IPAddressDeny == "any";
    fixedReadOnlyService =
      lib.hasInfix "crt-monitor-starlink" service.serviceConfig.ExecStart
      && !(service.serviceConfig ? LoadCredential);
    validConfiguration = lib.all (a: a.assertion) enabled.assertions;
  };
in
assert lib.assertMsg (lib.all (x: x) (
  builtins.attrValues checks
)) "Starlink module contracts failed";
checks

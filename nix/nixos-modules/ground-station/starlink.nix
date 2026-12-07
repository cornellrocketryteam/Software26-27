{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.groundStation.starlink;
  package = pkgs.callPackage ../../packages/crt/ground-network-devices/package.nix { };
  octet = "(25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9]?[0-9])";
  privateIPv4 = "(10\\.${octet}\\.${octet}\\.${octet}|172\\.(1[6-9]|2[0-9]|3[01])\\.${octet}\\.${octet}|192\\.168\\.${octet}\\.${octet})";
  disabled = builtins.toJSON {
    enabled = false;
    state = "disabled";
    readOnly = true;
    deviceSampleTimeKnown = false;
    ageSeconds = null;
    hardwareVersion = null;
    softwareVersion = null;
    uptimeSeconds = null;
    latencyMs = null;
    pingDropFraction = null;
    downloadBps = null;
    uploadBps = null;
    obstructionFraction = null;
    currentlyObstructed = null;
  };
in
{
  options.groundStation.starlink = {
    enable = lib.mkEnableOption "optional read-only local Starlink terminal collector";
    address = lib.mkOption {
      type = lib.types.nullOr (lib.types.strMatching privateIPv4);
      default = null;
      description = "Explicit RFC1918 terminal IPv4 address; no route is configured automatically.";
    };
    intervalSeconds = lib.mkOption {
      type = lib.types.ints.between 5 300;
      default = 10;
    };
    port = lib.mkOption {
      type = lib.types.port;
      default = 8769;
    };
  };
  config = lib.mkMerge [
    {
      services.nginx.virtualHosts.ground-station.locations."/starlink-api/" =
        if cfg.enable then
          {
            proxyPass = "http://127.0.0.1:${toString cfg.port}/";
            extraConfig = "limit_except GET { deny all; }";
          }
        else
          {
            extraConfig = ''
              default_type application/json;
              add_header Cache-Control no-store always;
              return 200 '${disabled}';
            '';
          };
    }
    (lib.mkIf cfg.enable {
      assertions = [
        {
          assertion = cfg.address != null;
          message = "Starlink monitoring requires an explicit private terminal address.";
        }
      ];
      systemd.services.ground-starlink = {
        description = "Optional read-only local Starlink status collector";
        wantedBy = [ "multi-user.target" ];
        after = [ "network.target" ];
        serviceConfig = {
          ExecStart = lib.escapeShellArgs [
            "${package}/bin/crt-monitor-starlink"
            "--address"
            (if cfg.address == null then "" else cfg.address)
            "--interval"
            (toString cfg.intervalSeconds)
            "--port"
            (toString cfg.port)
          ];
          DynamicUser = true;
          NoNewPrivileges = true;
          PrivateTmp = true;
          PrivateDevices = true;
          ProtectSystem = "strict";
          ProtectHome = true;
          ProtectKernelTunables = true;
          ProtectKernelModules = true;
          ProtectControlGroups = true;
          RestrictAddressFamilies = [
            "AF_INET"
            "AF_INET6"
            "AF_UNIX"
          ];
          IPAddressDeny = "any";
          IPAddressAllow = [ "localhost" ] ++ lib.optional (cfg.address != null) "${cfg.address}/32";
          MemoryMax = "128M";
          TasksMax = 32;
          CPUQuota = "20%";
          Restart = "on-failure";
          RestartSec = 10;
          TimeoutStopSec = 5;
          KillMode = "control-group";
          UMask = "0077";
        };
      };
    })
  ];
}

{
  # Overrides only for packages something else pulls in implicitly; variants we
  # reference ourselves belong in nix/packages (e.g. crt.wpa-supplicant-minimal)
  flake.overlays.default = final: prev: {
    # flashcp (defaults to off in busybox's Kconfig) writes FITs to the OSPI
    # flash from Linux; see tools/flash-ospi.sh.
    busybox = prev.busybox.override {
      extraConfig = ''
        CONFIG_FLASHCP y
        CONFIG_NTPD y
      '';
    };

    libgpiod = prev.libgpiod.overrideAttrs (oldAttrs: {
      configureFlags =
        (oldAttrs.configureFlags or [ ])
        ++ final.lib.optionals final.stdenv.hostPlatform.isMusl [
          # AC_FUNC_MALLOC is broken on cross builds.
          "ac_cv_func_malloc_0_nonnull=yes"
          "ac_cv_func_realloc_0_nonnull=yes"
        ];
    });

    # TODO: remove once NixOS/nixpkgs#582577 reaches nixos-unstable
    tzdata = prev.tzdata.overrideAttrs (
      final.lib.optionalAttrs final.stdenv.hostPlatform.isMusl { doCheck = false; }
    );

    # Test suite fails wholesale on musl cross builds.
    sqlite = prev.sqlite.overrideAttrs (
      final.lib.optionalAttrs final.stdenv.hostPlatform.isMusl { doCheck = false; }
    );

    # pkgs.crt.<name> from nix/packages/crt/<name>/package.nix (not exported as flake `packages`).
    # Spliced, so a crt package that another crt package lists in nativeBuildInputs
    # resolves to its build-platform variant.
    crt = final.lib.recurseIntoAttrs (
      final.makeScopeWithSplicing' {
        otherSplices = final.generateSplicesForMkScope "crt";
        f =
          self:
          final.lib.packagesFromDirectoryRecursive {
            inherit (self) callPackage;
            directory = ../packages/crt;
          };
      }
    );
  };
}

{
  kernel,
  dtb,
  dtbOverlay,
  pinmuxExpectations,
  pinmuxVerifier,
  initrd,
  debug ? false,

  stdenvNoCC,
  dtc,
  xz,
  ubootTools,
  python3,
}:
stdenvNoCC.mkDerivation {
  name = "fill-station-fit-image";

  nativeBuildInputs = [
    dtc
    xz
    ubootTools
    python3
  ];

  env = {
    kernelParams = toString [
      (if debug then "debug" else "quiet")
      "console=ttyS2,115200n8"
      "panic=-1"
    ];

    # Assuming that the FIT image is loaded to ${addr_fit}, this variable should
    # be set equal to the UBoot $loadaddr env variable
    loadaddr = "0x82000000";

    # OSPI flash slot for the FIT: 0x3fc0000 - 0x800000
    maxFitSize = toString (66846720 - 8388608);
  };

  __structuredAttrs = true;
  outputChecks.out.allowedReferences = [ ];

  buildCommand = ''
    cp ${kernel} kernel
    xz --format=lzma kernel

    cp ${dtb} dtb
    chmod +w dtb

    # Apply the overlay to the base DTB
    fdtoverlay -i dtb -o dtb-merged ${dtbOverlay}

    # Remove SerDes PHY reference from USB node — we only need USB 2.0
    fdtput -d dtb-merged /bus@f4000/cdns-usb@f900000/usb@f400000 phys
    fdtput -d dtb-merged /bus@f4000/cdns-usb@f900000/usb@f400000 phy-names

    # 1 MiB below OP-TEE (0x9e800000) for ramoops, so the previous boot's
    # console and oops/panic log appear in /sys/fs/pstore. U-Boot stages the
    # FIT at 0x90000000 (at most 0x37c0000 bytes), well below this region.
    ramoops=/reserved-memory/ramoops@9e700000
    fdtput -c dtb-merged $ramoops
    fdtput -t s dtb-merged $ramoops compatible ramoops
    fdtput -t x dtb-merged $ramoops reg 0 0x9e700000 0 0x100000
    fdtput -t x dtb-merged $ramoops record-size 0x8000
    fdtput -t x dtb-merged $ramoops console-size 0x8000
    fdtput dtb-merged $ramoops no-map

    # Sanity-check that the overlay did what we meant
    expect() {
      if [ "$2" != "$3" ]; then
        echo "DTB check failed: $1: expected '$3', got '$2'" >&2
        exit 1
      fi
    }
    usb0=/bus@f4000/cdns-usb@f900000/usb@f400000
    expect "usb0 dr_mode" "$(fdtget dtb-merged $usb0 dr_mode)" host
    expect "usb0 phys removed" "$(fdtget -d absent dtb-merged $usb0 phys)" absent
    python3 ${pinmuxVerifier} dtb-merged ${pinmuxExpectations}

    # Add kernel boot parameters to the merged DTB
    fdtput --auto-path --verbose --type=s dtb-merged /chosen bootargs "''${kernelParams[@]}"

    # Use the merged DTB
    mv dtb-merged dtb

    cp ${initrd} initrd

    cp ${./fitImage.its} fitImage.its
    substituteInPlace fitImage.its --subst-var loadaddr

    mkimage -f fitImage.its fitImage.itb

    # The FIT must fit in the OSPI NOR slot between U-Boot's env and the PHY
    # tuning pattern (0x800000..0x3fc0000) so the board can boot from flash.
    fitSize=$(stat -c %s fitImage.itb)
    echo "FIT size: $fitSize bytes (limit $maxFitSize)"
    if [ "$fitSize" -gt "$maxFitSize" ]; then
      echo "FIT image is $fitSize bytes, exceeds the OSPI slot of $maxFitSize bytes" >&2
      exit 1
    fi

    install -Dm0644 -t $out fitImage.itb
  '';
}

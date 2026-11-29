# Portable prepared-input transfer

Use `inputs-export` and `inputs-import` to move an audited static input set through
USB storage without a running cache server. This is a Nix binary file cache plus
a small manifest, not a tar archive or boot image. Neither command builds,
activates, reflashes, runs GC or changes global Nix trust. Both preview by default;
`--execute` is required to copy. Existing export directories are never overwritten.

## 1. Prepare and export — source machine

First prepare the exact target's derivation and inputs using the normal online
build evaluation, [source preparation](locked-source-fetch.md) and
[cache preparation](offline-cache-preparation.md). Require a passing
[offline-audit](offline-input-audit.md). Retain the inputs while preparing the
transfer if concurrent GC is possible. Export to a new directory whose parent
already exists, on a filesystem with sufficient free space:

```sh
./scripts/platform inputs-export --drv "$board_drv" \
  --directory "$HOME/board-inputs-transfer"
./scripts/platform inputs-export --drv "$board_drv" \
  --directory "$HOME/board-inputs-transfer" --execute \
  --copy-timeout-seconds 1800 > "$HOME/board-inputs-export.json"
```

Replace `board_drv` with the evaluated absolute `/nix/store/...drv` path for the
intended target. Installed mini-PC command: `crt-platform` instead of
`./scripts/platform`.

Require `exported:true` and record `manifestSha256` from the export JSON. Copy the
entire transfer directory, including `cache/` and `manifest.json`, to USB. Convey
the digest separately through a trusted record or channel. Reading an expected
digest only from the same untrusted USB would not establish the manifest's origin.
The SHA256 identifies the selected manifest/roots; Nix signatures and NAR hashes
still protect imported store objects. No signing key is created/exported.

A successful export writes its manifest last, after copying the roots and their
Nix reference closures and repeating the source audit. An interrupted/failed
export may leave cache data but no completion manifest. Keep it for inspection or
remove only that explicit failed transfer directory; retry into a new directory.
Do not add a manifest by hand. No automatic pruning or disk quota is provided.

## 2. Preview and import — destination mini PC

Copy the directory from USB to a stable local location. Keep it unchanged while
importing. Use the independently recorded digest and the public keys belonging
to the caches that originally signed its built outputs:

```sh
crt-platform inputs-import --directory "$HOME/board-inputs-transfer" \
  --manifest-sha256 MANIFEST_SHA256
crt-platform inputs-import --directory "$HOME/board-inputs-transfer" \
  --manifest-sha256 MANIFEST_SHA256 \
  --public-key 'CACHE_NAME:BASE64_PUBLIC_KEY' \
  --execute --pin --copy-timeout-seconds 1800 \
  > "$HOME/board-inputs-import.json"
```

Repeat `--public-key` for each required signing identity, up to 16. Include the
station key for station-signed objects and upstream keys for upstream-signed
objects as needed. Obtain exact keys through existing trusted configuration;
do not invent them or disable signature checks to make imports succeed. The
command supplies keys only for this copy. Normal Nix daemon trust/permissions
still apply; if the daemon refuses caller-supplied keys, have the administrator
configure the intended public identity through the existing cache enrollment
procedure. Global trust is not modified by these commands.

The importer checks the manifest before any copy, refuses special/symlink
manifests and store paths outside `/nix/store`, and inspects referenced narinfo
metadata for local relative payload URLs. It accepts at most 4096 manifest roots,
20000 referenced cache objects, 32 KiB per narinfo and 32 MiB total narinfo data.
Copy uses the explicit local file cache, offline mode, no fallback substituters
or builders, and `require-sigs=true`. Ordinary unsigned output paths are not made
trusted by the manifest. Nix's normal content-addressed/derivation signature
exemptions still apply. Keep the transfer media stable; the metadata check does
not lock removable media against concurrent mutation.

Require `prepared:true`. With `--pin`, also require `retained:true` and save the
returned pin ID. A fresh local static audit must pass and its root inventory must
match the manifest exactly before preparation/pinning is reported. Pins use the
existing [explicit release procedure](offline-input-pins.md).

## 3. Include locked evaluation sources separately

A target's static build inputs need not include all flake sources required to
evaluate that target. Export those as a second bundle using the metadata
derivation returned by the source pin:

```sh
./scripts/platform flake-inputs --lock-file flake.lock --pin \
  > "$HOME/flake-sources-pin.json"
source_meta="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["pin"]["derivation"])' "$HOME/flake-sources-pin.json")"
./scripts/platform inputs-export --drv "$source_meta" \
  --directory "$HOME/flake-sources-transfer" --execute \
  > "$HOME/flake-sources-export.json"
```

Only continue if source pinning succeeded (`retained:true`). Import this separate
bundle by the same digest/key procedure. Its metadata derivation is never to be
built. Transfer the exact Git checkout/history separately using the source bundle;
these input caches do not contain a complete working tree or a boot image.
On the destination, run `flake-inputs` against that checkout's lock file to confirm
its evaluation source trees are present. Source pins and target input pins are
separate and each consumes a managed retention slot.

## Failure and acceptance

Invalid manifests/preconditions return exit 1. An executed import whose copy or
final audit fails returns exit 2 with `prepared:false`; an import preview returns
zero for a valid plan without requiring local store access. Imported paths from a
partial copy remain in Nix, are not deleted and are not automatically pinned.
Restore the correct complete bundle and retry explicitly. A missing/wrong manifest,
signature failure, missing payload, metadata URL violation or root-inventory
mismatch must not be treated as successful preparation.

`offlineBuildValidated` remains false. These commands move static input/reference
closures, not arbitrary build outputs that have not been built/prepared. Actual
network-isolated evaluation and OSPI/NixOS builds on the mini PC remain required.
Host tests cover preview/refusal/partial-copy cases. A tiny real local fixture
passed export, cached payload reads into an empty disposable store, import audit
and wrong-manifest rejection without WAN or compilation. A separate real local
file-cache test rejected an unsigned ordinary output with signature checking
enabled. Full-size USB transfers, correctly signed ordinary-output acceptance
through this path, GC/reboot retention
and full offline image builds remain hardware/operational acceptance work.

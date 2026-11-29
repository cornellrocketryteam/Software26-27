# Prepare locked GitHub flake sources

`crt-platform flake-fetch` fills the source-tree gap before going offline. It
handles immutable, ordinary public GitHub inputs in version-7 `flake.lock` files,
including transitive lock nodes. It does not evaluate the project, compile
anything, activate a system or change Nix configuration. No FlakeHub login is
needed for this command. Normal Nix store permissions still apply.

From the exact source checkout intended for the field, while internet is available:

```sh
./scripts/platform flake-fetch --lock-file flake.lock
./scripts/platform flake-fetch --lock-file flake.lock --execute --pin \
  --fetch-timeout-seconds 1800
./scripts/platform flake-inputs --lock-file flake.lock
```

On the installed PC, `crt-platform` replaces `./scripts/platform`. Run from the
checkout root or pass an explicit lock-file path. The default is a read-only
preview: no network downloads, state writes or pins. `--pin` alone does not change
that. `--execute` permits downloads. It is separate from `flake-inputs`, which
continues to inspect/pin only existing sources without fetching.

## What is checked

Before any download, the command validates the lock graph, commit revisions,
SHA256 NAR hashes and repository names. Unsupported/custom origins, nonordinary
locked fields and unverified existing store registrations are refused. Missing
sources are deduplicated by expected store path. URLs are constructed as HTTPS
GitHub API tarballs at the exact locked commit; no mutable branch lookup or
registry request is used. GitHub may redirect archives to its download host.
Nix performs unpacking and expected-hash validation. Both the returned hash and
store path must match the lock-derived identity.

The fetch budget covers downloads, with bounded subprocess output and process-
group termination on timeout. Local metadata inspections have their own bounded
budgets. Nix may use temporary disk space for downloads/unpacking; the command
does not reserve disk space or impose an unpacked-size quota. Use a machine with
sufficient free space. Builds, workers, substitution and flake-registry access
are not invoked by this source-prefetch path.

A final read-only source inspection is required. `prepared:true` means that all
supported locked sources were present/registered at that inspection, not that
offline evaluation or compilation succeeded. The report always retains
`offlineEvaluationValidated:false` and `offlineBuildValidated:false`. With
`--pin`, the existing metadata-only retention mechanism protects the checked
source set from routine GC; the receipt records the exact lock digest. Keep its
pin ID for [explicit later release](offline-input-pins.md).

## Failure and retry

An executed command returns exit 2 if downloads/preparation did not complete,
with `fetchFailed`, remaining missing paths and final assessment in its JSON.
Invalid inputs or a changing lock file return exit 1. Preview returns zero for a
valid plan even when sources are missing. A failed download stops the batch;
verified source imports already completed remain in the store. Nothing is
silently deleted or rolled back, and failed preparation is not pinned.

Check internet connectivity, free disk space, GitHub rate limits and supported
lock fields. Retry against the same checkout; registered present sources are
skipped. Do not disable hash verification to work around a mismatch. Regenerate
or update the lock intentionally in a separate source change if it is wrong.
Do not change `flake.lock` while preparation or pinning runs. There is no
automatic fallback to a different host or a build. Private repository enrollment
and configurable mirrors are outside this command's scope.

## Complete offline preparation is still a separate gate

Source trees are only one prerequisite. Next, evaluate the intended target while
online using the normal build tooling, use [static input audit](offline-input-audit.md)
and [cache-only dependency preparation](offline-cache-preparation.md), and retain
both source and static build inputs. Runtime binaries, the checkout itself,
external target sources and dependencies not present in a binary cache may still
need preparation. This command neither transfers a portable prepared set nor
restores missing derivation metadata.

On the mini PC, disconnect internet, repeat evaluation of the exact locked target
without registry access, then run the planned offline build and verify its output.
Record those separately before claiming an offline-capable release. Do not use a
successful source preview/prefetch as proof that the full OSPI or NixOS build can
run offline.

## Verification scope

Host tests cover previews, hash/path checks, partial failures, lock changes,
origin validation, explicit execution and pin gating. A tiny local tarball check
confirmed the real installed Nix command accepts the expected NAR hash/store path
and rejects a wrong hash; it performed no external download or compilation.
Live GitHub download/rate-limit behavior, full project source preparation,
retention across reboot/GC and complete offline image builds remain untested.

A [portable input transfer path](portable-inputs.md) now exists for moving a
prepared static set or separately pinned evaluation sources through a Nix file
cache. It still requires exact checkout transfer and actual offline acceptance.

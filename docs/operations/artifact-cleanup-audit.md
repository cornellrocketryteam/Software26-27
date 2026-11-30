# Read-only artifact cleanup inventory

`crt-platform cleanup-audit` lists recognized project transfer/build artifacts in
explicit directories. It never deletes, unlinks, starts/stops Docker, invokes Nix,
queries/removes GC roots or changes a boot profile. It reads filesystem metadata,
not file contents. No hardware access is required to prepare this report.

On the mini PC, first retain/verify the accepted system using
[the persistence guide](ground-station-accepted-system.md). Then inventory the
home directory and the exact return checkout, keeping current transfer and
recovery directories explicitly (replace the example names with real paths):

```sh
crt-platform cleanup-audit \
  --directory "$HOME" \
  --directory "$HOME/ground-platform-return" \
  --keep "$HOME/return-handoff" \
  --keep "$HOME/previous-recovery-bundle" \
  > "$HOME/artifact-cleanup-audit.json"
```

From a checkout, use `./scripts/platform` instead of `crt-platform`. For local
handoff bundles on the Mac:

```sh
./scripts/platform cleanup-audit --directory reports \
  --keep reports/return-handoff-fde83ec \
  > /private/tmp/artifact-cleanup-audit.json
```

Replace the kept revision with the latest intended handoff, not necessarily this
example. `--keep` labels paths; it does not create a Nix GC root, test a release or
verify that it is the accepted/recovery release. It protects the containing
artifact directory when you name a result link or other descendant, and keeps
children when you name their containing artifact directory. Every record still
has `removalApproved:false`; global `deletionAuthorized` is always false.

## Scope and sizes

Only immediate matching children of each selected directory become records:
project-prefixed archive files/extracted directories and `result*` symlinks.
Prefixes are `ground-station-`, `return-handoff-`, `fill-station-update-`,
`ospi-update-` and `cross-build-check`; archive suffixes are `.tar`, `.tar.gz`,
`.tgz`, `.zip` and `.bundle`. Unknown names are intentionally omitted. This is not
a complete disk-usage inventory and omission does not mean an item is disposable.
Nested recognized artifacts appear only if their parent is explicitly scanned.

Directory sizing counts regular files using logical bytes and allocated blocks,
deduplicating hard links within each artifact. It skips hidden/private/state/data
subdirectories, special files, other filesystems and depths beyond 32. Symlinks
are never traversed; their reported data size is zero, and only absolute Nix-store
target identities are displayed. It does not count directory/symlink metadata
blocks. Shared files, snapshots and store references mean these numbers are not
reclaim estimates: `reclaimableBytes` is always null.

Check `complete` and each `sizeComplete` independently. Entries excluded from a
size make that size partial. Default limits are 30000 examined entries and five
seconds over up to eight explicit roots; `--max-entries` can raise the bound to
100000 and `--timeout-seconds` to 30. Scan-limit or root-read failures return exit
2 with partial JSON. Invalid arguments/roots return exit 1. A complete name scan
can still contain partial sizes; `allSizesComplete` identifies that distinction.
Private/system roots and symlink scan roots are refused. This is a best-effort
metadata snapshot: keep directories stable during scanning, then recheck before
any later manual cleanup.

## Required decisions before any removal

For each `review-after-acceptance` record, decide whether it is the accepted
release, one previous recovery release, an offline-input source/transfer still
needed, a pending/unacknowledged build/publication or a superseded disposable
artifact. This command does not make those decisions or inspect build secrets.
Pair it with the existing read-only `crt-platform status` and independently
verified boot/release/input-pin receipts. Do not remove current/recovery bundles,
pending publications or input caches based on filename, age or size alone.

Final cleanup remains a later explicit operation after persistence, retention,
reboot/offline and replacement acceptance. Database/DATA directories, camera/SSH/
signing credentials, unrelated Docker volumes and Nix generation/store retention
are outside this inventory's deletion scope. No automatic removal or GC command
is provided. The returned exact artifact paths support the later reviewed list.

Host fixtures cover allowlisted names, keep paths, skipped data/private files,
symlink handling, scan bounds and read-only CLI behavior. A real local reports
scan passed without mutation. Mini-PC artifact inventory and eventual reviewed
removal have not been performed.

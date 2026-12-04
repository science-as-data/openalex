#!/usr/bin/env bash
# Phase 1 - sync the OpenAlex S3 snapshot (JSONL copy) to local disk (~756 GB
# compressed as of RELEASE 2026-10-14).
#
# The bucket is public, no AWS account or credentials needed. `aws s3 sync` is
# resumable: re-run it to pick up where it left off or to pull a newer release.
# NB: pulling a newer release overwrites the old one in place. To keep the old
# snapshot until the new one is verified, point OPENALEX_SNAPSHOT at a new dir.
#
#   ./download.sh                 # full snapshot
#   ./download.sh works authors   # only these entity directories
#
# Env:
#   OPENALEX_SNAPSHOT  destination dir (default /media/simone/ssd2/openalex/snapshot)
#   AWS                path to the aws CLI (default: aws on PATH, else ~/.local/bin/aws)
set -euo pipefail

DEST="${OPENALEX_SNAPSHOT:-/media/simone/ssd2/openalex/snapshot}"
AWS="${AWS:-$(command -v aws || echo "$HOME/.local/bin/aws")}"

if [[ ! -x "$AWS" ]] && ! command -v "$AWS" >/dev/null 2>&1; then
    echo "aws CLI not found. Install with: pip install --user awscli" >&2
    exit 1
fi
mkdir -p "$DEST"

# Since the 2026-09 release the bucket holds two complete copies of the data,
# data/jsonl/ and data/parquet/ (the old data/<entity>/ layout is gone). Only
# the JSONL copy is synced, into $DEST/data/<entity>/, which is where
# flatten.py looks. --delete makes the local tree mirror the release exactly:
# every release rewrites the part files, so partitions left over from an older
# release would otherwise be loaded a second time.
SRC="s3://openalex/data/jsonl"

if [[ $# -gt 0 ]]; then
    # selected entity sub-directories, plus the small top-level metadata files
    for entity in "$@"; do
        echo ">>> syncing $SRC/$entity/"
        "$AWS" s3 sync "$SRC/$entity/" "$DEST/data/$entity/" \
            --no-sign-request --delete
    done
    "$AWS" s3 cp "$SRC/manifest.json" "$DEST/data/" --no-sign-request
else
    # The bucket also holds a frozen ~290 GB legacy-data/ tree and the parquet
    # copy; none of this tooling reads either.
    echo ">>> syncing the full JSONL snapshot to $DEST/data"
    "$AWS" s3 sync "$SRC/" "$DEST/data/" --no-sign-request --delete
fi
"$AWS" s3 cp "s3://openalex/RELEASE_NOTES.txt" "$DEST/" --no-sign-request || true
"$AWS" s3 cp "s3://openalex/LICENSE.txt" "$DEST/" --no-sign-request || true

# The manifest is written last, so its presence means the release is complete;
# check every file it lists (for the entities synced) arrived at full size.
echo ">>> verifying against manifest.json"
python3 - "$DEST/data" "$@" <<'PY'
import json, os, sys
root, only = sys.argv[1], set(sys.argv[2:])
m = json.load(open(os.path.join(root, "manifest.json")))
bad = files = 0
for e in m["entities"]:
    if only and e["entity"] not in only:
        continue
    for f in e["files"]:
        files += 1
        path = os.path.join(root, f["url"].split("/data/jsonl/", 1)[1])
        if not os.path.exists(path) or os.path.getsize(path) != f["meta"]["content_length"]:
            bad += 1
            print("  missing or wrong size:", path)
print(f"release {m['date']}: {files - bad}/{files} files OK")
sys.exit(1 if bad else 0)
PY

echo ">>> done. Snapshot release:"
grep -m1 '^RELEASE' "$DEST/RELEASE_NOTES.txt" 2>/dev/null || true
du -sh "$DEST" 2>/dev/null || true

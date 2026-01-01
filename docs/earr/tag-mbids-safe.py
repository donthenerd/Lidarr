#!/usr/bin/env python3
"""
SAFE MBID tagging for MusicLibrary.
Writes to files carefully with validation.

SAFETY FEATURES:
1. Uses format-specific handlers (not easy=True)
2. Single-threaded to avoid NFS race conditions
3. Validates file after write
4. Logs all operations for audit
5. Dry-run mode by default
"""

import os
import sys
import json
import re
import shutil
import tempfile
from pathlib import Path
from datetime import datetime

# Add mutagen
sys.path.insert(0, "/mnt/eightsixes1/music-migration/pylib")
from mutagen.flac import FLAC
from mutagen.mp4 import MP4
from mutagen.id3 import ID3, TXXX
from mutagen.oggvorbis import OggVorbis

# SAFETY: Default to dry run
DRY_RUN = True  # Set to False to actually write

LIBRARY_DIR = "/mnt/eightsixes1/lidarr-digmyjam"  # Use the fresh copy!
STATE_DIR = "/mnt/eightsixes1/music-migration/state"
LOG_FILE = "/mnt/eightsixes1/music-migration/tag-mbids.log"

def log(msg):
    """Log to file and stdout."""
    ts = datetime.now().isoformat()
    line = f"[{ts}] {msg}"
    print(line)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")

def normalize(s):
    """Normalize string for matching."""
    if not s:
        return ""
    return re.sub(r'[^a-z0-9]', '', s.lower())

def build_mbid_lookup():
    """Build (artist, album) -> MBID lookup from inventory."""
    lookup = {}

    with open(f"{STATE_DIR}/inventory.json") as f:
        inv = json.load(f)

    with open(f"{STATE_DIR}/albums.json") as f:
        albums = json.load(f)

    # Map album paths to MBIDs
    path_to_mbid = {p: d.get("mbid") for p, d in albums.items() if d.get("mbid")}

    # Build lookup from file metadata
    for file_info in inv.get("files", []):
        album_path = os.path.dirname(file_info["path"])
        if album_path in path_to_mbid:
            artist = normalize(file_info.get("artist", ""))
            album = normalize(file_info.get("album", ""))
            if artist and album:
                key = (artist, album)
                if key not in lookup:
                    lookup[key] = path_to_mbid[album_path]

    return lookup

def get_flac_files(directory):
    """Get only FLAC files (safest format to modify)."""
    files = []
    for root, dirs, filenames in os.walk(directory):
        for fname in filenames:
            if fname.lower().endswith('.flac'):
                files.append(os.path.join(root, fname))
    return files

def get_tags_from_flac(filepath):
    """Safely read artist/album from FLAC."""
    try:
        audio = FLAC(filepath)
        artist = audio.get("artist", [""])[0] if audio.get("artist") else ""
        album = audio.get("album", [""])[0] if audio.get("album") else ""
        existing_mbid = audio.get("musicbrainz_albumid", [""])[0] if audio.get("musicbrainz_albumid") else ""
        return artist, album, existing_mbid
    except Exception as e:
        log(f"ERROR reading {filepath}: {e}")
        return None, None, None

def write_mbid_to_flac(filepath, mbid, dry_run=True):
    """
    Safely write MBID to FLAC file.

    Returns: (success, message)
    """
    if dry_run:
        return (True, "DRY_RUN")

    try:
        # Read the file
        audio = FLAC(filepath)

        # Get original size for validation
        original_size = os.path.getsize(filepath)

        # Set the MBID
        audio["musicbrainz_albumid"] = mbid

        # Save
        audio.save()

        # Validate: file should still exist and be roughly the same size
        if not os.path.exists(filepath):
            return (False, "FILE_DISAPPEARED")

        new_size = os.path.getsize(filepath)

        # FLAC metadata is small, size shouldn't change by more than a few KB
        size_diff = abs(new_size - original_size)
        if size_diff > 100000:  # 100KB tolerance
            return (False, f"SIZE_CHANGED_BY_{size_diff}")

        # Verify we can still read it
        verify = FLAC(filepath)
        if verify.get("musicbrainz_albumid", [""])[0] != mbid:
            return (False, "MBID_NOT_WRITTEN")

        return (True, "OK")

    except Exception as e:
        return (False, f"ERROR: {e}")

def main():
    global DRY_RUN

    # Parse args
    if "--write" in sys.argv:
        DRY_RUN = False
        log("WARNING: WRITE MODE ENABLED - Files will be modified!")
    else:
        log("DRY RUN MODE - No files will be modified. Use --write to actually tag.")

    if "--limit" in sys.argv:
        try:
            limit_idx = sys.argv.index("--limit")
            LIMIT = int(sys.argv[limit_idx + 1])
        except:
            LIMIT = 100
    else:
        LIMIT = None

    log(f"Library: {LIBRARY_DIR}")
    log(f"Limit: {LIMIT if LIMIT else 'None'}")

    log("Building MBID lookup...")
    lookup = build_mbid_lookup()
    log(f"Lookup has {len(lookup):,} artist/album combinations")

    log(f"Scanning {LIBRARY_DIR} for FLAC files...")
    files = get_flac_files(LIBRARY_DIR)
    log(f"Found {len(files):,} FLAC files")

    if LIMIT:
        files = files[:LIMIT]
        log(f"Limited to {len(files)} files")

    stats = {
        "tagged": 0,
        "already_tagged": 0,
        "no_match": 0,
        "no_tags": 0,
        "error": 0,
        "skipped": 0
    }

    log("Starting tagging...")

    for i, filepath in enumerate(files):
        if (i + 1) % 1000 == 0:
            log(f"Progress: {i+1:,}/{len(files):,} - tagged:{stats['tagged']:,} errors:{stats['error']:,}")

        # Read current tags
        artist, album, existing_mbid = get_tags_from_flac(filepath)

        if artist is None:
            stats["error"] += 1
            continue

        if not artist or not album:
            stats["no_tags"] += 1
            continue

        # Look up MBID
        key = (normalize(artist), normalize(album))
        mbid = lookup.get(key)

        if not mbid:
            stats["no_match"] += 1
            continue

        if existing_mbid == mbid:
            stats["already_tagged"] += 1
            continue

        # Write MBID
        success, msg = write_mbid_to_flac(filepath, mbid, dry_run=DRY_RUN)

        if success:
            if msg == "DRY_RUN":
                stats["skipped"] += 1
            else:
                stats["tagged"] += 1
        else:
            log(f"FAILED: {filepath} - {msg}")
            stats["error"] += 1

    log("")
    log("=" * 60)
    log("TAGGING COMPLETE")
    log(f"  Tagged: {stats['tagged']:,}")
    log(f"  Already tagged: {stats['already_tagged']:,}")
    log(f"  No MBID match: {stats['no_match']:,}")
    log(f"  No artist/album tags: {stats['no_tags']:,}")
    log(f"  Errors: {stats['error']:,}")
    if DRY_RUN:
        log(f"  Would tag (dry run): {stats['skipped']:,}")
    log("=" * 60)

    if DRY_RUN:
        log("")
        log("This was a DRY RUN. To actually tag files, run with --write")
        log("Recommend: First run with --limit 100 --write to test on small batch")

if __name__ == "__main__":
    main()

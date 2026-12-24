#!/usr/bin/env python3
"""Compute local evidence metadata for a downloaded extraction file.

Reads the file bytes and prints JSON with name, byte size, download time,
SHA-256, ZIP validation details (when applicable), and a ready-to-use note
string for the Excel checklist. Never prints file contents.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import datetime
from pathlib import Path


def compute_metadata(path: Path, extracted_at: str | None = None) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f'File not found: {path}')
    st = path.stat()
    data = path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    mtime = datetime.fromtimestamp(st.st_mtime).astimezone()
    offset = mtime.strftime('%z')
    if len(offset) == 5:
        offset = f'{offset[:3]}:{offset[3:]}'
    downloaded_at = f"{mtime.strftime('%Y-%m-%d %H:%M:%S')} {offset}"
    info: dict = {
        'name': path.name,
        'path': str(path.resolve()),
        'size_bytes': st.st_size,
        'downloaded_at': downloaded_at,
        'sha256': sha256,
    }
    if extracted_at:
        info['extracted_at'] = extracted_at
    if path.suffix.lower() == '.zip':
        try:
            with zipfile.ZipFile(path) as zf:
                names = zf.namelist()
                info['zip_entry_count'] = len(names)
                info['zip_entries'] = names[:20]
                info['zip_test_ok'] = zf.testzip() is None
        except zipfile.BadZipFile as exc:
            info['zip_error'] = str(exc)
    parts = [f'File: {path.name}', f'Size: {st.st_size:,} bytes']
    if extracted_at:
        parts.append(f'Extracted: {extracted_at}')
    parts.extend([f'Downloaded: {downloaded_at}', f'SHA-256: {sha256}'])
    info['note'] = ' | '.join(parts)
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--file', required=True, help='Downloaded file path')
    parser.add_argument('--extracted-at', help='SAP extracted timestamp with timezone, e.g. "2026-12-24 17:00:00 +07:00"')
    parser.add_argument('--note-only', action='store_true', help='Print only the note string')
    args = parser.parse_args()
    try:
        info = compute_metadata(Path(args.file), args.extracted_at)
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    if args.note_only:
        print(info['note'])
    else:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

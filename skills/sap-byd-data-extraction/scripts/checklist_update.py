#!/usr/bin/env python3
"""Safely update one row of an SAP ByDesign Extraction Objects checklist.

The script locates the row by Object Code, writes only evidence-backed fields,
optionally backs up the workbook, preserves formulas/data validation/conditional
formatting, saves atomically, and verifies the saved values.

Requires: openpyxl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment

DEFAULT_SHEET = 'Extraction Checklist'
DEFAULT_HEADER_ROW = 6
FIELD_HEADERS = {
    'status': 'Status',
    'run_id': 'Run ID',
    'extracted_date': 'Extracted Date',
    'record_count': 'Record Count',
    'owner': 'Owner / PIC',
    'notes': 'Notes / Remarks',
}
ALLOWED_STATUSES = {'Pending', 'In Progress', 'Done', 'N/A', 'Failed'}


def find_header_columns(ws, header_row: int) -> dict[str, int]:
    header_to_col: dict[str, int] = {}
    for cell in ws[header_row]:
        if cell.value is None:
            continue
        header_to_col[str(cell.value).strip()] = cell.column
    required = {'Object Code', *FIELD_HEADERS.values()}
    missing = sorted(required - header_to_col.keys())
    if missing:
        raise ValueError(f'Missing required header(s) in row {header_row}: {missing}')
    return header_to_col


def find_object_row(ws, header_cols: dict[str, int], object_code: str, first_data_row: int) -> int:
    code_col = header_cols['Object Code']
    matches = []
    for row in range(first_data_row, ws.max_row + 1):
        value = ws.cell(row=row, column=code_col).value
        if value is not None and str(value).strip() == object_code:
            matches.append(row)
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one row for Object Code {object_code!r}; found {len(matches)}')
    return matches[0]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workbook', required=True, help='Path to checklist .xlsx')
    p.add_argument('--object-code', required=True, help='Exact Object Code in the checklist')
    p.add_argument('--sheet', default=DEFAULT_SHEET)
    p.add_argument('--header-row', type=int, default=DEFAULT_HEADER_ROW)
    p.add_argument('--status', choices=sorted(ALLOWED_STATUSES))
    p.add_argument('--run-id')
    p.add_argument('--extracted-date')
    p.add_argument('--record-count', type=int)
    p.add_argument('--owner')
    p.add_argument('--notes', help='Notes / Remarks text')
    p.add_argument('--notes-file', help='Read Notes / Remarks text from a UTF-8 file')
    p.add_argument('--backup-dir', help='Directory for timestamped backup copy (recommended)')
    p.add_argument('--dry-run', action='store_true')
    return p.parse_args()


def main() -> int:
    args = parse_args()
    workbook = Path(args.workbook)
    if not workbook.is_file():
        print(json.dumps({'ok': False, 'error': f'Workbook not found: {workbook}'}), file=sys.stderr)
        return 2
    if args.notes is not None and args.notes_file is not None:
        print(json.dumps({'ok': False, 'error': 'Use --notes or --notes-file, not both.'}), file=sys.stderr)
        return 2
    notes = args.notes
    if args.notes_file is not None:
        notes = Path(args.notes_file).read_text(encoding='utf-8').strip()

    updates = {
        'status': args.status,
        'run_id': args.run_id,
        'extracted_date': args.extracted_date,
        'record_count': args.record_count,
        'owner': args.owner,
        'notes': notes,
    }
    updates = {k: v for k, v in updates.items() if v is not None}
    if not updates:
        print(json.dumps({'ok': False, 'error': 'No fields to update were supplied.'}), file=sys.stderr)
        return 2

    try:
        wb = openpyxl.load_workbook(workbook, data_only=False)
        if args.sheet not in wb.sheetnames:
            raise ValueError(f'Sheet not found: {args.sheet}; available: {wb.sheetnames}')
        ws = wb[args.sheet]
        header_cols = find_header_columns(ws, args.header_row)
        row = find_object_row(ws, header_cols, args.object_code, args.header_row + 1)

        before = {}
        for key, col in ((k, header_cols[FIELD_HEADERS[k]]) for k in FIELD_HEADERS):
            before[key] = ws.cell(row=row, column=col).value

        changes = {}
        for key, value in updates.items():
            col = header_cols[FIELD_HEADERS[key]]
            cell = ws.cell(row=row, column=col)
            cell.value = value
            if key == 'notes':
                cell.alignment = Alignment(wrap_text=True, vertical='top')
            changes[key] = {'column': cell.column_letter, 'old': before[key], 'new': value}

        result = {
            'ok': True,
            'dry_run': args.dry_run,
            'workbook': str(workbook.resolve()),
            'sheet': args.sheet,
            'object_code': args.object_code,
            'row': row,
            'changes': changes,
        }
        if args.dry_run:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0

        if args.backup_dir:
            backup_dir = Path(args.backup_dir)
            backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().astimezone().strftime('%Y%m%dT%H%M%S')
            backup = backup_dir / f'{workbook.stem}.{stamp}.xlsx'
            suffix = 1
            while backup.exists():
                backup = backup_dir / f'{workbook.stem}.{stamp}-{suffix}.xlsx'
                suffix += 1
            shutil.copy2(workbook, backup)
            result['backup'] = str(backup.resolve())

        tmp = workbook.with_name(workbook.name + '.tmp')
        wb.save(tmp)
        os.replace(tmp, workbook)

        wb2 = openpyxl.load_workbook(workbook, data_only=False)
        ws2 = wb2[args.sheet]
        header_cols2 = find_header_columns(ws2, args.header_row)
        row2 = find_object_row(ws2, header_cols2, args.object_code, args.header_row + 1)
        after = {key: ws2.cell(row=row2, column=col).value for key, col in header_cols2.items() if key in FIELD_HEADERS}
        result['verified_row'] = row2
        result['verified_row_values'] = after
        result['summary_formula_example'] = wb2['Summary by Module']['B4'].value if 'Summary by Module' in wb2.sheetnames else None
        result['sha256_workbook'] = hashlib.sha256(workbook.read_bytes()).hexdigest()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI boundary
        print(json.dumps({'ok': False, 'error': str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())

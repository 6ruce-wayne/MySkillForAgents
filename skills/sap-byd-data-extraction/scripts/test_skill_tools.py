#!/usr/bin/env python3
"""Unit tests for bundled SAP ByDesign data-extraction helpers."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import checklist_update  # noqa: E402
import file_metadata  # noqa: E402


def make_workbook(path: Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Extraction Checklist'
    headers = ['No.', 'Object Code', 'Extraction Object Name', 'Module / Category', 'Status',
               'Run ID', 'Extracted Date', 'Record Count', 'Owner / PIC', 'Notes / Remarks']
    for col, value in enumerate(headers, 1):
        ws.cell(row=6, column=col, value=value)
    ws.cell(row=7, column=1, value=1)
    ws.cell(row=7, column=2, value='ACCT_PAY_LEDGR_AC')
    ws.cell(row=7, column=3, value='Account Determination Groups Payable')
    ws.cell(row=7, column=4, value='Finance & Accounting')
    ws.cell(row=7, column=5, value='Pending')
    ws.cell(row=8, column=1, value=2)
    ws.cell(row=8, column=2, value='ACTIVITY_EMAIL')
    ws.cell(row=8, column=5, value='Pending')
    ws2 = wb.create_sheet('Summary by Module')
    ws2['A4'] = 'CRM & Sales'
    ws2['B4'] = "=COUNTIF('Extraction Checklist'!$D$7:$D$83, A4)"
    wb.save(path)


class MetadataTests(unittest.TestCase):
    def test_zip_metadata_and_note(self):
        with tempfile.TemporaryDirectory() as td:
            zip_path = Path(td) / 'sample.xml.ZIP'
            payload = b'<Workbook>hello</Workbook>'
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                zf.writestr('sample.xml', payload)
            info = file_metadata.compute_metadata(zip_path, '2026-12-24 17:00:00 +07:00')
            self.assertEqual(info['size_bytes'], zip_path.stat().st_size)
            self.assertEqual(info['sha256'], hashlib.sha256(zip_path.read_bytes()).hexdigest())
            self.assertTrue(info['zip_test_ok'])
            self.assertEqual(info['zip_entry_count'], 1)
            self.assertEqual(info['zip_entries'], ['sample.xml'])
            self.assertIn('File: sample.xml.ZIP', info['note'])
            self.assertIn('Size: ', info['note'])
            self.assertIn('Extracted: 2026-12-24 17:00:00 +07:00', info['note'])
            self.assertIn('SHA-256: ' + info['sha256'], info['note'])

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            file_metadata.compute_metadata(Path('does-not-exist.ZIP'))


class ChecklistTests(unittest.TestCase):
    def test_update_cli_preserves_formula_and_backup(self):
        with tempfile.TemporaryDirectory() as td:
            wb = Path(td) / 'checklist.xlsx'
            backup_dir = Path(td) / 'backups'
            make_workbook(wb)
            note = 'File: sample.xml.ZIP | Size: 10 bytes | SHA-256: abc'
            proc = subprocess.run(
                [
                    sys.executable, str(HERE / 'checklist_update.py'),
                    '--workbook', str(wb),
                    '--object-code', 'ACCT_PAY_LEDGR_AC',
                    '--status', 'Done',
                    '--run-id', 'FIN-ACCT_PAY-20261224-001',
                    '--extracted-date', '2026-12-24 17:00:00 +07:00',
                    '--record-count', '5330',
                    '--notes', note,
                    '--backup-dir', str(backup_dir),
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)
            self.assertTrue(result['ok'])
            self.assertEqual(result['row'], 7)
            self.assertTrue((backup_dir).is_dir() and any(backup_dir.glob('*.xlsx')))
            wb2 = openpyxl.load_workbook(wb)
            ws = wb2['Extraction Checklist']
            self.assertEqual(ws['E7'].value, 'Done')
            self.assertEqual(ws['F7'].value, 'FIN-ACCT_PAY-20261224-001')
            self.assertEqual(ws['H7'].value, 5330)
            self.assertEqual(ws['J7'].value, note)
            self.assertEqual(ws['E8'].value, 'Pending')
            self.assertEqual(wb2['Summary by Module']['B4'].value, "=COUNTIF('Extraction Checklist'!$D$7:$D$83, A4)")

    def test_unknown_object_code_fails_without_save(self):
        with tempfile.TemporaryDirectory() as td:
            wb = Path(td) / 'checklist.xlsx'
            make_workbook(wb)
            before = wb.read_bytes()
            proc = subprocess.run(
                [sys.executable, str(HERE / 'checklist_update.py'), '--workbook', str(wb),
                 '--object-code', 'MISSING', '--status', 'Done'],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(before, wb.read_bytes())


if __name__ == '__main__':
    unittest.main(verbosity=2)

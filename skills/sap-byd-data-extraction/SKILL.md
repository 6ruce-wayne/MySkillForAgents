---
name: sap-byd-data-extraction
description: Use when creating, running, monitoring, downloading, or recording SAP Business ByDesign WoC Data Extraction runs from an Excel checklist — including Application and User Management to Data Extraction, New Extraction Run, Run ID/Run Description/Extraction Object, Activate and Run, Extraction Status Finished, .xml.ZIP downloads, or updating checklist Status/Run ID/Extracted Date/Record Count/Notes with file name, size, time, and SHA-256. Triggers include "SAP ByDesign Data Extraction", "WoC Data Extraction", "RUN ID", "Extraction Object", "Extraction Status", "ดึงข้อมูล SAP ByDesign", "รายการ Extraction", and "Data Extraction Checklist". Requires explicit approval for SAP writes and downloads, and never touches pre-existing runs not created by this workflow. Use sap-bydesign-login for login-only tasks and sap-bydesign-odata for read-only OData.
metadata:
  short-description: "Run SAP ByDesign WoC Data Extraction from an Excel checklist"
---

# SAP ByDesign Data Extraction

Turn an Excel checklist of SAP Business ByDesign extraction objects into tracked Data Extraction runs: create a run in WoC, poll it until `Finished`, verify against the checklist, download original files to a flat local folder, compute file metadata, and update the checklist with evidence.

This workflow **writes/changes SAP state** (it creates and activates extraction runs). Get explicit user authorization for the SAP write action and follow the approval gates below. Do not reuse or alter existing runs that you did not create for the checklist, even when they target the same object.

## Inputs and credentials

Resolve paths and settings from the user request or the workspace:

- `<Excel Check list>` — workbook such as `SAP_ByDesign_Extraction_Objects_Checklist.xlsx` with sheet `Extraction Checklist` and columns: `No.`, `Object Code`, `Extraction Object Name`, `Module / Category`, `Status`, `Run ID`, `Extracted Date`, `Record Count`, `Owner / PIC`, `Notes / Remarks`.
- `<Download location>` — flat destination folder. Save files with the original SAP filename; do not rename, unzip, or overwrite an existing file.
- `<Tenant URL>` — confirm the target tenant explicitly. Never assume the URL in `.env` is the tenant the user meant; if they differ, pass the confirmed URL and state it in reports.
- Credentials from workspace `.env`: `SAP_BYDESIGN_URL`, `SAP_BYDESIGN_USERNAME`, `SAP_BYDESIGN_PASSWORD`. Read them inside a helper; never print, paste into chat, put in command-line arguments, or include in reports/commits. If a password is expired or a profile permission is wrong, stop and ask the user to update it locally.
- Optional Telegram progress channel: when the workspace has the `rmz-telegram-channel` skill and the user asked for progress reports, send concise milestone updates (`send`) and use `request-approval` only when an explicit approval is required. Never send credentials or raw extracted data over Telegram.

Default conventions (confirm with the user before first use):

- **Run ID**: `<ModuleAbbr>-<ObjectAbbr>-<YYYYMMDD>-<Revision>`, with local date `YYYYMMDD` and revision starting `001` (e.g. `FIN-ACCT_PAY-20261224-001`).
- **Run Description**: `<Project> - <Extraction Object Name> (<Object Code>)`.
- **Polling**: re-check each run every **5 minutes** until `Extraction Status` is terminal or all checklist runs are complete.
- **Ownership**: only process checklist objects with a Run ID created by this workflow. Record that Run ID in the checklist row.

See [references/run-id-and-excel.md](references/run-id-and-excel.md) for the abbreviation scheme, checklist column mapping, and note template.

## Safety and approval gates

1. **Preflight and approval gate** — inspect the workbook, target folder, tenant, and existing SAP runs. Report findings and ask for approval before clicking `New`.
2. **Form review gate** — open `New Extraction Run`, fill the form, capture the exact values, and stop for approval before clicking `Activate and Run`. Do not click it in the same action as filling the form.
3. **Download gate** — after a run becomes `Finished`, verify the checklist row and ask for approval before downloading.
4. **Workbook update gate** — make a backup before editing the checklist, update only evidence-backed fields, verify the file, and report. The user may pre-approve recording file metadata in Notes/Remarks; still record exactly what changed.
5. **Pilot first** — run one object through create → poll → Finished → download → update checklist with step-by-step approval. Only after the user confirms the pilot, ask once for approval to process the remaining objects in one batch.

Stop immediately and report (do not retry blindly or bypass) when:

- SAP shows `RBAM: No authorization ... DEXT_RUN ... WRITE/MODIFY` or `Activate and Run` is disabled. Ask an administrator to grant the required Data Extraction role/authorization, or use an authorized account updated in `.env`.
- Login shows password expired, locked, MFA/CAPTCHA, password-reset, certificate, or terms screens. Ask the user to complete the change locally.
- A planned Run ID already exists but is not the one this workflow created and recorded. Do not overwrite or delete it; ask the user.
- Extraction Status is `Failed`, error, or stuck; report the row/reason and leave the checklist row unchanged unless the user approves a status such as `Failed`.
- A file already exists at the destination, ZIP validation fails, or download evidence is incomplete.

## Workflow

### 0. Preflight

1. Validate credentials safely (sanitized helper output only; no secret values).
2. Inspect the workbook: row count, current statuses, blank Run IDs, duplicate Object Codes, and any cells already filled. Confirm the workbook is not open in Excel (a `~$<name>.xlsx` lock file means it is open; ask the user to close it before updating).
3. Confirm `<Download location>` exists and is flat; list existing files to avoid overwrites.
4. In SAP: sign in to the confirmed tenant, navigate to **Application and User Management > Data Extraction**. Inspect existing runs, and search for each planned Run ID to prove it is not a duplicate. Note any existing run for the same object; it is **not** yours and must not be downloaded, edited, or deleted.
5. Open `New` only to verify permission if needed, then close without saving; report the exact form state and wait for the approval gate.

### 1. Create one extraction run

1. Click `New` (or the list `New` button).
2. In the `New Extraction Run` form, confirm Status is `In Preparation`.
3. Fill required fields:
   - `Run ID` — exact value from the convention above.
   - `Run Description` — exact agreed description.
   - `Extraction Object` — choose the exact object from the value-help dropdown; it displays both name and code (e.g. `ACCT_PAY_LEDGR_AC - Account Determination Groups Payable`). With a 77-object checklist the dropdown should expose 77 options; verify the exact code, not just the label (several labels repeat).
4. Leave `Reason`, `Package Active`, `Export Code Description`, and `Selection Criteria` empty unless the user specifies otherwise.
5. Capture a screenshot/text snapshot of the populated form and **stop for approval**.
6. Click `Activate and Run`. Confirm SAP messages such as `Data Extraction MDRO run <Run ID> started successfully`, `<Run ID> has been activated`, and `Your entries have been saved.` Return to the list and confirm the new row exists with `Run Status = Active`. `Extraction Status` may be blank while the job is queued/running.
7. Report the Run ID, object, status, messages, and evidence paths; wait for approval before polling/download.

See [references/ui-workflow.md](references/ui-workflow.md) for observed UI behavior and pitfalls.

### 2. Poll extraction status

- Refresh the Data Extraction list and locate the row by the **exact Run ID link**; do not rely on row order.
- Poll every **5 minutes** while the status is blank, queued, or in progress.
- Treat `Finished` as the green path; `Failed`/error as a stop path. Record each observation timestamp and status in a local log.
- Once `Finished`, report: object, Run ID, Run Status, Extraction Status, Start Time, Processing Time, Number of Extracted Records, Finished/In Process/Failed Packages, and the timestamp of the check.
- Re-open the workbook row and verify it is not already `Done` (and that its Run ID, if present, matches this run). If not Done, ask for download approval.

### 3. Download extraction files

1. Select the correct run row without opening the Run ID link (click a non-link cell such as Extraction Object or the row selector). Verify `Extraction Files` shows files for **your exact Run ID**; the file panel may still show the previously selected run's files if selection is wrong.
2. Check file rows: status should be `Finished`; note filename, record count, displayed size, and extracted timestamp. Expected naming pattern is typically `<ObjectCode>_<RunID>_<n>.xml.ZIP`; use all packages for the run if more than one exists.
3. Download with a captured browser download (`expect_download`) and save to `<Download location>/<suggested_filename>` (flat, original name). Refuse to overwrite an existing path.
4. Verify each saved file: byte size, local download time, SHA-256, and ZIP integrity (entries and `testzip`). For multiple files, record every file.
5. Report file metadata and wait for the workbook-update approval. Do not put raw business data in chat or Telegram.

Use [scripts/file_metadata.py](scripts/file_metadata.py) to compute and format the metadata/note:

```powershell
python scripts/file_metadata.py --file "<Download location>/<filename>.xml.ZIP" --extracted-at "YYYY-MM-DD HH:MM:SS +TZ"
```

### 4. Update the Excel checklist

Update only evidence-backed cells in the matching `Object Code` row:

| Column | Value |
| --- | --- |
| `Status` | `Done` after a successful download and verification |
| `Run ID` | exact Run ID created in SAP |
| `Extracted Date` | SAP extracted timestamp (include timezone) |
| `Record Count` | numeric count from SAP `Number of Extracted Records` (e.g. `5330`, not a localized decimal string) |
| `Owner / PIC` | leave unchanged unless the user provides a value |
| `Notes / Remarks` | file metadata note: `File: <name> | Size: <n> bytes | Extracted: <timestamp> | Downloaded: <timestamp> | SHA-256: <hex>` (repeat for multiple files) |

Steps:

1. Close Excel or verify no lock file exists.
2. Back up the workbook first (e.g. under a local `.tmp/<run>/` folder; never commit raw SAP evidence or backups containing sensitive data).
3. Use `openpyxl` or [scripts/checklist_update.py](scripts/checklist_update.py) to update only the target row; preserve formulas, data validation, conditional formatting, and existing styles.
4. Note: `openpyxl` does not calculate formula cached values. If LibreOffice is available, recalculate; otherwise state that Excel/LibreOffice will recalculate on open. Verify the saved workbook by reopening and checking the row and summary formulas.
5. Report the exact changes and workbook hash/path; wait for user confirmation of the pilot before the remaining batch.

Example:

```powershell
python scripts/checklist_update.py `
  --workbook "<Excel Check list>" `
  --object-code "<Object Code>" `
  --status Done `
  --run-id "<Run ID>" `
  --extracted-date "YYYY-MM-DD HH:MM:SS +TZ" `
  --record-count 5330 `
  --notes "File: <name> | Size: <bytes> bytes | Extracted: <timestamp> | Downloaded: <timestamp> | SHA-256: <hex>" `
  --backup-dir ".tmp/data-extraction-backups"
```

### 5. Remaining objects (batch)

After the pilot is confirmed:

1. Ask once for approval to process all remaining checklist objects.
2. Create runs in checklist order, checking duplicate Run IDs first. Record each created Run ID/status in a run log and update the workbook or a local state file only as approved.
3. Poll every 5 minutes across created runs until each reaches a terminal state.
4. For each `Finished` and not-yet-`Done` object, download to the flat folder with original names, compute metadata, verify, and update its checklist row exactly as in the pilot.
5. Report totals (Done, Pending, In Progress, Failed/N/A) and any blockers, plus evidence/log paths. Never claim coverage/completeness beyond what was observed; downloaded/generated files are not yet independent reconciliation or migration acceptance.

## UI pitfalls observed in real SAP ByDesign sessions

- SAP UI5 element IDs (`__field15-inner`, `__button77`, `__table0_r5`, …) are dynamic; prefer labels, visible text, roles, and exact current DOM queries. Resolve labels to the current input rather than hard-coding IDs across sessions.
- The sidebar item `Application and User Management` opens a work-center overview; the `Data Extraction` link is under the work center navigation/menu. The screen title is `Data Extraction` with selector `All Data Extractions`.
- A blue message `You are not authorized to change the data` can appear even when actions are permitted; the definitive permission test is opening `New` and checking for RBAM errors and whether `Activate and Run` is enabled.
- `Extraction Status` on the list can be empty immediately after activation; wait for the poll interval rather than interpreting blank as failure.
- Clicking the `Run ID` link opens the run detail page (no file list); select the row via a non-link cell to bring up `Extraction Files`.
- The `Refresh` icon inside the search field has title `Refresh`; use it before reading status to avoid stale list data.
- File sizes and record counts in SAP UI are locale-formatted; compute actual SHA-256/size from saved bytes and store `Record Count` as the numeric SAP value. Validate ZIP contents without printing sensitive XML.
- Existing runs from other users/processes may share the same object; never confuse their file names (e.g. an older `<ObjectCode>_<oldRunId>_*.xml.ZIP`) with yours.

## Bundled scripts and references

- [references/ui-workflow.md](references/ui-workflow.md) — detailed observed UI flow, field mapping, and failure modes.
- [references/run-id-and-excel.md](references/run-id-and-excel.md) — Run ID/description conventions, module/object abbreviations, and checklist note format.
- [scripts/checklist_update.py](scripts/checklist_update.py) — safe single-row workbook update with backup/verify.
- [scripts/file_metadata.py](scripts/file_metadata.py) — size/mtime/SHA-256/ZIP metadata and note builder.
- [scripts/sap_browser.py](scripts/sap_browser.py) — optional Playwright/Edge CDP login and evidence helper; reads credentials from `.env` internally and never prints secrets.
- [scripts/test_skill_tools.py](scripts/test_skill_tools.py) — unit tests for the workbook and metadata helpers.

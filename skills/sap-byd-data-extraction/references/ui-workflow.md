# SAP ByDesign WoC Data Extraction — UI workflow notes

Observed with a real SAP Business ByDesign tenant through Edge/Chromium. SAP UI5 IDs and layout can change; use labels/visible text and re-read the page rather than hard-coding generated IDs.

## Navigation

1. Sign in to the confirmed tenant URL using `.env` credentials.
2. Use the work-center navigation sidebar → `Application and User Management`.
3. Click `Data Extraction` in the overview (it appears under the data/task management area, near `Shopping Cart Management`).
4. The list screen is titled `Data Extraction` with selector `All Data Extractions`, `Group By`, search field, and action buttons `Edit`, `New`, `Change Status`.
5. A blue message `You are not authorized to change the data` may appear in the message area. Check `New` permission directly: if the form opens with `Status = In Preparation`, `Activate and Run` enabled, and no RBAM error, creation is allowed. If SAP shows `RBAM: No authorization for 'BuiltIn <default> WRITE' on 'BONodeProxy <default> DEXT_RUN <default> ROOT' ...` or `Skip operation 'MODIFY' on 'BONode (proxy_name) DEXT_RUN *'`, stop and request the missing Data Extraction authorization/business role for the user.

## List grid columns

The direct row cells (after the selection cell) appear in this order:

0. selection cell (empty)
1. Extraction Object
2. Run ID (link; clicking opens run detail)
3. Run Description
4. Run Status (`Active`, `Obsolete`, `In Revision`, ...)
5. Extraction Status (`Finished`, blank/queued/running, `Failed`, ...)
6. Start Time (tenant display timezone)
7. Processing Time
8. Number of Extracted Records (locale formatted; e.g. `5.330`)
9. Reason
10. Finished Packages
11. Packages in Process
12. Failed Packages

The list is rendered with nested tables; query the leaf row, for example find the `<a>` whose text exactly equals the Run ID, then take `a.closest('tr.sapBUiListRow')` and read its direct `<td>` children. Do not rely on row index because other runs can exist.

## New Extraction Run form

After clicking `New`, confirm these fields and labels:

- Status: `In Preparation` (read-only)
- `Run ID` (required; text input)
- `Run Description` (text input)
- `Extraction Object` (required; value-help dropdown showing both object name and code)
- `Reason` (leave blank unless specified)
- Control Parameters: `Package Active` checkbox, `Export Code Description` checkbox (leave unchecked unless specified)
- Selection Criteria: `Add Row` / `Remove` (leave empty unless specified)

Fill the form, capture a screenshot and exact field values, then **pause for human approval** before `Activate and Run`.

On successful `Activate and Run`, SAP shows success message strips:

- `Data Extraction MDRO run <Run ID> started successfully`
- `Data Extraction MDRO run <Run ID> has been activated`
- `Your entries have been saved.`

The app returns to the list; the new row appears with `Run Status = Active` and usually a blank `Extraction Status` until the job starts/finishes.

## Polling

- Click the refresh icon inside the search field (title `Refresh`; e.g. `[title="Refresh"]` in the list pane) and wait a few seconds.
- Locate the row by exact Run ID.
- Poll every 5 minutes per the agreed cadence. Stop polling on `Finished` or `Failed`; persist each observation timestamp and row snapshot in a local status log.
- Blank extraction status is not proof of failure; report it as queued/running until terminal.

## Selecting a run and downloading files

- **Do not click the Run ID link** when you want the file list; it opens a detail page without Extraction Files.
- Select the row by clicking a non-link cell (e.g. Extraction Object cell) or the selection column. Verify `Extraction Files` rows belong to the exact Run ID.
- File names follow a pattern like `<ObjectCode>_<RunID>_<packageNumber>.xml.ZIP` (for example `ACCT_PAY_LEDGR_AC_FIN-ACCT_PAY-20261224-001_1.xml.ZIP`). Multiple packages may exist; download all for that run.
- File rows show `File Status` (`Finished`), `Number of Extracted Records`, `File Size ( in MB )`, and `Extracted On`.
- Use Playwright `page.expect_download()` around the `Download File` click and `download.save_as(destination)`. Playwright reports `suggested_filename`; save it unchanged in the flat destination folder. Never overwrite an existing target.
- Verify the saved bytes: size, timestamp, SHA-256, and ZIP entries/`testzip()`. Do not print XML contents to logs or chat.

## Other observed behavior

- A pre-existing run for the same extraction object may exist (same object, different Run ID). It is outside this workflow; never download, change, or delete it.
- The list's `Extraction Files` area shows files for the currently selected run; after selecting your row, confirm exact filename includes your Run ID.
- SAP detail view of a completed run has Status/General Data but no file list.
- Check the `.xlsx` lock file (`~$<filename>.xlsx`) before editing the workbook; if present, ask the user to close Excel.
- `openpyxl` preserves formulas/data validation/conditional formatting in this workbook but does not recalculate cached formula results. Verify formulas after save and note that Excel/LibreOffice will recalc on open.

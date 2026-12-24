# SAP ByDesign Data Extraction (`sap-byd-data-extraction`)

Skill สำหรับทำงานกับ **SAP Business ByDesign — Application and User Management > Data Extraction** จาก Excel Checklist แบบครบวงจร: สร้าง Run ผ่าน WoC, กรอก Run ID / Run Description / Extraction Object, กด `Activate and Run`, ตรวจ `Extraction Status` ทุก 5 นาทีจนเป็น `Finished`, ดาวน์โหลดไฟล์ `.xml.ZIP` ไปเก็บ flat ด้วยชื่อเดิม, คำนวณขนาด/เวลา/SHA-256 และอัปเดต Excel Checklist พร้อมหลักฐาน

## ความสามารถหลัก

- **Create Run**: เปิด `New Extraction Run` กรอก `Run ID` ตามรูปแบบ `<ModuleAbbr>-<ObjectAbbr>-<YYYYMMDD>-<Revision>` (เริ่ม `001`) และ `Run Description` จากนั้นเลือก `Extraction Object` ให้ตรงรหัส
- **Approval gates**: แบ่งขั้นตอน Preflight → ตรวจฟอร์มก่อน `Activate and Run` → ตรวจ Status → ขออนุมัติ Download → ตรวจสอบก่อนแก้ Excel และทำ Pilot 1 Object ก่อนทำที่เหลือ
- **Monitor**: ตรวจ `Extraction Status` ทุก 5 นาที, จัดการกรณี status ว่าง/queued, `Finished`, `Failed` และบันทึก log หลักฐาน
- **Download + Evidence**: ดาวน์โหลดไฟล์ต้นฉบับไปโฟลเดอร์ปลายทางแบบ flat ไม่เปลี่ยนชื่อ/ไม่ overwrite, ตรวจ ZIP, คำนวณ SHA-256 และบันทึกเวลา
- **Checklist update**: อัปเดต Status/Run ID/Extracted Date/Record Count และ Notes/Remarks (`File`, `Size`, `Extracted`, `Downloaded`, `SHA-256`) โดยรักษาสูตร Data Validation และ Conditional Formatting
- **Safety**: อ่าน credential จาก `.env` ภายใน helper เท่านั้น, หยุดเมื่อเจอ permission/RBAM error, password expired, MFA/CAPTCHA, Run ID ซ้ำ หรือไฟล์ปลายทางมีอยู่แล้ว; ไม่แตะ Run เดิมที่ไม่ได้สร้างใน workflow นี้ vàไม่นำข้อมูล SAP ดิบออกสู่รายงานสาธารณะ
- **Telegram (optional)**: หาก workspace มี skill `rmz-telegram-channel` และผู้ใช้ร้องขอ สามารถส่งความคืบหน้าผ่าน Telegram Bot ได้ (`send` / `request-approval`)

## โครงสร้างไฟล์ (Files)

- [`SKILL.md`](./SKILL.md) — คำสั่งและ workflow หลักสำหรับ Agent
- [`agents/openai.yaml`](./agents/openai.yaml) — metadata สำหรับ OpenAI/Codex skill interface
- [`references/ui-workflow.md`](./references/ui-workflow.md) — รายละเอียด UI ที่สังเกตจริง, field mapping, Pitfalls และขั้นตอน Download/Refresh
- [`references/run-id-and-excel.md`](./references/run-id-and-excel.md) — รูปแบบ RUN ID, ตาราง Module/Object abbreviation, การ map คอลัมน์ Excel และ Note template
- [`scripts/checklist_update.py`](./scripts/checklist_update.py) — อัปเดต workbook ทีละ Object Code พร้อม backup/atomic save/verify
- [`scripts/file_metadata.py`](./scripts/file_metadata.py) — คำนวณชื่อ/ขนาด/เวลา/SHA-256/ตรวจ ZIP และสร้าง note string
- [`scripts/sap_browser.py`](./scripts/sap_browser.py) — helper (optional) สำหรับเปิด Edge/Chrome ผ่าน CDP, login SAP ด้วย `.env` และเก็บ screenshot/text โดยไม่พิมพ์ secret
- [`scripts/test_skill_tools.py`](./scripts/test_skill_tools.py) — unit tests ของ helper

## ความต้องการของระบบ

- Python 3.10+ และ `openpyxl` สำหรับ scripts จัดการ Excel
- Python Playwright + ติดตั้ง Microsoft Edge หรือ Google Chrome (สำหรับ `sap_browser.py` และ browser automation)
- ไฟล์ `.env` ที่ workspace root (ห้าม commit):

```dotenv
SAP_BYDESIGN_URL=https://<tenant>.sapbydesign.com/
SAP_BYDESIGN_USERNAME=<username>
SAP_BYDESIGN_PASSWORD=<password>
```

- Excel Checklist ที่มี sheet `Extraction Checklist` และคอลัมน์ `No.`, `Object Code`, `Extraction Object Name`, `Module / Category`, `Status`, `Run ID`, `Extracted Date`, `Record Count`, `Owner / PIC`, `Notes / Remarks`
- โฟลเดอร์ปลายทางสำหรับดาวน์โหลด (flat folder)
- Optional: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_ALLOWED_USER_IDS` หากใช้ `rmz-telegram-channel`

## ตัวอย่างการใช้งาน

### 1. ตรวจไฟล์ที่ดาวน์โหลดและสร้าง Note

```powershell
python skills/sap-byd-data-extraction/scripts/file_metadata.py `
  --file "C:\path\to\download\OBJECTCODE_RUNID_1.xml.ZIP" `
  --extracted-at "2026-12-24 17:00:00 +07:00"
```

ผลลัพธ์ JSON ประกอบด้วย `name`, `size_bytes`, `downloaded_at`, `sha256`, `zip_entries`, `zip_test_ok` และ `note`

### 2. อัปเดตแถวใน Excel Checklist

```powershell
python skills/sap-byd-data-extraction/scripts/checklist_update.py `
  --workbook "C:\path\to\SAP_ByDesign_Extraction_Objects_Checklist.xlsx" `
  --object-code "ACCT_PAY_LEDGR_AC" `
  --status Done `
  --run-id "FIN-ACCT_PAY-20261224-001" `
  --extracted-date "2026-12-24 17:00:00 +07:00" `
  --record-count 5330 `
  --notes "File: ACCT_PAY_LEDGR_AC_FIN-ACCT_PAY-20261224-001_1.xml.ZIP | Size: 31,474 bytes | Extracted: 2026-12-24 17:00:00 +07:00 | Downloaded: 2026-12-24 17:06:10 +07:00 | SHA-256: f377be49af0e3c3907972f184f512c42b0949c0db467fc55b14dcc2bce76739a" `
  --backup-dir ".tmp/data-extraction-backups"
```

> ตัวอย่างข้างต้นเป็นค่าจาก Pilot ในอดีต ไม่ใช่ค่าที่ควรนำไปใช้กับ Object อื่นโดยไม่อ่านไฟล์จริง

### 3. ตรวจ session SAP (optional)

```powershell
python skills/sap-byd-data-extraction/scripts/sap_browser.py `
  --env .env --out ".tmp/sap-login-check" --profile-dir ".tmp/sap-browser-profile"
```

### 4. ทดสอบ helper

```powershell
python skills/sap-byd-data-extraction/scripts/test_skill_tools.py
```

## Safety Notes

- Skill นี้เป็นการ **write/action ใน SAP** (สร้างและ activate Extraction Run) ต้องได้รับอนุมัติชัดเจนจากผู้ใช้ก่อนทุกขั้นตอนสำคัญ
- Access ของ `.env` ต้องตรงกับ tenant ที่ผู้ใช้ยืนยัน; ถ้า `SAP_BYDESIGN_URL` ไม่ตรงกับ tenant เป้าหมาย ให้ระบุ `--url` และยืนยันก่อนทำรายการ
- ห้ามแตะ/ดาวน์โหลด/ลบ Run เดิมของระบบหรือของผู้ใช้อื่น แม้จะชื่อ Object เดียวกัน
- เก็บไฟล์ที่ดาวน์โหลดและหลักฐานไว้ในเครื่อง/local ที่กำหนด ไม่อัปโหลดขึ้น repo สาธารณะหรือ Canva; ห้ามพิมพ์ raw XML/ข้อมูลธุรกิจลง chat/Telegram
- ตรวจ `.xlsx` lock file (`~$...xlsx`) ก่อนแก้ Excel และ backup ก่อนทุกครั้ง
- `openpyxl` ไม่ recalculate cached formula values — หากมี LibreOffice ให้ recalc หลังแก้ หรือแจ้งว่า Excel/LibreOffice จะคำนวณเมื่อเปิดไฟล์

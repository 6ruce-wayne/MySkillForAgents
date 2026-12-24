# RMZ Telegram Channel (`rmz-telegram-channel`)

ช่องทางติดต่อผู้ใช้ผ่าน Telegram Bot สำหรับให้ AI Agent **รายงานผล/คำตอบ**, **ขออนุมัติก่อนทำงานสำคัญ**, และ **รับคำสั่งหรือข้อความตอบกลับ** จากผู้ใช้ โดยอ่าน Token จากไฟล์ `.env` ใน workspace เท่านั้น ไม่พิมพ์หรือส่ง Token ออกไปในผลลัพธ์

## ความสามารถหลัก

- **รายงานผล (`send`)**: ส่งข้อความ/สรุปงาน รองรับข้อความยาวโดยแบ่ง chunk อัตโนมัติ, อ่านจาก `--text`, `--text-file` หรือ stdin, รองรับ `plain` และ `html`
- **ขออนุมัติ (`request-approval`, `wait-approval`)**: ส่งข้อความพร้อมปุ่ม inline `✅ Approve` / `❌ Reject` หรือตอบกลับด้วย `/approve <request-id>` / `/reject <request-id>` และคืนผลเป็น JSON (`approved`, `rejected`, `expired`, `pending`)
- **รับคำสั่ง (`listen`)**: polling แบบกำหนดเวลา รับเฉพาะข้อความจาก user/chat ที่อนุญาต, แยก `command`/`args`, เก็บ `offset` ต่อเนื่อง และเก็บข้อความที่เข้ามาระหว่างรออนุมัติไว้ใน inbox
- **ตรวจสอบ/ตั้งค่า (`whoami`, `discover`)**: ตรวจสอบตัวตน bot และค้นหา chat ID/user ID ล่าสุดจากข้อความที่ส่งเข้า bot
- **State ภายในเครื่อง**: เก็บที่ `.tmp/telegram-channel/` (ไม่เก็บ Token) พร้อม lock ป้องกัน poller หลายตัวชนกัน

## โครงสร้างไฟล์ (Files)

- [`SKILL.md`](./SKILL.md) — คำสั่งและ workflow สำหรับ Agent
- [`agents/openai.yaml`](./agents/openai.yaml) — metadata สำหรับ OpenAI/Codex skill interface
- [`scripts/telegram-channel.mjs`](./scripts/telegram-channel.mjs) — CLI helper (Node.js 24 built-ins เท่านั้น)
- [`scripts/telegram-channel.test.mjs`](./scripts/telegram-channel.test.mjs) — ชุดทดสอบด้วย `node --test`

## การตั้งค่า `.env`

สร้าง/แก้ไฟล์ `.env` ที่ workspace root (ห้าม commit ไฟล์นี้):

```dotenv
TELEGRAM_BOT_TOKEN=123456789:replace-with-token-from-botfather
TELEGRAM_CHAT_ID=123456789
TELEGRAM_ALLOWED_USER_IDS=123456789
```

- `TELEGRAM_BOT_TOKEN` — **จำเป็น** ได้จาก @BotFather
- `TELEGRAM_CHAT_ID` — แชตปลายทางเริ่มต้นสำหรับส่งข้อความ/ขออนุมัติ และเป็นแชตเดียวที่รับคำสั่งในแชตส่วนตัว
- `TELEGRAM_ALLOWED_USER_IDS` — ไม่บังคับ เป็นรายการ numeric user ID คั่นด้วย comma; ถ้าไม่ใส่จะใช้ `TELEGRAM_CHAT_ID` สำหรับแชตส่วนตัว (ถ้าเป็นกลุ่มให้ระบุ user ID ของผู้ใช้เองชัดเจน)

### ขอ chat ID เมื่อยังไม่รู้ค่า

1. ใส่ `TELEGRAM_BOT_TOKEN` ใน `.env`
2. ส่ง `/start` หรือข้อความใด ๆ ไปที่ bot จาก Telegram ของคุณ
3. รัน:

```powershell
node ".agents/skills/rmz-telegram-channel/scripts/telegram-channel.mjs" discover
```

4. นำ `chat_id` และ `user_ids` ที่ได้ไปใส่ใน `.env` แล้วตรวจสอบด้วย `whoami`

## ตัวอย่างการใช้งาน

```powershell
# ตรวจสอบ bot และการตั้งค่า
node ".agents/skills/rmz-telegram-channel/scripts/telegram-channel.mjs" whoami

# ส่งรายงานผล
node ".agents/skills/rmz-telegram-channel/scripts/telegram-channel.mjs" send --text "สรุปผล: สำเร็จ 12 รายการ"

# ขออนุมัติและรอผลสูงสุด 300 วินาที
node ".agents/skills/rmz-telegram-channel/scripts/telegram-channel.mjs" request-approval --text "ขออนุมัติดำเนินการต่อหรือไม่?" --wait-seconds 300 --expires-seconds 3600

# รอผลอนุมัติต่อจาก request_id เดิม
node ".agents/skills/rmz-telegram-channel/scripts/telegram-channel.mjs" wait-approval --id "<request-id>" --wait-seconds 300

# รับคำสั่งแบบ long-poll สูงสุด 30 วินาที
node ".agents/skills/rmz-telegram-channel/scripts/telegram-channel.mjs" listen --wait-seconds 30
```

> ดำเนินการต่อหลังขออนุมัติเฉพาะเมื่อผลลัพธ์ JSON มี `status: "approved"` และ `approved: true` เท่านั้น — `pending`, `expired` หรือ timeout ไม่ถือเป็นการอนุมัติ

## ความปลอดภัย

- รับเฉพาะ callback/ข้อความจาก `TELEGRAM_ALLOWED_USER_IDS` **และ** `TELEGRAM_CHAT_ID` ที่กำหนดไว้เท่านั้น
- ไม่พิมพ์ Token, ไม่ใส่ Token ใน command-line arguments และไม่บันทึก Token ลง state
- ใช้ `.tmp/telegram-channel/` เป็น state ภายในเครื่อง (ควรอยู่ใน `.gitignore`)
- มี poller ได้เพียงตัวเดียวต่อ state directory; ถ้าได้ HTTP 409 จาก Telegram ให้หยุดและตรวจสอบ webhook/consumer อื่นก่อน

## การทดสอบ

```powershell
node --test ".agents/skills/rmz-telegram-channel/scripts/telegram-channel.test.mjs"
```

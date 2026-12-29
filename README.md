# MySkillForAgents

Repository รวบรวม Custom Skills, Lifecycle Hooks และ Workflow Rules สำหรับนำไปใช้งานกับ **AI Agent Harnesses** (เช่น Antigravity, Claude Code, Gemini CLI, Cursor, OpenCode)

สร้างและดูแลโดย **ปริญญา กันชัย (Parinya Kanchai)** — [rmzstudio.xyz](https://rmzstudio.xyz)

---

## 📦 รายการ Skills ใน Repository นี้

| Skill | หมวดหมู่ | รายละเอียด | Path |
| :--- | :--- | :--- | :--- |
| **`scope`** | Context & Workflow Guard | จัดการ Context Window (100k `/compact`, 200k บันทึก `STATUS.md` + `/clear` หรือ `/new`), เตือนเมื่อโหลด Skill > 20k tokens, บล็อกการ Read ไฟล์ > 600 บรรทัดทั้งไฟล์ในครั้งแรก (ส่งซ้ำครั้งที่ 2 ผ่าน), และบังคับอัปเดต `README.md` ก่อนจบงาน | [`skills/scope/`](./skills/scope/) |
| **`rloop`** | SDLC Multi-Agent Loop | ลูปพัฒนาแอปครบวงจร 6 Subagents (`Planner` → `Designer` → `Developer` → `Tester` → `Deploy` → `Maintenance` → `Planner`) พร้อมส่งต่อผ่าน Git Commit, ตรวจกฎขัดแย้ง, บันทึก `AGENTS.md` เมื่อผิดซ้ำ 2 ครั้ง + Hook บล็อกอัตโนมัติ, ล็อกเทสต์ที่ fail, บังคับอนุมัติรอบแรกทีละขั้นจนกว่าจะยืนยัน Test/Hook/Rollback | [`skills/rloop/`](./skills/rloop/) |
| **`rmz-telegram-channel`** | Telegram Bot Channel | ช่องทางติดต่อผู้ใช้ผ่าน Telegram Bot สำหรับรายงานผล/คำตอบ, ขออนุมัติด้วยปุ่ม inline หรือ `/approve` `/reject`, และรับคำสั่ง/ข้อความด้วย polling พร้อมกรองเฉพาะ user/chat ที่อนุญาต; อ่าน Token จาก `.env` เท่านั้นและไม่พิมพ์ Token ออกมา | [`skills/rmz-telegram-channel/`](./skills/rmz-telegram-channel/) |
| **`sap-byd-data-extraction`** | SAP Business ByDesign Data Extraction | สร้าง/ตรวจสอบ/ดาวน์โหลด SAP ByDesign WoC Data Extraction runs จาก Excel Checklist: กรอก New Extraction Run, `Activate and Run`, poll `Extraction Status` ทุก 5 นาที, ดาวน์โหลดไฟล์ `.xml.ZIP` แบบ flat ชื่อเดิม, คำนวณขนาด/เวลา/SHA-256 และอัปเดต Checklist พร้อม approval gates และ helper scripts | [`skills/sap-byd-data-extraction/`](./skills/sap-byd-data-extraction/) |
| **`shot-cartoon-video`** | Video Production / Storytelling | ผลิตวิดีโอเล่าเรื่องไวรัลครบวงจร (Long-Form 10–14 นาที & Short-Form YT Shorts / FB Reels / Micro-Loop) ด้วย ElevenLabs (`eleven_v4`, `th` จาก `.env`) + `/lemo-opuscar` สไตล์ `Sci-Fi Sitcom Toon` (`scifi-toon`) พร้อมตัวละครออริจินัลเฉพาะตอน, ระบบกันหัวข้อซ้ำ, ซับไตเติลไทยฝังในคลิป, และ Metadata/Pinned Comment/Thumbnail | [`skills/shot-cartoon-video/`](./skills/shot-cartoon-video/) |
| **`shot-news-video`** | Video Production / Historical News | ผลิตคลิปข่าวสั้นแนวตั้ง 9:16 (1080×1920, 30fps, ค่าเริ่มต้น 58 วินาที) "ข่าวดังวันนี้ในอดีต" ด้วย `pan-paper-collage-news` (กระดาษหนังสือพิมพ์ฉีก 2.5D, เทปแปะ, ลูกศร/วงกลมหมึกแดง, ตัวเลขวิ่ง, ใบเสร็จต้นทุน, ฟิล์มเกรน 35mm): ค้น Google, คัดกรองความเสี่ยงทางกฎหมาย 10 หัวข้อ, Fact-Check, บท 4–5 ฉากพร้อม approval gate, เสียงพากย์ไทย ElevenLabs (`.env`) มาสเตอร์ −14 LUFS, ซับไทย `Kanit` ไร้กล่องดำใน Safe Zone และ `selftest` + `contact-sheet` QA | [`skills/shot-news-video/`](./skills/shot-news-video/) |

---

## 🗂️ โครงสร้างโปรเจกต์ (Repository Structure)

```text
MySkillForAgents/
├── plugin.json                        # Manifest สำหรับติดตั้งเป็น Plugin ทั้งชุด
├── hooks.json                         # Lifecycle Hooks (PreToolUse, PreInvocation, Stop)
├── rules/
│   └── AGENTS.md                      # Global Rules สำหรับ AI Harness
└── skills/
    ├── scope/
    │   ├── SKILL.md                   # คำสั่งหลักของ Skill "scope"
    │   ├── README.md                  # เอกสารอธิบายการทำงานของ Skill "scope"
    │   └── scripts/
    │       └── scope-hook.cjs         # Hook Engine (Node.js)
    ├── rloop/
    │   ├── SKILL.md                   # คำสั่งหลักของ Skill "rloop" (SDLC Loop)
    │   ├── README.md                  # เอกสารอธิบายการทำงานของ Skill "rloop"
    │   ├── references/
    │   │   └── agents.md              # บทบาทและ System Prompt ของ 6 Subagents
    │   ├── resources/
    │   │   ├── templates.md           # เทมเพลต intent.md, spec.md, plan.md, state.json
    │   │   └── hooks.json             # ตัวอย่างการตั้งค่า Hook ระดับโปรเจกต์
    │   └── scripts/
    │       └── rloop_guard.py         # Hook บล็อกกฎ 2-Strike, ล็อกเทสต์, ห้ามแตะโค้ดเฟส Maintenance
    ├── rmz-telegram-channel/
    │   ├── SKILL.md                   # คำสั่งหลักของ Skill "rmz-telegram-channel"
    │   ├── README.md                  # เอกสารอธิบายการทำงานและการตั้งค่า `.env`
    │   ├── agents/
    │   │   └── openai.yaml            # Metadata สำหรับ OpenAI/Codex skill interface
    │   └── scripts/
    │       ├── telegram-channel.mjs   # CLI helper สำหรับ send, approval, listen, discover
    │       └── telegram-channel.test.mjs # ชุดทดสอบ Node.js
    ├── sap-byd-data-extraction/
    │   ├── SKILL.md                   # คำสั่งหลักของ Skill "sap-byd-data-extraction"
    │   ├── README.md                  # เอกสารอธิบายวิธีใช้และความปลอดภัย
    │   ├── agents/
    │   │   └── openai.yaml            # Metadata สำหรับ OpenAI/Codex skill interface
    │   ├── references/
    │   │   ├── ui-workflow.md         # ขั้นตอน UI, field mapping และ pitfalls
    │   │   └── run-id-and-excel.md    # รูปแบบ RUN ID, abbreviation, Excel mapping
    │   └── scripts/
    │       ├── checklist_update.py    # อัปเดต Checklist พร้อม backup/verify
    │       ├── file_metadata.py       # ขนาด/เวลา/SHA-256/ตรวจ ZIP + note
    │       ├── sap_browser.py         # Helper เปิด browser/login ผ่าน .env (optional)
    │       └── test_skill_tools.py    # Unit tests
    ├── shot-cartoon-video/
    │   ├── SKILL.md                   # คำสั่งหลักของ Skill "shot-cartoon-video"
    │   ├── README.md                  # เอกสารอธิบายขั้นตอนและการตั้งค่า `.env`
    │   ├── completed_topics.md        # ทะเบียนหัวข้อที่ทำไปแล้วสำหรับป้องกันซ้ำ (template ว่าง)
    │   └── agents/
    │       └── openai.yaml            # Metadata สำหรับ OpenAI/Codex skill interface
    └── shot-news-video/
        ├── SKILL.md                   # คำสั่งหลักของ Skill "shot-news-video"
        ├── README.md                  # เอกสารอธิบายขั้นตอนและการตั้งค่า `.env`
        ├── completed_topics.md        # ทะเบียนหัวข้อที่ทำไปแล้วสำหรับป้องกันซ้ำ (template ว่าง)
        ├── references/
        │   └── spec-58s-template.json # เทมเพลตสเปก 5 ฉาก 58 วินาทีสำหรับ pan-paper-collage-news
        └── agents/
            └── openai.yaml            # Metadata สำหรับ OpenAI/Codex skill interface
```

---

## 🚀 วิธีนำไปใช้งาน (Installation)

### 1. ติดตั้งด้วย `npx skills` หรือ Clone ลง Global Config

```bash
# Clone repository
git clone https://github.com/6ruce-wayne/MySkillForAgents.git

# คัดลอก skills ("scope", "rloop", "rmz-telegram-channel", "sap-byd-data-extraction", "shot-cartoon-video", "shot-news-video"), rules และ hooks ไปยัง Global Config ของ Antigravity / Gemini
cp -r MySkillForAgents/skills/scope ~/.gemini/config/skills/scope
cp -r MySkillForAgents/skills/rloop ~/.gemini/config/skills/rloop
cp -r MySkillForAgents/skills/rmz-telegram-channel ~/.gemini/config/skills/rmz-telegram-channel
cp -r MySkillForAgents/skills/sap-byd-data-extraction ~/.gemini/config/skills/sap-byd-data-extraction
cp -r MySkillForAgents/skills/shot-cartoon-video ~/.gemini/config/skills/shot-cartoon-video
cp -r MySkillForAgents/skills/shot-news-video ~/.gemini/config/skills/shot-news-video
cp MySkillForAgents/rules/AGENTS.md ~/.gemini/config/AGENTS.md
cp MySkillForAgents/hooks.json ~/.gemini/config/hooks.json
```

### 2. การตรวจสอบสถานะการทำงานของ `scope`

```bash
node ~/.gemini/config/skills/scope/scripts/scope-hook.cjs status
```

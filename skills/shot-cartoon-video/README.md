# Shot Cartoon Video (`shot-cartoon-video`)

Workflow ผลิตวิดีโอเล่าเรื่องไวรัลครบวงจร (**Long-Form 10–14 นาที** และ **Short-Form YT Shorts / FB Reels / Micro-Loop 38–52 วินาที**) ตั้งแต่คิดหัวข้อแบบกันซ้ำ เขียนบทพากย์ สังเคราะห์เสียงพากย์ภาษาไทยผ่าน ElevenLabs (`eleven_v4`, `th`) ไปจนถึงเรนเดอร์แอนิเมชัน 2D ด้วยโค้ดผ่าน `/lemo-opuscar` สไตล์ `Sci-Fi Sitcom Toon` (`scifi-toon`) พร้อมตัวละครออริจินัลเฉพาะตอนและซับไตเติลไทยฝังในคลิป

## ภาพรวม Pipeline 7 ขั้นตอน

1. **หัวข้อ + บทพากย์ (VO Script)** — ตรวจทะเบียนกันซ้ำใน `completed_topics.md`, เสนอหัวข้อใหม่ 5 เรื่อง และเขียนบทพากย์พูดล้วน (`script_[topic].txt`) ตามกฎ Short-Form Viral / Script DNA
2. **เสียงพากย์ไทย (ElevenLabs TTS)** — สังเคราะห์เสียงด้วยโมเดล `eleven_v4` ภาษาไทย (`language_code: "th"`) โดยอ่านค่า API key และ Voice ID จากไฟล์ `.env` และปรับจังหวะอัตโนมัติ (`atempo`) ให้เข้าช่วง 38–52 วินาทีสำหรับ Shorts
3. **Unified Timing Pipeline** — สร้าง `env.json`, `subs.json`, `.srt` และตาราง Timecode Map ที่ซิงก์ตรงกันจากไฟล์เสียงจริง
4. **Cast & `TREATMENT.md`** — ออกแบบตัวละครออริจินัลเฉพาะเนื้อหาของตอน (ไม่ใช้ stick-figure เดิมและหลีกเลี่ยงลิขสิทธิ์) พร้อม World Palettes และแผนช็อต
5. **สร้างโค้ด `/lemo-opuscar` (`scifi-toon`)** — เขียนโค้ดแอนิเมชัน 2D (line boil, flat fills, hard shadows, dynamic camera) และตรวจ Style Frames ด้วย `still.mjs` / `readcheck.mjs` / `sheet.py`
6. **เสียงประกอบ + เรนเดอร์เต็ม** — สังเคราะห์ดนตรีและ Foley (`mix.py`), เรนเดอร์ 24 fps, ปรับความดัง two-pass loudnorm (`-14 LUFS`), และ mux `.mp4` พร้อมซับไตเติลไทยฝังในคลิป
7. **ตรวจสอบขั้นสุดท้าย + Metadata** — ตรวจ `ffprobe` / loudness / `poster.jpg` / `stills_check.jpg` และสร้าง Title, Pinned Comment, Description, Tags และแนวคิด Thumbnail 3 แบบ

## โครงสร้างไฟล์ (Files)

- [`SKILL.md`](./SKILL.md) — คำสั่งหลัก กฎการผลิต และ workflow ครบทั้ง 7 ขั้นตอน
- [`README.md`](./README.md) — เอกสารแนะนำการใช้งานและการตั้งค่า
- [`completed_topics.md`](./completed_topics.md) — ทะเบียนหัวข้อที่ทำไปแล้วสำหรับป้องกันการเสนอหัวข้อซ้ำ (template ว่างพร้อมใช้งาน)
- [`agents/openai.yaml`](./agents/openai.yaml) — Metadata สำหรับ OpenAI/Codex skill interface

## สิ่งที่ต้องเตรียม (Prerequisites)

- Skill **`/lemo-opuscar`** ติดตั้งไว้ที่ `~/.gemini/config/skills/lemo-opuscar/`
- **Node.js** และ **Python** (พร้อม `numpy`)
- **`ffmpeg` / `ffprobe`** ใน `PATH`
- บัญชี **ElevenLabs** ที่มีสิทธิ์เรียก API และ Voice ID ที่ต้องการ

## การตั้งค่า `.env`

สร้างไฟล์ `.env` ที่รากโปรเจกต์/workspace ของคุณ (**ห้าม commit ไฟล์ `.env` และห้ามพิมพ์ค่าคีย์ลงแชตหรือ log**):

```dotenv
ELEVENLABS_API_KEY=your-elevenlabs-api-key
ELEVENLABS_VOICE_ID=your-voice-id
ELEVENLABS_MODEL_ID=eleven_v4
ELEVENLABS_LANGUAGE_CODE=th
```

## ตัวอย่างการใช้งาน

คัดลอกโฟลเดอร์นี้ไปยัง `~/.gemini/config/skills/shot-cartoon-video/` หรือ `.agents/skills/shot-cartoon-video/` ในโปรเจกต์ แล้วเรียกใช้ผ่าน AI Agent เช่น:

- *"ใช้สกิล `/shot-cartoon-video` เสนอหัวข้อ Shorts ใหม่ 5 เรื่อง"*
- *"ใช้ `$shot-cartoon-video` ทำคลิปสั้นเรื่องจิตวิทยาจากหัวข้อนี้จนเรนเดอร์เป็น `.mp4`"*

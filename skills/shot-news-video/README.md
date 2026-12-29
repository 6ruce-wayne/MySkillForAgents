# Shot News Video (`shot-news-video`)

Workflow ผลิตคลิปข่าวสั้นแนวตั้ง **9:16 (`1080×1920` · `30fps` · Full-Bleed · ค่าเริ่มต้น 58 วินาที)** หัวข้อ **"ข่าวดังวันนี้ในอดีต"** สไตล์ **2.5D กระดาษหนังสือพิมพ์ฉีก (Torn-Paper Collage)** ด้วย **`pan-paper-collage-news`** ร่วมกับเสียงพากย์ไทยของผู้ใช้ผ่าน **ElevenLabs API** (`eleven_v4`, `language_code: "th"`)

## ภาพรวม Pipeline 6 ขั้นตอน

1. **ค้นหา "ข่าวดังวันนี้ในอดีต" จาก Google** — ตรวจทะเบียนกันซ้ำใน `completed_topics.md` และค้นด้วย `search_web` ทั้งภาษาไทยและอังกฤษ
2. **คัดกรองความเสี่ยงทางกฎหมาย & แนะนำ 10 หัวข้อ** — คัดออกคดีที่ยังไม่สิ้นสุด ประเด็นหมิ่นประมาท ข้อกล่าวหาไร้หลักฐาน ประเด็นอ่อนไหวทางกฎหมายไทย และ PDPA แล้วหยุดให้ผู้ใช้เลือกหัวข้อ (1–10)
3. **Fact-Check & เขียนบท 4–5 ฉาก (Approval Gate)** — ตรวจสอบข้อเท็จจริงและตัวเลขจากอย่างน้อย 2 แหล่งที่น่าเชื่อถือ เขียนบทโครงสร้าง `Hook → Context & Stakes → Escalation & Twist → Aftermath / Impact → Seamless Loop Bridge` และหยุดรอผู้ใช้กดอนุมัติก่อนสร้างเสียง
4. **งานภาพ Full-Bleed 1080×1920 (`pan-paper-collage-news`)** — ภาพ Editorial เต็มจอซ้อนกระดาษหนังสือพิมพ์ฉีก 2.5D, เทปแปะ, ลูกศร/วงกลมหมึกแดงวาดสด, ตัวเลขสถิติวิ่ง, ใบเสร็จต้นทุน, ตราปั๊ม และฟิล์มเกรน 35mm พร้อมซับไทย `Kanit` **ไร้กล่องดำทึบ** ใน Safe Zone 9:16
5. **เสียงพากย์ไทย + BGM ข่าว + SFX (`−14 LUFS`)** — ใช้เสียงพากย์ไทยของผู้ใช้จาก `.env` ผ่าน ElevenLabs API (ห้าม `edge-tts` และ `eleven_multilingual_v2`) ผสม BGM ข่าว (ducked) และ SFX ฉีกกระดาษ/ตราปั๊ม มาสเตอร์ two-pass `loudnorm` ที่ `−14 LUFS`
6. **`selftest` + `contact-sheet` QA Gate** — รัน `selftest.py`, เรนเดอร์ `clip.mp4` + `contact-sheet.jpg`, ตรวจ `ffprobe` / loudness / ภาพครบทุกฉากก่อนส่งมอบพร้อม Metadata และ Pinned Comment

## โครงสร้างไฟล์ (Files)

- [`SKILL.md`](./SKILL.md) — คำสั่งหลัก กฎความปลอดภัยทางกฎหมาย และ workflow ครบทั้ง 6 ขั้นตอน
- [`README.md`](./README.md) — เอกสารแนะนำการใช้งานและการตั้งค่า
- [`completed_topics.md`](./completed_topics.md) — ทะเบียนหัวข้อที่ทำไปแล้วสำหรับป้องกันการเสนอหัวข้อซ้ำ (template ว่างพร้อมใช้งาน)
- [`references/spec-58s-template.json`](./references/spec-58s-template.json) — เทมเพลตสเปก 5 ฉาก 58 วินาทีสำหรับ `pan-paper-collage-news` (รวมตั้งค่าโลโก้ลายน้ำมุมล่างขวา)
- [`assets/logo-watermark.png`](./assets/logo-watermark.png) — โลโก้ลายน้ำประจำช่อง (`Paper News ข่าวดังในอดีต`) มุมล่างขวาทุกคลิป
- [`assets/fonts/`](./assets/fonts/) — ฟอนต์ไทย OFL `Kanit` (`Medium`, `SemiBold`, `Bold`, `ExtraBold`)
- [`scripts/selftest.py`](./scripts/selftest.py) — ตรวจความพร้อมของ Python, Playwright, `ffmpeg`, ฟอนต์, ลายน้ำ และ `.env` (ไม่พิมพ์ค่าคีย์)
- [`scripts/generate_vo.py`](./scripts/generate_vo.py) — สร้างเสียงพากย์ไทยผ่าน ElevenLabs API (`with-timestamps` + `atempo` อัตโนมัติ)
- [`scripts/build_collage_news.py`](./scripts/build_collage_news.py) — เอ็นจินเรนเดอร์ 2.5D Torn-Paper Collage `1080×1920 30fps`, ผสม BGM/SFX, มาสเตอร์ `−14 LUFS`, วางลายน้ำ และสร้าง `contact-sheet.jpg`
- [`agents/openai.yaml`](./agents/openai.yaml) — Metadata สำหรับ OpenAI/Codex skill interface

## สิ่งที่ต้องเตรียม (Prerequisites)

- **Python 3** พร้อม `playwright`, `numpy`, `scipy`, `pillow`, `requests`
- **`ffmpeg` / `ffprobe`** ใน `PATH`
- **Google Chrome / Microsoft Edge / Playwright Chromium Headless Shell** (สำหรับเรนเดอร์โหมด Headless)
- ฟอนต์ไทย OFL `Kanit` และโลโก้ลายน้ำแนบมาใน `assets/` ของสกิลนี้แล้ว
- บัญชี **ElevenLabs** ที่มีสิทธิ์เรียก API และ Voice ID ของคุณ

## การตั้งค่า `.env`

สร้างไฟล์ `.env` ที่รากโปรเจกต์/workspace ของคุณ (**ห้าม commit ไฟล์ `.env` และห้ามพิมพ์ค่าคีย์ลงแชตหรือ log**):

```dotenv
ELEVENLABS_API_KEY=your-elevenlabs-api-key
ELEVENLABS_VOICE_ID=your-voice-id
ELEVENLABS_MODEL_ID=eleven_v4
ELEVENLABS_LANGUAGE_CODE=th
```

## ตัวอย่างการใช้งาน

คัดลอกโฟลเดอร์นี้ไปยัง `~/.gemini/config/skills/shot-news-video/` หรือ `.agents/skills/shot-news-video/` ในโปรเจกต์ แล้วเรียกใช้ผ่าน AI Agent เช่น:

- *"ใช้สกิล `/shot-news-video` แนะนำข่าวดังวันนี้ในอดีต 10 หัวข้อที่ปลอดภัยทางกฎหมาย"*
- *"ใช้ `$shot-news-video` ทำคลิปข่าว 9:16 ยาว 58 วินาที เรื่อง [หัวข้อข่าว]"*

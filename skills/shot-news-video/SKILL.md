---
name: shot-news-video
description: >-
  End-to-end production workflow for vertical 9:16 (1080x1920, 30fps, default 58s)
  historical news short videos ("ข่าวดังวันนี้ในอดีต") powered by pan-paper-collage-news.
  Searches Google for "ข่าวดังวันนี้ในอดีต", screens out legal/defamation risks to
  recommend 10 safe topics, fact-checks numbers from credible sources, writes a
  4–5 scene script (Hook → Context & Stakes → Escalation & Twist → Aftermath / Impact → Seamless Loop Bridge)
  with a mandatory user approval gate, builds Full-Bleed 2.5D torn-paper collage visuals
  (tape, hand-drawn red ink arrows/circles, animated stat counter, cost receipt, 35mm grain),
  synthesizes Thai voiceover using the user's own ElevenLabs voice (.env per AGENTS.md)
  mixed with news BGM and paper-rip/stamp SFX mastered at −14 LUFS with boxless Kanit
  Safe-Zone subtitles, and runs selftest + contact-sheet QA before delivering clip.mp4.
  Use when the user mentions shot-news-video, ข่าวดังวันนี้ในอดีต, คลิปข่าวสั้น 9:16 กระดาษฉีก,
  or คลิปเล่าเหตุการณ์ในอดีต.
---

# shot-news-video — คลิปข่าวดังวันนี้ในอดีต 9:16 (2.5D กระดาษหนังสือพิมพ์ฉีก)

เวิร์กโฟลว์ผลิตคลิปข่าวสั้นแนวตั้ง **9:16 (`1080×1920` · `30fps` · Full-Bleed)** ความยาวเริ่มต้น **[58] วินาที** (ปรับเปลี่ยนได้ตามผู้ใช้) โดยใช้เอ็นจินภาพจากสกิล `~/.gemini/config/skills/pan-paper-collage-news/SKILL.md` ร่วมกับเสียงพากย์ไทยของผู้ใช้ผ่าน **ElevenLabs API** ตามกฎใน `AGENTS.md`

## ค่าเริ่มต้นมาตรฐาน (Defaults)

| รายการ | ค่าเริ่มต้น |
| :--- | :--- |
| **Format** | `1080×1920` (9:16) · `30fps` · 100% Full-Bleed (ไร้ขอบดำ) |
| **Duration** | `58` วินาที (ห้ามเกิน 60 วินาที เว้นแต่ผู้ใช้ระบุเป็นอย่างอื่น) |
| **Visual Engine** | `pan-paper-collage-news` (2.5D Torn-Paper Newspaper Collage + 35mm Film Grain) |
| **Voiceover (Mandatory)** | เสียงพากย์ไทยของผู้ใช้ผ่าน **ElevenLabs API** (`ELEVENLABS_VOICE_ID`, `ELEVENLABS_MODEL_ID`, `ELEVENLABS_LANGUAGE_CODE=th`, อ่านคีย์จาก `.env`) |
| **Audio Master** | Voiceover + News BGM (ducked) + SFX ฉีกกระดาษ/ตราปั๊ม/Whoosh มาสเตอร์ **`−14 LUFS`** (True Peak `<= −1.0 dBTP`) |
| **Watermark Logo** | [`assets/logo-watermark.png`](./assets/logo-watermark.png) (`Paper News ข่าวดังในอดีต`) · มุมล่างขวาทุกคลิป · กว้าง ~`175px` · `right: 36px`, `bottom: 44px` · `opacity: 0.78` + soft light halo อ่านชัดทุกพื้นหลัง |
| **Subtitles** | ฟอนต์ `Kanit` (`line-height >= 1.40`, `overflow: visible`) **ไร้กล่องดำทึบ** อยู่ใน Safe Zone 9:16 |
| **Approval Gates** | 2 จุดบังคับ: (1) เลือกหัวข้อจาก 10 ตัวเลือก · (2) อนุมัติบทพากย์ก่อนสร้างเสียงและเรนเดอร์ |

---

## Stage 1 — ค้นหา "ข่าวดังวันนี้ในอดีต" จาก Google

1. อ่านวันที่ปัจจุบัน (วันและเดือนจากระบบ หรือวันที่ผู้ใช้ระบุ)
2. **ป้องกันหัวข้อซ้ำ:** ใช้ `read_file` เปิดอ่าน [`completed_topics.md`](./completed_topics.md) ก่อนเสมอ เพื่อหลีกเลี่ยงหัวข้อที่เคยทำไปแล้ว
3. ใช้ `search_web` ค้นหาทั้งภาษาไทยและภาษาอังกฤษควบคู่กัน เช่น:
   - `"ข่าวดังวันนี้ในอดีต" <วัน เดือน>`
   - `"วันนี้ในอดีต" <วัน เดือน>`
   - `"On this day" <Month Day> major historical news event`
   - `"On this day" <Month Day> disaster economy science history`
4. รวบรวมเหตุการณ์ที่มีบันทึกชัดเจน มีตัวเลข/จุดหักมุมที่น่าสนใจ และเหมาะกับการเล่าด้วยภาพกระดาษฉีก + ตัวเลขวิ่ง + ใบเสร็จต้นทุน

---

## Stage 2 — คัดกรองความเสี่ยงทางกฎหมาย & แนะนำ 10 หัวข้อ

### เช็กลิสต์ความปลอดภัยทางกฎหมาย (Legal-Safety Screening)

**เลือกใช้ก่อนเสมอ (ความเสี่ยงต่ำ):**
- ข้อเท็จจริงทางประวัติศาสตร์ที่ยุติแล้ว และคำพิพากษาศาลถึงที่สุดแล้ว
- เหตุการณ์สำคัญด้านเศรษฐกิจ/ธุรกิจ/ตลาดหุ้นโลกในอดีต
- ภัยพิบัติทางธรรมชาติหรือความผิดพลาดทางวิศวกรรมที่มีรายงานทางการสรุปผลแล้ว
- ความสำเร็จทางวิทยาศาสตร์ อวกาศ เทคโนโลยี การแพทย์ กีฬา หรือวัฒนธรรมโลก

**ห้ามคัดเลือกเด็ดขาด (ความเสี่ยงสูง):**
- คดีความที่ยังอยู่ระหว่างการพิจารณาหรือสอบสวนยังไม่สิ้นสุด
- บุคคลเอกชนที่ยังมีชีวิตซึ่งอาจก่อให้เกิดความเสี่ยงด้านหมิ่นประมาท
- ข้อกล่าวหาที่ยังไม่มีหลักฐานทางการยืนยันต่อแบรนด์ บริษัท หรือองค์กรที่ยังดำเนินกิจการอยู่
- ประเด็นอ่อนไหวทางกฎหมายไทย (เช่น ม.112 หรือความมั่นคงแห่งชาติ)
- เรื่องที่ต้องพึ่งภาพข่าวมีลิขสิทธิ์โดยไม่ได้รับอนุญาต หรือเปิดเผยข้อมูลส่วนบุคคลของผู้เสียหาย (PDPA)

### รูปแบบการนำเสนอ

แสดงตาราง **10 หัวข้อข่าวดังวันนี้ในอดีตแนะนำ** ทันที:

| # | ปี (ค.ศ./พ.ศ.) | หัวข้อข่าวแนะนำ | หมวดหมู่ / มุมเล่า | เหตุผลด้านความปลอดภัยทางกฎหมาย |
| :---: | :---: | :--- | :--- | :--- |
| 1 | ... | ... | ... | ... |
| ... | ... | ... | ... | ... |
| 10 | ... | ... | ... | ... |

ปิดท้ายด้วยการให้ผู้ใช้เลือกแล้ว **หยุดรอคำตอบ**:
> **เลือกหัวข้อที่อยากพัฒนา? ตอบเป็นเลข (1–10) และระบุความยาวหากต้องการเปลี่ยนจากค่าเริ่มต้น 58 วินาที**

---

## Stage 3 — Fact-Check & เขียนบท 4–5 ฉาก (Approval Gate บังคับ)

### 3.1 ตรวจสอบข้อเท็จจริงและตัวเลข
- ตรวจวัน/เดือน/ปี ชื่อบุคคล/สถานที่ ตัวเลขความเสียหาย/งบประมาณ/สถิติ และผลลัพธ์สุดท้ายจาก **แหล่งที่น่าเชื่อถืออย่างน้อย 2 แหล่ง** (เช่น BBC, Reuters, AP, Britannica, จดหมายเหตุ/รายงานทางการ, หรือสำนักข่าวไทยที่น่าเชื่อถือ)
- **ห้ามแต่งตัวเลขขึ้นเองเด็ดขาด** หากเป็นตัวเลขประมาณการจากแหล่งข่าวให้ระบุคำว่า "ประมาณ" หรือ "ราว" ชัดเจน

### 3.2 โครงสร้างบท 4–5 ฉาก (ความยาวเริ่มต้น 58 วินาที)
คุมความเร็วเสียงพากย์ไทยที่ **~3.8–4.2 พยางค์/วินาที** (สำหรับ **58 วินาที** ใช้ราว **190–230 พยางค์ / ~110–145 คำ** เพื่อไม่ให้เกิน 58–59 วินาที):

| ฉาก | ช่วงเวลา | บทบาท (Arc) | แนวทางการเขียนและภาพ |
| :---: | :---: | :--- | :--- |
| **1** | `0–5s` | **Hook** | เปิดด้วยตัวเลขช็อก/ข้อเท็จจริงหักมุมทันที ไร้คำทักทาย · เฟรม `0:00` มีการเคลื่อนไหว + SFX ฉีกกระดาษ/ตราปั๊มใน `0.5s` แรก |
| **2** | `5–18s` | **Context & Stakes** | ปูปีเกิดเหตุ สถานที่ เบื้องหลัง และเดิมพันที่สูงลิบ · ซ้อนภาพ Editorial + กระดาษหนังสือพิมพ์ฉีก 2.5D + เทปแปะ |
| **3** | `18–36s` | **Escalation & Twist** | จุดพลิกผัน/วิกฤตทวีความรุนแรง · โชว์ **ตัวเลขสถิติวิ่ง** + **ลูกศรและวงกลมหมึกแดงวาดสด** + **ใบเสร็จต้นทุน** |
| **4** | `36–51s` | **Aftermath / Impact** | ผลลัพธ์หลังเหตุการณ์ บทเรียน และผลกระทบที่ยังอยู่จนถึงปัจจุบัน · ประทับ **ตราปั๊มหมึกแดง** |
| **5** | `51–58s` | **Seamless Loop Bridge** | ประโยคท้ายเชื่อมเข้าประโยคแรกของฉากที่ 1 ได้เป็นประโยคเดียวกันแบบไร้รอยต่อ (ห้ามมีคำบอกลาหรือ outro ยืดเยื้อ) |

### 3.3 สิ่งที่ต้องส่งให้ผู้ใช้อนุมัติ
1. **ตาราง Fact-Check**: ประเด็น/ตัวเลข · ค่าที่ใช้ในบท · แหล่งอ้างอิงที่ 1 & 2 (พร้อม URL)
2. **ตาราง Storyboard 4–5 ฉาก**: Timecode · Stage · บทพากย์ (VO) · องค์ประกอบภาพ Collage/Callout/Stat/Receipt · SFX
3. **บทพากย์ไทยล้วน (Clean VO Script)**: ข้อความพูดภาษาไทยสะอาด ไม่มี markdown หรือวงเล็บกำกับ พร้อมส่งเข้า ElevenLabs TTS

> **บังคับหยุดรอการอนุมัติ (Mandatory Approval Gate):** ห้ามสร้างไฟล์เสียง TTS หรือเรนเดอร์วิดีโอก่อนผู้ใช้พิมพ์อนุมัติบทอย่างชัดเจน

เมื่อผู้ใช้อนุมัติบทแล้ว ให้ใช้ `edit_file` บันทึกหัวข้อลงใน [`completed_topics.md`](./completed_topics.md) ทันที

---

## Stage 4 — งานภาพ Full-Bleed 1080×1920 ผ่าน `pan-paper-collage-news`

1. คัดลอกเทมเพลต [`references/spec-58s-template.json`](./references/spec-58s-template.json) ไปไว้ที่โฟลเดอร์ตอนใหม่ `<slug>/spec.json` แล้วปรับเวลาจากค่าเริ่มต้น 25–30 วินาทีของ `pan-paper-collage-news` ให้เป็น **`58` วินาที** (หรือตามที่ผู้ใช้กำหนด) โดยเปลี่ยนจังหวะภาพ/เลเยอร์ทุก **3–6 วินาที**
2. อ้างอิงข้อกำหนดหลักจาก `~/.gemini/config/skills/pan-paper-collage-news/SKILL.md`
3. **องค์ประกอบภาพบังคับในงาน 100% Full-Bleed `1080×1920` (30fps):**
   - ภาพ **Editorial เต็มจอ** (edge-to-edge ไร้ขอบดำ ปลอดภัยด้านลิขสิทธิ์หรือสร้างภาพใหม่ต่อฉาก)
   - แผ่น **กระดาษหนังสือพิมพ์ฉีก 2.5D** ซ้อนมิติพร้อมเงาและ parallax
   - **เทปแปะ** (masking / scotch tape) ยึดมุมแผ่นกระดาษ
   - **ลูกศรและวงกลมหมึกแดงวาดสด** (animated stroke draw) ชี้จุดสำคัญและตัวเลข
   - **ตัวเลขสถิติวิ่ง** (animated stat counter) แสดงเฉพาะตัวเลขที่ผ่าน Fact-Check แล้ว
   - **ใบเสร็จต้นทุน** (torn cost/impact receipt) สรุปต้นทุนความเสียหาย/ผลกระทบทางการเงินหรือประวัติศาสตร์
   - **ตราปั๊มหมึกแดง** (red ink stamp) + เอฟเฟกต์ **ฉีกกระดาษเปลี่ยนฉาก** (paper-rip transition)
   - **ฟิล์มเกรน 35mm** คลุมทั้งคลิปเพื่อความเป็นสารคดีร่วมสมัย
   - **โลโก้ลายน้ำประจำช่อง (Bottom-Right Watermark):** แสดงไฟล์ [`assets/logo-watermark.png`](./assets/logo-watermark.png) (`Paper News ข่าวดังในอดีต`) มุมล่างขวาของทุกคลิปทุกฉาก (`right: 36px`, `bottom: 44px`, กว้าง ~`175px`, `opacity: 0.78`, soft light halo) โดยไม่ทับซ้อนซับไตเติลใน Safe Zone
4. **กฎซับไตเติลและ Safe Zone 9:16:**
   - **Safe Zone:** ขอบบน `y >= 270px` (≥ 14%) · ขอบล่าง `y <= 1248px` (≥ 35%) · ขอบซ้าย `x >= 80px` (≥ 7.4%) · ขอบขวา `x <= 879px` (≥ 18.6%)
   - **ฟอนต์ไทย:** `Kanit` (`Medium` / `SemiBold` / `Bold` / `ExtraBold`) · `line-height >= 1.40` · `overflow: visible` (สระบน/วรรณยุกต์/สระล่างต้องไม่โดนตัด)
   - **สไตล์ซับ:** **ไร้กล่องดำทึบ** (boxless editorial kinetic subtitles) ใช้ขอบ stroke/เงาบางอ่านชัดเหนือพื้นหลังกระดาษ

---

## Stage 5 — เสียงพากย์ไทยของผู้ใช้ + BGM ข่าว + SFX + Master −14 LUFS

### 5.1 สร้างเสียงพากย์ไทยของผู้ใช้ (ElevenLabs API)
ยึดกฎใน `AGENTS.md` เสมอ:
- อ่านค่าจากไฟล์ `.env` ในรากโปรเจกต์เท่านั้น (**ห้ามฮาร์ดโค้ด ห้าม commit และห้ามพิมพ์ค่าคีย์ออกแชตหรือ log**):
  - `ELEVENLABS_API_KEY`
  - `ELEVENLABS_VOICE_ID` (อ่านจาก `.env` — Voice ID ของคุณ)
  - `ELEVENLABS_MODEL_ID` (ค่าเริ่มต้น: `eleven_v4`; fallback เป็น `eleven_v3` เฉพาะเมื่อ API หรือ pipeline ไม่รองรับ `eleven_v4`)
  - `ELEVENLABS_LANGUAGE_CODE` (`th`)
- Endpoint แนะนำ (เรียกผ่าน `scripts/generate_vo.py --text-file <vo_script.txt> --out-dir <slug>/audio --workspace-root .`):
  `POST https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}/with-timestamps?output_format=mp3_44100_128`
  (หากไม่รองรับ ให้ fallback ไปที่ `POST https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}?output_format=mp3_44100_128`)
- **ข้อห้ามเด็ดขาด:**
  - ห้ามใช้ `edge-tts`
  - ห้ามใช้ `eleven_multilingual_v2` กับภาษาไทย
  - ห้ามสลับไปใช้ Gemini TTS หรือเสียงอื่นแทนเสียงของผู้ใช้ เว้นแต่ผู้ใช้สั่งชัดเจน
- ตรวจความยาวไฟล์เสียงจริงด้วย `ffprobe` หากยาวเกินเป้าหมาย `58s` เล็กน้อย ให้สำรองต้นฉบับแล้วปรับจังหวะแบบคงคีย์ด้วย `ffmpeg -filter:a "atempo=<factor>"` (เช่น `1.03–1.12`) พร้อมปรับ timestamps ตามสัดส่วน `1 / factor`

### 5.2 ผสม BGM ข่าว + SFX & มาสเตอร์เสียง
- **BGM ข่าว/สารคดี:** ใช้ดนตรีข่าวโทนกดดันตื่นเต้น ทำ auto-ducking ลงเมื่อมีเสียงพากย์
- **SFX:** เสียงฉีกกระดาษ (paper rip) ช่วงเปลี่ยนฉาก, เสียงตราปั๊ม (stamp thud) ตอนลงตราปั๊ม/ไฮไลต์ตัวเลข, และเสียง whoosh/tick เบาๆ คู่กับตัวเลขสถิติวิ่ง
- **Mastering:** ใช้ `ffmpeg loudnorm` แบบ 2-pass เป้าหมาย **`−14 LUFS`** (`I=-14`), True Peak **`<= −1.0 dBTP`** (`TP=-1.0`), `LRA=11`

---

## Stage 6 — `selftest` + `contact-sheet` QA Gate ก่อนส่ง `.mp4`

1. **รัน `selftest` ก่อนบิลด์จริง:**
   ```bash
   python3 scripts/selftest.py
   ```
   (บน Windows ใช้ `python` แทน `python3` หากจำเป็น) ตรวจสอบ `python`, `playwright`, `numpy`, `scipy`, `pillow`, `requests`, `ffmpeg`, `ffprobe`, Headless Chrome/Edge, ฟอนต์ `Kanit`, ไฟล์โลโก้ลายน้ำ `assets/logo-watermark.png`, และการมีอยู่ของ `.env` (โดยไม่พิมพ์ค่าคีย์) — **หากไม่ผ่าน ให้แก้ไขให้ครบก่อนบิลด์**
2. **ประกอบคลิป + เสียง + Contact Sheet:**
   ```bash
   python3 scripts/build_collage_news.py <slug>/spec.json --out-dir <slug>/out
   ```
   สร้างผลลัพธ์ `clip.mp4` และ `contact-sheet.jpg` (ตาราง 3×2 หรือ 3×3 ที่ครอบคลุมครบทุกฉาก 1–5 รวมถึงช่วงตัวเลขวิ่ง ใบเสร็จ และซับไทย)
3. **เช็กลิสต์ QA บังคับก่อนส่งมอบ:**
   - **ตรวจ `ffprobe`:** ยืนยัน `1080×1920`, `30fps`, มีทั้งสตรีมภาพและเสียง, ความยาวตรงเป้า (~`58s`, ≤ `60s`)
   - **ตรวจ Loudness:** ยืนยัน Integrated Loudness อยู่ที่ **`−14 LUFS`** (±1.0 LU) และ True Peak `<= −1.0 dBTP`
   - **ตรวจสายตาด้วย `read_file` บน `contact-sheet.jpg` ทุกฉาก:**
     - ภาพ Full-Bleed เต็มจอ ไร้ขอบดำ
     - มีครบทั้งกระดาษหนังสือพิมพ์ฉีก 2.5D, เทปแปะ, ลูกศร/วงกลมหมึกแดงวาดสด, ตัวเลขสถิติวิ่ง, ใบเสร็จต้นทุน, ตราปั๊ม และฟิล์มเกรน 35mm
     - ซับไทย `Kanit` ไร้กล่องดำทึบ อยู่ใน Safe Zone `x: 80–879`, `y: 270–1248` สระบน/วรรณยุกต์/สระล่างครบถ้วนไม่โดนตัด
     - โลโก้ลายน้ำ **`Paper News ข่าวดังในอดีต`** มุมล่างขวาคมชัด ไม่บิดเบี้ยว มองเห็นชัดทุกพื้นหลัง และไม่ทับซับไตเติลในทุกฉาก
   - **ตรวจการส่งมอบ:** เมื่อผ่าน QA ครบทั้งหมดแล้ว จึงส่งมอบ:
     - `clip.mp4`
     - `contact-sheet.jpg`
     - `spec.json`
     - Metadata พร้อมโพสต์ (Title, Description, Hashtags, และ Pinned Comment กระตุ้นการมีส่วนร่วม)

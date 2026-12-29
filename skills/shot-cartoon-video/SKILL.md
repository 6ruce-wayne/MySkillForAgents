---
name: shot-cartoon-video
description: >-
  End-to-end production workflow for viral storytelling videos (Long-Form 10-14 min & Short-Form Micro-Loop/FB Reels/YT Shorts)
  rendered entirely in code via the lemo-opuscar skill in the Sci-Fi Sitcom Toon (scifi-toon) style with original
  content-matched characters (replacing the legacy stick-figure cast). Use this skill when generating viral topic ideas
  (with deduplication), writing voiceover (VO) scripts, generating Thai voiceover with the user's own ElevenLabs voice
  (eleven_v4, language_code th, reading .env per AGENTS.md), converting timestamps into a Timecode Map, directing and
  rendering Sci-Fi Sitcom Toon videos in Lemo-Opuscar, or creating video metadata, pinned comments, and thumbnails.
---

# Viral Storytelling — Sci-Fi Sitcom Toon Edition (powered by `/lemo-opuscar`)

> **หัวใจของระบบ:** "Rhythm-First + User Thai Voice + Sci-Fi Sitcom Toon Code Rendering" — บังคับใช้ **เสียงพากย์ของผู้ใช้ภาษาไทย** ผ่าน ElevenLabs API (`eleven_v4`, `language_code: "th"`, Voice ID จาก `.env` (`ELEVENLABS_VOICE_ID`)) เป็นเสียงบรรยายหลักเสมอ สร้างตัวละครออริจินัลใหม่ให้เหมาะกับเนื้อหาของแต่ละตอน (ยกเลิกตัวละคร Stick-Figure เดิมทั้งหมด) และเรนเดอร์วิดีโอแอนิเมชัน 2D เต็มรูปแบบผ่าน **`/lemo-opuscar` สไตล์ `Sci-Fi Sitcom Toon` (`scifi-toon`)**

---

## 🛠️ Tech Stack & Pipeline 7 ขั้นตอน

- **สคริปต์:** AI Scriptwriter (Content & Script DNA + Short-Form Viral Rules)
- **เสียงพากย์ (Mandatory Default):** **เสียงของผู้ใช้ภาษาไทย** ผ่าน **ElevenLabs API** (`model_id: "eleven_v4"`, `language_code: "th"`, `ELEVENLABS_VOICE_ID` จาก `.env` — อ่าน `ELEVENLABS_API_KEY` จาก `.env` ตามกฎใน `AGENTS.md` เสมอ ห้ามฮาร์ดโค้ดหรือพิมพ์คีย์ออกมา) เว้นแต่ผู้ใช้จะส่งไฟล์เสียงที่อัดเองเข้ามาแทน
- **Timecode:** สร้างอัตโนมัติจาก ElevenLabs `/with-timestamps` หรือวิเคราะห์ silence map จากไฟล์เสียงไทยจริง (และยังรองรับ `[M:SS] ข้อความ` หากผู้ใช้ส่งมาเอง) → แปลงเป็นตาราง Timecode Map
- **สร้างวิดีโอ (Primary Engine):** **`/lemo-opuscar` Skill — สไตล์ `Sci-Fi Sitcom Toon` (`scifi-toon`)** เขียนโค้ดแอนิเมชัน 2D (boiling outlines, flat fills, hard shadows, dynamic camera, synthesized score + foley) **พร้อมฝังซับไทยลงในคลิป (Burned-In Thai Subtitles)** และเรนเดอร์ `<slug>.mp4` + `<slug>.srt` + `poster.jpg` + `stills_check.jpg` พร้อมอัปโหลดในเครื่องทันที
- **ตัดต่อเพิ่มเติม (Optional):** CapCut / DaVinci Resolve (ใช้เฉพาะกรณีผู้ใช้สั่งไม่ฝังซับหรือต้องการแต่งเพิ่มเติมภายหลัง)

```text
[1] หัวข้อ + บทพากย์ (VO Script)
        ↓
[2] 🎙️ เสียงพากย์ไทยของผู้ใช้ MP3 (ElevenLabs eleven_v4, th, ELEVENLABS_VOICE_ID + auto atempo ให้เข้า 38–52s สำหรับ Shorts)
        ↓
[3] 🎯 Unified Timing Pipeline (make_env_and_srt.py → env.json + subs.json + .srt + Timecode Map)
        ↓
[4] ออกแบบ Cast เฉพาะเนื้อหา + World Palettes + TREATMENT.md (ยกเลิกตัวละคร Stick-Figure เดิมทั้งหมด)
        ↓
[5] 🎬 สร้างโค้ด /lemo-opuscar (scifi-toon) + ตรวจ Style Frames (still.mjs, readcheck.mjs, sheet.py, read_file)
        ↓
[6] 🔊 สังเคราะห์ Score + Foley (mix.py) → Render 24fps (video.mjs) → Two-Pass loudnorm (-14 LUFS) → Mux .mp4 (ฝังซับไทยพร้อมอัปโหลด)
        ↓
[7] Final Verification (ffprobe + loudness + poster.jpg + stills_check.jpg) + Metadata / Pinned Comment / Thumbnail (Spacing 18–24h)
```

---

## 📦 โครงสร้าง 5 OUTPUT มาตรฐาน

```text
OUTPUT 1 — Chapter Outline / Beat Block  โครงเรื่องแบ่งบท (Long-Form) หรือ บล็อก 6-8 วิ (Short-Form 38-52 วิ)
OUTPUT 2 — VO Script (สคริปต์พูดล้วน)    สร้างเป็นไฟล์ script_[topic].txt ส่ง ElevenLabs TTS ได้ทันที
OUTPUT 3 — Timecode Map                  แปลง timestamps จากเสียงพากย์ไทยของผู้ใช้ → ตารางแบ่งจังหวะฉาก/ช็อต + World Palette
OUTPUT 4 — Metadata + Pinned Comment     Title / Pinned Comment / Description / Tags / Thumbnail Concept 3 แบบ (Sci-Fi Sitcom Toon)
OUTPUT 5 — Lemo-Opuscar Video Production (scifi-toon) ⭐
   ├── 5.1  Style Lock & World Palettes  ล็อกกฎภาพ/การเคลื่อนไหว/เสียงจาก $LIB/styles/scifi-toon/STYLE.md
   ├── 5.2  Episode Character Bible      ออกแบบตัวละครใหม่ตามเนื้อหาของตอน (ยกเลิก Stick-Figure เดิมทั้งหมด + Copyright Red Lines)
   ├── 5.3  TREATMENT.md & Shot Plan     3 โครงสร้างทางเลือก + แผนช็อต + Camera Grammar + Cutting on Action + Cue Map
   └── 5.4  Code-Rendered Video Build    rig.js, film.js, index.html, mix.py/score.py, build.sh → <slug>.mp4, .srt, poster.jpg, stills_check.jpg
```

---

## 🏆 หมวดที่ 1: กฎทอง Production & Visual 8 ข้อ (Core Blueprint V3 — Sci-Fi Sitcom Toon Edition)

1. **กฎ 1 — Voice First (เสียงพากย์ของผู้ใช้ภาษาไทยเท่านั้น), Animation Second:** สร้างเสียงพากย์ภาษาไทยด้วย **เสียงของผู้ใช้ผ่าน ElevenLabs API** (`model_id: "eleven_v4"`, `language_code: "th"`, อ่าน `ELEVENLABS_API_KEY` และ `ELEVENLABS_VOICE_ID` จาก `.env` ตามกฎ `AGENTS.md` — ห้ามฮาร์ดโค้ดหรือแสดงคีย์) ให้เสร็จก่อนเสมอ จังหวะช็อต ดนตรี และแอนิเมชันต้องวิ่งตามไฟล์เสียงไทยนี้เท่านั้น **ห้ามใช้ TTS ในตัวของ `lemo-opuscar`, ห้ามใช้เสียงของ demo และห้ามเปลี่ยนเป็นเสียงอื่นหรือภาษาอื่น** เว้นแต่ผู้ใช้จะระบุเป็นอย่างอื่นอย่างชัดเจนหรือส่งไฟล์เสียงที่อัดเองมาให้ใช้แทน
2. **กฎ 2 — Lemo-Opuscar `scifi-toon` Style Lock:** ล็อกสไตล์ตาม `$LIB/styles/scifi-toon/STYLE.md` เสมอ — เส้นขอบหนาเกือบดำ (slightly purple-black, ~7 px ตัวละคร/พร็อพ, 4–6 px ฉากหลัง, **constant screen-space weight** ไม่ขยายหนาเวลาซูม) ที่มี **line boil** 3 เฟรมที่ 12 fps (amplitude ~1.7 px), สี **flat fills + hard-edged shadow** (ห้าม gradients), ตาขาวโต + รูม่านตาเล็ก (4–5 px), ปากยืดหยุ่น (elastic parametric mouth), ท้องฟ้าเป็นแถบสีแบน (flat colour bands), โทนสี **1 palette ต่อ 1 โลก/ฉาก** (3–5 สีต่างกันชัดเจนเมื่อสลับโลก), และมี **เฉพาะอุปกรณ์เดินทาง/พอร์ทัลเท่านั้นที่เรืองแสง**
3. **กฎ 3 — Content-Matched Original Cast (ยกเลิกตัวละคร Stick-Figure เดิมทั้งหมด):**
   - **ห้ามใช้ตัวละคร Stick-Figure เดิมเด็ดขาด** (ห้ามใช้หัวกลมเส้นขีดหรือแท็กตัวละครเดิมของระบบเก่าทุกแบบ)
   - ทุกตอนต้องออกแบบ **ตัวละครใหม่ในสไตล์ Sci-Fi Sitcom Toon** ที่เหมาะกับเนื้อหาของตอนนั้นโดยเฉพาะ เช่น คู่หูที่มีปฏิกิริยาตัดกัน (*Deadpan* vs *Panic*), ตัวแทนกลไกสมอง/อวัยวะ, มนุษย์ยุคปัจจุบันหรือบรรพบุรุษในแบบการ์ตูนเต็มตัว หรือสัตว์ประหลาดเล็กๆ น่ารักปนประหลาด (*non-verbal*, ใช้เสียง SFX เท่านั้น) เพื่อแทนแนวคิดวิทยาศาสตร์
   - ล็อก `@ref` เฉพาะภายในตอนนั้นให้คงเส้นคงวาตลอดคลิป โดยมี **silhouette ที่อ่านออกแม้ถมดำล้วน** และมีชุดหรือพร็อพจำง่าย 1 อย่างต่อตัวละคร
   - **Copyright Red Lines (ห้ามละเมิดเด็ดขาด):** ห้ามลอกคาแรกเตอร์ โครงร่าง ชุดสี ชื่อ มุกเรอ โลโก้ หรือหน้าตาปืนพอร์ทัลจากซีรีส์แอนิเมชันที่มีอยู่จริง (เช่น ห้ามชายแก่ผมฟ้าชี้ใส่เสื้อกาวน์ขาวคู่กับเด็กเสื้อเหลือง) ให้ออกแบบ Cast, พร็อพ และอุปกรณ์ข้ามโลกขึ้นมาใหม่เองทั้งหมด
4. **กฎ 4 — Lemo-Opuscar Project Folder & Delivery:** สร้างโปรเจกต์ในโฟลเดอร์ `<workspace>/<slug>/` (ชื่อโฟลเดอร์เป็น `lowercase-hyphenated` ไม่มี `#` หรือ `?`) และส่งมอบ `<slug>.mp4`, `<slug>.srt`, `poster.jpg`, `TREATMENT.md`, `stills_check.jpg` ห้ามแก้ไขไฟล์ใน `$LIB/core/` หรือ `$LIB/styles/`
5. **กฎ 5 — Motion Quality & Pacing (`scifi-toon`):**
   - เรนเดอร์ที่ **24 fps** โดยให้ตัวละคร ปาก กะพริบตา ท่าทาง การเดิน และ line boil ขยับบน twos (**12 fps**) ส่วนกล้อง พอร์ทัล พร็อพที่ปลิว และ swirl wipe ขยับบน ones (**24 fps**)
   - เน้น *acting over moving* (held poses + eye twitch, pupil slide, gulp, sweat drops, nervous jitter), *anticipation → action*, และ *squash & stretch*
   - ทำ lip-sync / reaction drive จากคลื่นเสียงจริง (RMS + spectral centroid) และเปลี่ยนมุมกล้อง/บีตภาพให้สอดคล้องกับจังหวะพูด (เฉลี่ยทุก **2–5 วินาที**)
6. **กฎ 6 — Hook & Native Moves ทุก 15–30 วินาที (Long-Form) / ทุก 6–8 วินาที (Short-Form):** แทรก Pattern Interrupt ด้วยท่าไม้ตายของ `scifi-toon` เช่น **World Jump** (เปลี่ยน palette ทั้งฉาก), **Duo Contrast** (นิ่งตาย vs แตกตื่น), **Hardware as Junk** (ใช้เทคโนโลยีไซไฟสุดเวอร์กับเรื่องจิ๊บจ๊อย), **Rule of Three → Machine-Gun**, หรือ **Dead-Air Silence Punchline** (ตัดดนตรีและ reverb ทิ้งให้เงียบกริบในจังหวะหักมุม)
7. **กฎ 7 — On-Screen Text, Titles & Burned-In Thai Subtitles (Default):**
   - ข้อความบนจอ / Retro-terminal tag / Chunky display title: ใช้ภาษาอังกฤษ **ALL CAPS** สั้นๆ (**3–5 คำ**) วางใน Safe Zone ด้านบน ไม่บังหน้าตัวละคร; **ห้ามใช้สีเขียวกรด + หยดเมือก + ตัวอักษรฟองน้ำสั่นๆ ร่วมกัน** (หลีกเลี่ยงการคล้ายโลโก้ซีรีส์ที่มีอยู่จริง)
   - **ซับไตเติลภาษาไทย (ค่าเริ่มต้น: ฝังลงในคลิปโดยตรง + ส่งออก `.srt` คู่กัน):**
     - คัดลอกฟอนต์ไทยตัวหนาแบบ local (`C:\Windows\Fonts\leelawdb.ttf` → `<slug>/fonts/thai-bold.ttf`) ร่วมกับ `/core/fonts/fonts.css` (`Fredoka`) เพื่อเรนเดอร์ใน Playwright/Chromium ได้คมชัดโดยไม่พึ่งอินเทอร์เน็ต
     - วางกึ่งกลางด้านล่าง (`y ≈ 1615–1765`), ขนาด `46–50px`, สีขาว `#FFFFFF`, ขอบ `#16101F` หนา `~10–11px`, พื้นกล่องมืดโปร่งแสงขอบ boil + **speaker pill** สีประจำโลกด้านซ้าย
     - แบ่งบรรทัดล่วงหน้าใน `audio/subs.json` **ไม่เกิน 2 บรรทัดต่อช่วง** โดยตัดเฉพาะขอบคำ/วลี (ห้ามตัดกลางสระ/วรรณยุกต์ไทย), ซ่อนอัตโนมัติในช่วง Dead-Air Silence, และจัดหน้าตัวละครทั้งหมดให้อยู่เหนือ `y = 1480` ไม่ทับซับ *(เว้นแต่ผู้ใช้จะสั่งให้ไม่ฝังซับ)*
8. **กฎ 8 — Shooting for the Cut, Cutting on Action & Reaction Close-Up Rule:**
   - **Shooting for the Cut:** ออกแบบตอนจบของช็อต `N` (`Exit Motion / Eye-Trace`) ให้ส่งทิศทางการเคลื่อนไหวหรือสายตาไปยังเฟรมแรกของช็อต `N+1` (`Entry Motion`) เสมอ พร้อมสลับขนาดภาพให้ต่างกันชัดเจน (`Medium Wide` ↔ `Extreme Close-up`)
   - **Cutting on Action:** ตัดกลางจังหวะการเคลื่อนไหวสำคัญ (เปิดท่าในปลายช็อต `N` → รับแรง/ผลกระทบต่อในเฟรมแรกของช็อต `N+1` ในมุมกล้องใหม่)
   - **Reaction Close-Up Rule (`scifi-toon`):** **ทุกภาพที่หลุดโลกหรือเหนือจริง ต้องตามด้วย Reaction Close-Up เสมอ** (ความฮาและความจี๊ดอยู่ที่สีหน้า) และการเปลี่ยนฉากใช้เฉพาะ **Hard Cut** หรือ **Portal / Swirl Wipe** เท่านั้น (**ห้ามใช้ Dissolve**)

---

## ⚡ หมวดที่ 2: กฎทอง Short-Form Viral & Algorithmic Optimization 8 ข้อ (บังคับใช้เมื่อทำคลิปสั้น 9:16)

1. **`[RULE_01_3SEC_HOOK_GATE]` (เป้า Viewed % > 75%–85%+):**
   - **Zero Fluff:** ห้ามทักทายหรือเกริ่นนำ เปิดวินาทีที่ `0:00` ด้วยผลลัพธ์ปลายทาง ตัวเลขที่ขัดสามัญสำนึก หรือปมคำถามทันที
   - **Frame `0:00` Visual Movement:** เฟรมแรกสุดต้องมี Pattern Interrupt ที่กระตุกสายตา (เช่น Fast Zoom-in, พอร์ทัลเปิดพร้อมแรงกระแทก, หรือตัวละครกำลังเคลื่อนไหว/ตกใจสุดขีด ห้ามใช้ภาพนิ่งยืนเฉยๆ แช่ค้าง)
   - **`0.5s` Audio Hook:** บังคับระบุ Sound Effect (SFX) ดึงความสนใจตั้งแต่วินาทีที่ `0:00–0:00.5` พร้อมคำพูดคำแรกทันที
2. **`[RULE_02_SWEET_SPOT_DURATION]` (เป้า APV > 100% / ห้ามเกิน 60 วินาที):**
   - คุมความยาวบทพูดภาษาไทยตามความเร็ว **4 พยางค์/วินาที** อย่างเคร่งครัดเพื่อป้องกัน Retention Decay:
     - **Micro-Loop (15–25 วิ):** 35–50 คำ
     - **FB Reels (25–40 วิ):** 55–85 คำ
     - **YT Shorts Sweet Spot (38–52 วิ):** **85–115 คำ** *(ห้ามยาวเกิน 55–60 วินาทีเด็ดขาด)*
   - **Climax Pacing:** ต้องเฉลยปมหลัก (Value Bomb) ในช่วงวินาทีที่ **35–45** แล้วตัดจบเข้า Loop อย่างกระชับทันทีก่อนคนดูจะปัดหนี
3. **`[RULE_03_PATTERN_INTERRUPT]`:** ซอยสคริปต์เป็นบล็อกละ **6–8 วินาที** ทุกบล็อกต้องระบุการเปลี่ยนมุมกล้อง, World Jump / Palette Switch, Visual Beat, SFX หรือประโยค Open Loop เพื่อป้องกัน Retention ร่วง
4. **`[RULE_04_SEAMLESS_LOOP]`:** ห้ามมีคำลงท้ายคลิปหรือคำบอกลา บังคับเขียนครึ่งประโยคสุดท้ายให้เชื่อมกลับไปต่อกับประโยคแรกในวินาทีที่ `0:00` ได้เป็นประโยคเดียวกันแบบไร้รอยต่อ (ทั้งภาพ เสียงดนตรี และคำพูด) เพื่อหลอกให้คนดูฟังซ้ำรอบที่สองโดยไม่รู้ตัว (ดัน APV ทะลุ 100%+)
5. **`[RULE_05_ANTI_BANNER_BLINDNESS]`:**
   - **สลับ World Palette และ Layout เฟรมแรก:** ในสไตล์ `Sci-Fi Sitcom Toon` ห้ามใช้โทนสีโลกเปิดฉากหรือมุมกล้องเดิมติดต่อกันหลายคลิป ในแต่ละโปรเจกต์ต้องสลับคู่สีเปิดฉาก (เช่น สลับระหว่าง Sage Lab / Ultraviolet & Gold / Orange & Teal / Mint & Coral / Suspiciously Normal Beige) และสลับมุมกล้อง (Extreme Close-up / Whip Pan / Medium Two-Shot / Over-the-Shoulder) เพื่อป้องกันผู้ติดตามเดิมเกิดอาการคุ้นชินแล้วปัดข้าม
6. **`[RULE_06_SAFE_ZONE_TEXT]`:** ในเฟรม `9:16` (`1080×1920`) กำกับ On-Screen Text / Retro-Terminal Tag ภาษาอังกฤษ **ALL CAPS** ไม่เกิน **3–5 คำต่อเฟรม** วางใน Safe Zone ที่ไม่ทับหน้าตัวละคร และ**เว้นพื้นที่ด้านล่าง ~15% (~170 px) ให้โล่ง** สำหรับซับไตเติลภาษาไทย
7. **`[RULE_07_DEEP_ENGAGEMENT_BAIT]` (Comment Booster):**
   - ในช่วง 5 วินาทีสุดท้าย (หรือใส่เป็น On-Screen Text) ต้องทิ้ง **คำถามปลายเปิดเกี่ยวกับตัวผู้ชมเอง** หรือ **ปมเปรียบเทียบ 2 ทางเลือก (A vs B)** ที่คนอยากเล่าเรื่องตัวเอง เช่น *"ใครเคยเป็นแบบนี้บ้าง พิมพ์บอกหน่อย"* หรือ *"คุณเป็นแบบที่ 1 หรือ 2?"*
   - บังคับเขียน **Pinned Comment (คอมเมนต์ปักหมุด)** ให้พร้อมในขั้นตอน Metadata เพื่อดึงคนเปิดหน้าต่างคอมเมนต์อ่าน/พิมพ์ขณะวิดีโอพื้นหลังเล่นวนลูป
8. **`[RULE_08_SEED_AUDIENCE_CLARITY]` (ป้องกัน Cold Start Drop / ค้างหลักสิบวิว):**
   - **ความชัดเจนของ Keyword:** ตั้งชื่อคลิปและคำพูดใน 3 วินาทีแรกให้มีคีย์เวิร์ดหลักอยู่ในหมวดหมู่เดียวกันอย่างชัดเจน (เช่น จิตวิทยา, สมอง, พฤติกรรมมนุษย์, วิวัฒนาการ) **ห้ามใช้คำก้ำกึ่งข้ามหมวดหมู่** เพื่อให้ระบบจับคู่ Seed Audience Cluster ได้แม่นยำตั้งแต่วินาทีแรก
   - **Publishing Spacing:** เว้นระยะห่างการลงคลิปอย่างน้อย **18–24 ชั่วโมง** หลีกเลี่ยงการลง 2 คลิปในวันเดียวกันเพื่อไม่ให้แย่ง Seed Audience Pool กันเอง

---

## 🧬 หมวดที่ 3: Content & Script DNA

- **Niche:** Human history, evolution, anthropology, psychology
- **Voice & POV:** บุรุษที่ 2 เสมอ ("คุณ", "สมองของคุณ", "บรรพบุรุษของคุณ") โทนสุขุม ฉลาด ลึกซึ้ง — **ห้ามใช้** "เรา" หรือ "ผม/ฉัน"
- **Script Rhythm:** ประโยคสั้น (6–14 คำ). ประโยคสั้น. ประโยคยาวหนึ่งประโยคที่สร้างความลึก. ประโยคสั้น. คำถาม?
- **Formatting สำหรับ TTS:** ใช้ `...` แทนจังหวะพักสั้น และเว้นบรรทัดแทนจังหวะพักยาว (ห้ามใส่ `[pause Xs]` หรือ stage directions ในไฟล์สคริปต์พูด)
- **No Jargon Without Explanation:** ทุกศัพท์วิทยาศาสตร์ต้องแปลเป็นภาษาคนเข้าใจง่ายทันที

### 🔥 5 Proven Viral Topic Angles
1. **"What did ancient humans actually ___?"** — เชื่อมพฤติกรรมยุคก่อนประวัติศาสตร์กับชีวิตปัจจุบัน
2. **"Why do/can't you ___?"** — อธิบายประสบการณ์มนุษย์สากลด้วยวิทยาศาสตร์/วิวัฒนาการ
3. **"What if we are ___?"** — ตั้งคำถาม existential แหลมๆ บน data จริง
4. **"The ___ Effect"** — ตั้งชื่อการทดลองจริงแล้วโยงสู่สังคมปัจจุบัน
5. **"You never noticed that ___"** — เปิดเผยความจริงซ่อนอยู่ในสิ่งที่คนดูทำทุกวัน

---

## 🚀 หมวดที่ 4: Step-by-Step Workflow การทำงานกับผู้ใช้

### STAGE 1 — Generate 5 Viral Topic Ideas (พร้อมระบบป้องกันหัวข้อซ้ำ)
**กฎบังคับก่อนเสนอหัวข้อ (Topic Deduplication Check):**
1. ต้องใช้เครื่องมือ `read_file` เปิดอ่านไฟล์ทะเบียนหัวข้อที่ทำไปแล้วที่ `<skill_dir>/completed_topics.md` ก่อนเสมอ
2. **ห้ามนำเสนอหัวข้อ ชื่อเรื่อง หรือแก่นวิทยาศาสตร์/จิตวิทยา (Core Mechanism) ที่เคยทำไปแล้วใน `completed_topics.md` ซ้ำอีกเด็ดขาด** (แม้จะเปลี่ยนมุมตั้งชื่อใหม่ก็ตาม)
3. เมื่อตรวจสอบแล้วว่าทั้ง 5 หัวข้อเป็นเรื่องใหม่ทั้งหมด ให้แสดงตาราง 5 หัวข้อทันทีโดยไม่มีเกริ่นนำ:

| # | Video Title |
|---|---|
| 1 | [Title] |
| 2 | [Title] |
| 3 | [Title] |
| 4 | [Title] |
| 5 | [Title] |

แล้วปิดท้ายด้วยบรรทัดนี้เป๊ะๆ และหยุดรอ:
> **เลือกหัวข้อที่อยากพัฒนา? ตอบเป็นเลข (1–5)**

---

### STAGE 2 — Generate Full Narration Script & บันทึกหัวข้อลงทะเบียน
เมื่อผู้ใช้เลือกหัวข้อ ให้สร้างสคริปต์ตามโหมดที่ผู้ใช้ต้องการ:

- **กรณี Long-Form (10–14 นาที):**
  - ความยาว 1,800–2,500 คำ (หรือ ~150 wpm × นาที)
  - มีนักวิจัย/งานวิจัยจริงอ้างชื่ออย่างน้อย 3 จุดแบบธรรมชาติ
  - เปิดด้วย Hook 4 บรรทัดแรกที่หยุดอ่านไม่ได้ และปิดด้วยการ echo ประโยคแรกเพื่อ reframe ใหม่หมด
- **กรณี Short-Form (Micro-Loop / FB Reels / YT Shorts):**
  - บังคับใช้กฎ `[RULE_01]` ถึง `[RULE_08]` ครบทุกข้อ (คุมความยาว YT Shorts ให้อยู่ใน Sweet Spot **38–52 วินาที / 85–115 คำ** ห้ามเกิน 60 วินาที, เฉลย Climax ที่วินาที 35–45, ใส่ SFX `0.5s` แรก, ทิ้งคำถามเปิดท้ายคลิป และเชื่อม Seamless Loop)
  - แสดงตาราง **OUTPUT 1 (Beat Block 6–8 วินาที)** ที่ระบุ Time, VO, Camera/Visual Beat (สไตล์ Sci-Fi Sitcom Toon, เฟรม `0:00` ต้องเป็น Fast Movement + สลับ World Palette ลด Banner Blindness), SFX, On-Screen Text (Safe Zone 9:16 + สี/ตำแหน่ง) และจุด Loop/Comment Trigger ก่อน

**การส่งมอบไฟล์ VO Script (OUTPUT 2) และอัปเดตทะเบียนหัวข้อ:**
- ห้ามวางสคริปต์พูดล้วนไว้ในแชตอย่างเดียว ให้ใช้เครื่องมือ `write_file` สร้างไฟล์ `script_[topic].txt` (เช่น `script_why_you_fear_the_dark.txt`) ที่มีเฉพาะบทพูดล้วน ไม่มี markdown, หัวข้อ หรือวงเล็บกำกับ
- **บังคับอัปเดตความจำถาวร:** ใช้เครื่องมือ `edit_file` เพิ่มชื่อตอน แก่นเรื่อง และชื่อไฟล์สคริปต์ใหม่ลงในตารางไฟล์ `<skill_dir>/completed_topics.md` ทันที เพื่อไม่ให้นำกลับมาเสนอซ้ำในอนาคต
- แสดง **[FULL VIDEO TITLE]** ในแชต แนบลิงก์ไฟล์ `script_[topic].txt`
- **สร้างเสียงพากย์ไทยของผู้ใช้อัตโนมัติทันที (Mandatory Default ตาม `AGENTS.md`):**
  1. อ่านค่า `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `ELEVENLABS_MODEL_ID` (`eleven_v4`), และ `ELEVENLABS_LANGUAGE_CODE` (`th`) จากไฟล์ `.env` ในรากโปรเจกต์ (**ห้ามฮาร์ดโค้ด และห้ามพิมพ์ค่า API key ลงแชตหรือ log เด็ดขาด**)
  2. เรียก **ElevenLabs API** เพื่อสังเคราะห์เสียงภาษาไทยจาก `script_[topic].txt` ด้วย:
     - Endpoint: `POST https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}/with-timestamps?output_format=mp3_44100_128` (เพื่อรับทั้งไฟล์เสียงและ alignment timestamps อัตโนมัติ; หาก endpoint นี้ไม่รองรับหรือไม่สำเร็จ ให้ fallback ไปที่ `POST https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_VOICE_ID}?output_format=mp3_44100_128`)
     - Headers: `xi-api-key: <ELEVENLABS_API_KEY>`, `Content-Type: application/json`
     - Body JSON: `{"text": "<บทพากย์ไทย>", "model_id": "eleven_v4", "language_code": "th"}`
  3. หากบทพากย์ยาวเกินขีดจำกัดต่อคำขอ (เช่น Long-Form) ให้แบ่งตามย่อหน้า/ประโยคอย่างเป็นธรรมชาติ แล้วรวมเป็นไฟล์เสียงเดียวด้วย `ffmpeg`
  4. บันทึกไฟล์เสียงเป็น `<slug>/audio/voiceover.mp3` และ `<slug>/audio/alignment.json` (หากได้จาก `/with-timestamps`)
  5. **Auto-Tempo Shorts Pacing (`atempo`):** ตรวจความยาวจริงด้วย `ffprobe` ทันที สำหรับ Short-Form YT Shorts หากเสียงดิบยาวเกิน **`52s`** ให้สำรองต้นฉบับไว้ที่ `<slug>/audio/voiceover_raw.mp3` แล้วปรับจังหวะแบบคงคีย์เสียงด้วย `ffmpeg -y -i voiceover_raw.mp3 -filter:a "atempo=<factor>" -c:a libmp3lame -b:a 128k voiceover.mp3` (เช่น `1.15–1.20` เพื่อคุมลงใน Sweet Spot `38–52s` โดยไม่เสียเครดิต ElevenLabs เพิ่ม) พร้อม scale timestamps ใน `alignment.json` ด้วย `1 / factor` แล้วบันทึกเป็น `<slug>/audio/segments.json`
  6. จากนั้นเดินหน้าเข้าสู่ **STAGE 3 & 4** ต่อได้ทันทีโดยไม่ต้องให้ผู้ใช้นำสคริปต์ไปกดสร้างเสียงเอง (เว้นแต่ผู้ใช้สั่งหยุดตรวจบทก่อนหรือส่งไฟล์เสียงมาเอง)

---

### STAGE 3 & 4 — Unified Timing Pipeline & Timecode Map (OUTPUT 3)
เมื่อได้ไฟล์เสียงพากย์ไทยของผู้ใช้จาก STAGE 2 (หรือไฟล์ที่ผู้ใช้ส่งมาเอง):
1. รันสคริปต์ **`make_env_and_srt.py`** เพื่อสร้าง **3 ไฟล์ที่ซิงก์ตรงกัน 100% จากแหล่งเดียว**:
   - `<slug>/audio/env.json` — 24 Hz RMS speech envelope จาก `voiceover.mp3` สำหรับขับปาก/การพยักหน้า/reaction ของตัวละครตามเสียงพูดจริง
   - `<slug>/audio/subs.json` — คิวซับไตเติลไทยแบบ **pre-wrapped** (≤ 2 บรรทัด/ช่วง ตัดเฉพาะขอบคำ/วลี + สี speaker pill ประจำโลก + เว้นว่างช่วง Dead-Air Silence)
   - `<slug>/<slug>.srt` — ซับไตเติลไทยที่ตรงกับ `subs.json` แบบ 1:1
2. แสดงตาราง **OUTPUT 3 — Timecode Map** พร้อมระบุ `Shot`, `Start`, `End`, `Duration`, `VO Segment`, `World Palette`, และ `Visual Beat Idea` (ในสไตล์ Sci-Fi Sitcom Toon)
3. **ค่าเริ่มต้นทำงานรวดเดียวจนส่งมอบ (One-Pass Autonomous Delivery):** ยึดค่าเริ่มต้นเป็น **เสียงพากย์ไทยของคุณ (`<slug>/audio/voiceover.mp3`) + ฝังซับไทยในคลิป (`subs.json` + `.srt`) + ตรวจเองแล้วเรนเดอร์คลิปเต็มพร้อมอัปโหลด** — หยุดถามสั้นๆ เฉพาะกรณีที่ผู้ใช้ยังไม่ได้สั่งเริ่มเรนเดอร์หรือมีประเด็นต้องตัดสินใจจริงเท่านั้น

---

### STAGE 5 — Lemo-Opuscar Video Production (`Sci-Fi Sitcom Toon` / `scifi-toon`) ⭐

สร้างวิดีโอแอนิเมชันด้วยโค้ดทั้งหมดผ่านสกิล **`/lemo-opuscar`** ในสไตล์ **`Sci-Fi Sitcom Toon` (`scifi-toon`)** โดย **ยกเลิกตัวละคร Stick-Figure เดิมทั้งหมด** และออกแบบตัวละครออริจินัลใหม่ให้เหมาะกับเนื้อหาของตอนนั้นๆ

#### 5.1 — Style Bible (`Sci-Fi Sitcom Toon` — จาก `$LIB/styles/scifi-toon/STYLE.md`)

| องค์ประกอบ | กฎที่ต้องล็อกตลอดทั้งคลิป |
| :--- | :--- |
| **Format & FPS** | Short-Form: `1080×1920` (9:16) / Long-Form: `1920×1080` (16:9) · Render **24 fps** (ตัวละคร ปาก กะพริบตา ท่าทาง และ boil ขยับที่ **12 fps**; กล้อง พอร์ทัล พร็อพที่ปลิว และ swirl wipe ที่ **24 fps**) |
| **Line & Boil** | เส้นขอบสีเกือบดำอมม่วงเล็กน้อย (near-black, slightly purple), หนา **~7 px** (ตัวละคร/พร็อพ) และ **4–6 px** (ฉากหลัง), round joins, **constant screen-space weight** (transform จุดสู่ screen ก่อน stroke), **line boil** 3 เฟรมที่ 12 fps (amplitude ~1.7 px) — ทุกอย่าง boil แม้ภาพหยุดนิ่ง |
| **Fill & Lighting** | **Flat fills + hard-edged shadow** เท่านั้น (**ห้าม gradients**), ท้องฟ้าเป็นแถบสีแบน (flat colour bands), Glow เป็นวงโปร่งแสงแบน 1–2 ชั้นและใช้ **เฉพาะกับอุปกรณ์เดินทาง/พอร์ทัลเท่านั้น** |
| **Colour Logic** | **1 Palette ต่อ 1 โลก/ฉาก** (3–5 สี ต่างจากโลกก่อนหน้าชัดเจนทั้ง hue และ value เพื่อให้คนดูรู้ทันทีว่า "ข้ามโลกแล้ว"); สีเส้นขอบและสีตาขาวห้ามเปลี่ยนข้ามโลก; โลกที่ "ปกติจนน่าสงสัย" ใช้โทน beige/brown เรียบๆ ได้เป็นมุก |
| **Faces & Acting** | ตาขาวโต (ชิดกันในมุม 3/4), รูม่านตาเล็ก **4–5 px**, เปลือกตาหนักสำหรับ deadpan, ถุงใต้ตา, ปาก parametric ยืดหยุ่น (open/width/curl/skew มีฟัน/ลิ้น), คิ้วส่งอารมณ์, เน้น *acting over moving* (eye twitch, gulp, sweat drops, nervous jitter 3–6 px ที่ 12 fps), anticipation → action, squash & stretch |
| **Type & Subtitles** | Upper-zone ALL CAPS English tags (`Fredoka`, local `/core/fonts/fonts.css`) popped on 12 fps steps (**ห้าม**ใช้สีเขียวกรด + หยดเมือก + ตัวอักษรฟองน้ำสั่นๆ ร่วมกัน) · **ค่าเริ่มต้น: ฝังซับไทยลงในคลิป** (`<slug>/fonts/thai-bold.ttf` จาก `leelawdb.ttf`, `46–50px`, ขอบ `#16101F` ~10–11px + กล่องมืดโปร่งแสง + speaker pill สีโลก, ≤ 2 บรรทัด, bottom center `y ≈ 1615–1765`, ซ่อนช่วง Silence) พร้อมส่งออก `<slug>.srt` คู่กัน; เก็บหน้าตัวละครเหนือ `y = 1480` |
| **Camera Grammar** | Medium two-shot · Hard cut to close-up · Insert extreme close-up · **Reaction close-up (บังคับหลังทุกภาพเหนือจริง)** · Tight close-up + shake · Rush zoom into portal → swirl wipe · Repeated framing across worlds · Slow push-in on deadpan silence · Whip pan — เปลี่ยนฉากด้วย **Hard Cut** หรือ **Swirl Wipe** เท่านั้น (**ห้ามใช้ Dissolve**) |
| **Sound Palette** | Synthesized score (theremin-like lead + analog bass + square arpeggio + retro drum machine, เปลี่ยน genre cue ตามโลก) + Foley สังเคราะห์ (portal boom/swirl/fwump, pop/boing, squish, click-beep, blink blip) · **Hard-cut music + reverb tail ทิ้งให้เงียบสนิท** ในจังหวะหักมุม (เหลือแค่ room tone) · Duck music ~−7 dB ใต้เสียงพากย์ · Master **−14 LUFS** |

#### 5.2 — Episode-Specific Character Bible (ยกเลิกตัวละครเดิม — ออกแบบให้เข้ากับเนื้อหา)

> [!IMPORTANT]
> **ยกเลิกตัวละคร Stick-Figure เดิมทั้งหมด** ห้ามนำตัวละครหัวกลมเส้นขีดเดิมกลับมาใช้ ทุกตอนต้องออกแบบตัวละครใหม่ในสไตล์ `Sci-Fi Sitcom Toon` ที่สะท้อนเนื้อหา ธีม และแก่นวิทยาศาสตร์ของตอนนั้นโดยตรง

**หลักการออกแบบ Cast ประจำตอน:**
- **จำนวนตัวละคร:** ออกแบบ **1–3 ตัวละครหลัก** (มักเป็นคู่หู 2 ตัวที่นิสัยและปฏิกิริยาตัดกันสุดขีด เช่น *Deadpan* ผู้รู้จริงแต่นิ่งเฉย/ประชด vs *Panic* ผู้รับเคราะห์ที่แตกตื่น/ตั้งคำถาม) และเพิ่ม **Creature น่ารักปนประหลาดแบบไม่พูด (non-verbal)** ได้ 1 ตัวต่อโลกเพื่อแทนกลไกสมองหรือแนวคิดวิทยาศาสตร์
- **Silhouette & Props:** ทุกตัวต้องอ่านทรงออกทันทีแม้ถมสีดำล้วน และมี **ชุดหรือพร็อพสุดจำง่าย/สุดประหลาด 1 อย่าง** ต่อตัวละคร
- **ความเชื่อมโยงกับเนื้อหา:** ตัวละครควรสวมบทบาทตามเรื่องของตอนนั้น (เช่น ตอนเรื่องความจำ/สมอง = ช่างเทคนิคประจำห้องควบคุมสมอง กับ อินเทิร์นขี้ลืม + ตัวตุ่นความทรงจำกินโพสต์อิท; ตอนเรื่องวิวัฒนาการ/นักล่า = มนุษย์ออฟฟิศขี้ระแวง กับ คู่มือ/โฮสต์โอลด์สคูลสายวิทย์ขี้เบื่อ + สัตว์ปรสิตอารมณ์)
- **Copyright Red Lines (บังคับเช็กทุกครั้ง):**
  - [ ] ไม่มีชายแก่ผมฟ้าชี้ใส่เสื้อกาวน์ขาว
  - [ ] ไม่มีเด็กเสื้อเหลืองคู่หู
  - [ ] ไม่มีชื่อ คำพูดติดปาก มุกเรอ โลโก้ หรือปืนพอร์ทัลที่คล้ายซีรีส์ที่มีอยู่จริง
  - [ ] ไม่มีตัวละคร Stick-Figure หัวกลมเส้นขีดเดิม

**ตาราง Template สำหรับกำหนด Cast ในแต่ละตอน (ใส่ลงใน `TREATMENT.md`):**

| `@ref` | ชื่อ / บทบาทในตอน | Silhouette, ทรงผม & ชุด/พร็อพเด่น | สีหลัก (ห้ามซ้ำโลกหลัก) | การแสดงออก / Reaction Contrast |
| :--- | :--- | :--- | :--- | :--- |
| `@lead_a` | *(เช่น ผู้ควบคุม/ตัวแทนเหตุผล)* | *(ระบุทรงเด่น + พร็อพ 1 อย่าง)* | *(สีประจำตัว)* | *(Deadpan / นิ่งตาย / ตาปรือ)* |
| `@lead_b` | *(เช่น ผู้รับผล/ตัวแทนผู้ชม)* | *(ระบุทรงเด่น + พร็อพ 1 อย่าง)* | *(สีประจำตัว)* | *(Panic / ตาเหลือก / nervous jitter)* |
| `@creature` | *(Optional — non-verbal)* | *(สัตว์ประหลาดเล็กน่ารักปนแปลก แทนกลไกหลัก)* | *(สีประจำโลก)* | *(เสียง SFX เท่านั้น ห้ามพูด)* |

#### 5.3 — `TREATMENT.md` (Treatment First, Demo Later)
ก่อนเปิดอ่าน `DEMO.md` หรือโค้ดตัวอย่างของ `scifi-toon` **บังคับเขียนไฟล์ `<project>/TREATMENT.md` ให้เสร็จก่อนเสมอ** โดยต้องครอบคลุม:
1. **3 Candidate Structures** และระบุว่าเลือกโครงสร้างไหนเพราะอะไร (อิงเนื้อหาและจังหวะ VO ไทย)
2. **Logline & Arc** (Setup → Turn → Climax → Reversal / Loop)
3. **Episode Character Bible** (ตามตาราง 5.2 + ผ่านการเช็ก Copyright Red Lines)
4. **World Palettes** (กำหนดสี hex 3–5 สีต่อแต่ละโลก/ฉาก + ระบุสี Glow เฉพาะพอร์ทัล/อุปกรณ์เดินทาง)
5. **Shot List & Camera Grammar** (ครบ `Start–End`, Framing, Camera Move, `Shooting for the Cut` / `Cutting on Action`, **Reaction Close-Up** หลังทุกภาพเหนือจริง, และ Seamless Loop สำหรับ Short-Form)
6. **Beat Sheet ซิงก์ตรงกับ VO ไทย** (อิงเวลาจริงจาก OUTPUT 3)
7. **Cue Map & Sound Design** (แนวเพลงประจำแต่ละโลก, จุด **Silence Punchline** ที่ตัดดนตรี+reverb, SFX/Foley, J-cut/L-cut)
8. **Type & Burned-In Subtitle Plan** (Upper-zone ALL CAPS English tags, local fonts `thai-bold.ttf` + `Fredoka`, pre-wrapped Thai `subs.json` + `.srt`, Safe Zone เหนือ `y = 1480` และจุดซ่อนซับช่วง Silence)

#### 5.4 — ขั้นตอนสร้างและเรนเดอร์วิดีโอด้วย `/lemo-opuscar`
1. **อ่านคู่มือของ `lemo-opuscar`:**
   - ใช้ `read_file` อ่าน `~/.gemini/config/skills/lemo-opuscar/SKILL.md`, `$LIB/AGENTS.md` และ `$LIB/styles/scifi-toon/STYLE.md`
2. **เตรียม Library และตรวจเครื่องมือ:**
   - รัน `sh "~/.gemini/config/skills/lemo-opuscar/scripts/setup.sh"` เพื่อรับค่า `LIB=<path>` และตรวจ Node / ffmpeg / Python (หากยังขาด dependencies ให้รัน `setup.sh deps` และเพิ่ม `deps music` เมื่อใช้ score สังเคราะห์)
3. **สร้างโฟลเดอร์โปรเจกต์:**
   - สร้างโฟลเดอร์ `<workspace>/<slug>/` (lowercase-hyphenated, ไม่มี `#` หรือ `?`)
   - ใช้ไฟล์เสียงพากย์ไทยของผู้ใช้ (`eleven_v4`, `th`, `ELEVENLABS_VOICE_ID` จาก `.env`) ที่สร้างไว้ใน STAGE 2 ที่ `<slug>/audio/voiceover.mp3` เป็นเสียงบรรยายเพียงหนึ่งเดียวของโปรเจกต์ (**ห้ามใช้ TTS ในตัวของ `lemo-opuscar` หรือเสียงภาษาอังกฤษจาก demo**)
4. **เขียน `TREATMENT.md` ให้เสร็จก่อน แล้วค่อยดูเทคนิคจาก Demo:**
   - เขียน `<slug>/TREATMENT.md` ตามหัวข้อ 5.3 ให้เสร็จสมบูรณ์
   - จากนั้นจึงอ่าน `$LIB/styles/scifi-toon/DEMO.md` (และรัน `sh "~/.gemini/config/skills/lemo-opuscar/scripts/setup.sh" demo scifi-toon` หากต้องการศึกษาเทคนิค `toon.js` / `chars.js` / `worlds.js` / `score.py` — **ยืมเฉพาะเทคนิคโค้ดเท่านั้น ห้ามลอกเนื้อเรื่อง ตัวละคร พร็อพ หรือไทม์ไลน์ของ demo**)
5. **เตรียมฟอนต์ Local & ตรวจ Style Frames ด้วยสายตาก่อนเรนเดอร์เต็ม (Mandatory Visual Self-Check):**
   - คัดลอก `C:\Windows\Fonts\leelawdb.ttf` ไปไว้ที่ `<slug>/fonts/thai-bold.ttf` และโหลดร่วมกับ `/core/fonts/fonts.css` (`Fredoka`) ใน `index.html`
   - เขียนโค้ดเรนเดอร์แบบโมดูล (`toon.js`, `chars.js`, `film.js`, `index.html`) แล้วรันจาก `$LIB`:
     - `node core/render/still.mjs "<project_abs_path>" <t1> <t2> ... --size 1080x1920`
     - `node core/render/readcheck.mjs "<project_abs_path>" --size 1080x1920` (**ต้องผ่าน `OK` ทุกป้าย**)
     - `core/render/sheet.py` สร้าง `stills_check.jpg`
   - **บังคับใช้ `read_file` เปิดดู `stills_check.jpg` และเฟรมสำคัญแบบเต็มจอ** เพื่อตรวจว่า: ฟอนต์ไทยคมชัดไม่เพี้ยน, ไม่มีหัวข้อตกขอบ, ไม่มีข้อความทับตัวละคร/ป้ายพร็อพ, silhouette & boiling outline ชัด, สีแบนไร้ gradient — **แก้ไขและตรวจซ้ำให้เรียบร้อยก่อนเริ่มเรนเดอร์คลิปเต็ม**
   - *ไม่ต้องหยุดรอผู้ใช้ตรวจ ยกเว้นผู้ใช้ร้องขอให้ตรวจ Storyboard ก่อน*
6. **ผลิตดนตรีสังเคราะห์ + Foley (Self-Contained Audio) & มิกซ์เสียง (`mix.py`):**
   - สร้าง `events.json` ด้วย `node core/render/events.mjs "<project_abs_path>" --size 1080x1920`
   - เขียน `mix.py` ด้วย NumPy ล้วน (**ไม่ต้องดาวน์โหลด sample ภายนอก**) เพื่อสังเคราะห์ `scifi-toon` score (theremin-like lead + analog bass + square arp + retro drums, เปลี่ยน cue ตามโลก) และ Foley ตรงกับ `events.json`
   - **Hard-cut music + reverb tail ทิ้งให้เงียบสนิท** ในช่วง Dead-Air Silence (เหลือแค่ room tone + clock tick), **duck music `~−9 dB`** ใต้ **เสียงพากย์ไทยของผู้ใช้ (`<slug>/audio/voiceover.mp3`)**, แล้วบันทึก `out/mix.wav`
7. **เรนเดอร์วิดีโอเต็ม, ปรับความดัง `−14 LUFS`, ตรวจสุดท้าย & ส่งมอบ:**
   - เรนเดอร์ภาพด้วย `node core/render/video.mjs "<project_abs_path>" --size 1080x1920 --fps 24 --workers 4 --out "<project_abs_path>\out\video.mp4"`
   - ทำ **two-pass `ffmpeg loudnorm`** (`I=-14:TP=-1.2:LRA=11`) + `alimiter` (`limit=0.8318`) → `out/mix_norm.wav`
   - Mux ภาพ + เสียงเป็น `<slug>.mp4` (`-c:v copy -c:a aac -b:a 256k -movflags +faststart -t <DUR>`)
   - สร้าง `poster.jpg` และ 12-frame `stills_check.jpg` **จากไฟล์ `.mp4` สุดท้ายจริง**, ตรวจ `ffprobe` (ขนาดภาพ `1080x1920`, `24 fps`, duration ตรงเสียง, loudness สุทธิ `≈ -14 to -15 LUFS`, `TP <= -1.0 dBTP`), และใช้ `read_file` เปิดดู `poster.jpg` + `stills_check.jpg` อีกครั้งก่อนส่งมอบพร้อม **OUTPUT 4**

#### ⚠️ Engineering Guardrails (บทเรียนที่แก้แล้วจาก EP 16 — ห้ามพลาดซ้ำ)
- **Canvas `drawText` transform:** ฟังก์ชัน `drawText` ที่รีเซ็ต `ctx.setTransform(1,0,0,1,0,0)` จะไม่รับ `ctx.translate/rotate/scale` — **ต้องแปลงพิกัดด้วย `tn.pt(x, y)` ก่อนส่งเข้า `drawText`** หรือส่ง `rot`/ขนาดฟอนต์ตรงเข้า helper เสมอ (ป้องกันหัวข้อหลุดไปมุม `(0,0)` หรือป้ายพร็อพเลื่อน)
- **Windows PowerShell + `ffmpeg` stderr:** อย่าปล่อยให้ `$ErrorActionPreference = 'Stop'` หยุดสคริปต์เมื่อ `ffmpeg` พิมพ์ข้อความปกติทาง stderr (เช่น `Guessed Channel Layout: mono`) — ให้จับ stderr แบบปลอดภัยแล้วเช็ก `$LASTEXITCODE` แทน
- **Thai Subtitle Wrapping:** แบ่งบรรทัดซับไทยแบบ pre-wrap ที่ขอบคำ/วลีใน `audio/subs.json` เท่านั้น ห้ามให้ Canvas ตัดตัวอักษรกลางคำเพื่อป้องกันสระลอยหรือวรรณยุกต์แยกบรรทัด

---

### STAGE 6 & 7 — Metadata + Pinned Comment + Thumbnail (OUTPUT 4)
สร้างข้อมูลสำหรับโพสต์คลิป:
- **Title:** <= 60 ตัวอักษร (Clickbait แต่ข้อมูลจริง + ล็อกคีย์เวิร์ดหลักให้อยู่ในหมวดหมู่เดียวกันอย่างชัดเจน เช่น จิตวิทยา/สมอง/พฤติกรรมมนุษย์ ห้ามใช้คำก้ำกึ่งข้ามหมวดหมู่เพื่อป้องกัน Cold Start Drop)
- **Pinned Comment (บังคับสำหรับ Short-Form):** ข้อความสำหรับเจ้าของช่องนำไปคอมเมนต์และกดปักหมุดทันทีที่อัปโหลด (ประกอบด้วยเกร็ดความรู้สั้นๆ ต่อยอดจากในคลิป 1 ประโยค + คำถามปลายเปิดชวนคนดูพิมพ์เล่าเรื่องตัวเอง เพื่อดึงให้วิดีโอพื้นหลังเล่นวนลูปจน APV > 100%+)
- **Description:** 200–300 คำ พร้อม Timestamps รายบท (สำหรับ Long-Form) หรือสรุปคีย์เวิร์ดหลัก 3–5 บรรทัดพร้อม Hashtags เฉพาะกลุ่ม (สำหรับ Short-Form)
- **Tags:** 10–15 คำค้นหาหลักที่อยู่ใน Audience Cluster เดียวกันทั้งหมด
- **Publishing Schedule Note:** เตือนให้เว้นระยะห่างการลงคลิปอย่างน้อย **18–24 ชั่วโมง** (ไม่ลง 2 คลิปชนกันในวันเดียวเพื่อไม่ให้แย่ง Seed Audience Pool กันเอง)
- **Thumbnail Concept (3 แบบ — สไตล์ `Sci-Fi Sitcom Toon`):** ออกแบบ 3 แนวคิดโดยใช้ **ตัวละครเฉพาะของตอนนั้น** (ไม่ใช้ Stick-Figure), เส้นขอบหนาดำแบบ hand-drawn, สีแบนตัดจัด (flat vibrant colour blocks + hard shadows), สีหน้าสุดขีด (ตกใจตาเหลือก vs deadpan ตาปรือ), และข้อความอังกฤษ ALL CAPS สั้นๆ 2–4 คำ (ไม่ใช้สีเขียวกรด+หยดเมือก) พร้อมระบุว่าใช้เฟรมไหนจาก `<slug>.mp4` หรือเขียน Prompt แยกสำหรับทำภาพปกได้

---

## 📊 หมวดที่ 5: ตารางตรวจสอบค่าสถิติ (YouTube Shorts Analytics Benchmark)

ใช้ตารางนี้อ้างอิงเพื่อวิเคราะห์และปรับจูนคลิปจากหน้า **YouTube Studio > Analytics > Reach & Engagement**:

| ตัวชี้วัด (Metric) | เกณฑ์ต้องปรับปรุง (ติดอยู่หลักร้อยวิว) | เกณฑ์มาตรฐาน (1K – 10K วิว) | เกณฑ์ไวรัล (ดันเข้า Wave ใหญ่) | แนวทางแก้ตามกฎ Blueprint V3 |
| :--- | :--- | :--- | :--- | :--- |
| **Stayed to watch (Viewed %)** | < 65% | 68% – 75% | **> 78% – 85%+** | ปรับเฟรม `0:00` ให้มี Dynamic Movement (พอร์ทัล/ซูม/ตกใจ) + SFX ใน `0.5s` แรก + สลับ World Palette (`[RULE_01]`, `[RULE_05]`) |
| **Average Percentage Viewed (APV)** | < 75% | 80% – 95% | **> 100% (เกิดการดูซ้ำ)** | หั่นความยาวลงมาที่ **38–52 วินาที** + เฉลยปมที่วิ 35–45 + ทำ Seamless Loop ทั้งภาพ/เสียง (`[RULE_02]`, `[RULE_04]`) |
| **ความยาวคลิปที่แนะนำ** | > 60 วินาที (ยืดเยื้อ/APV ตก) | 45 – 58 วินาที | **35 – 50 วินาที (กระชับ/วนลูป)** | คุมบทพูดที่ **85–115 คำ** (4 พยางค์/วิ) ตัดเกริ่นนำและตัดจบทันทีหลังเฉลย (`[RULE_02]`) |
| **อัตราส่วน Comment ต่อ View** | 0 Comments | มีคอมเมนต์ประปราย | **มีการถกเถียง/ตอบกลับในคอมเมนต์** | ทิ้งคำถามปลายเปิดเกี่ยวกับตัวคนดูช่วง 5 วิท้าย + ปักหมุดคอมเมนต์ชวนคุยทันที (`[RULE_07]`) |
| **Seed Audience Matching** | ค้างหลักสิบวิว (Cold Start Drop) | วิ่งขึ้นหลักร้อยใน 1–3 ชม. | **พุ่งเข้า Shorts Shelf ต่อเนื่อง** | ล็อก Keyword หมวดจิตวิทยา/สมองให้ชัดเจน ห้ามใช้คำก้ำกึ่ง + เว้นระยะโพสต์ 18–24 ชม. (`[RULE_08]`) |

#!/usr/bin/env python3
"""2.5D Torn-Paper Newspaper Collage Video Engine for shot-news-video.

Renders 1080x1920 30fps Full-Bleed vertical news documentaries with:
- Local OFL Kanit Thai fonts (line-height >= 1.42, overflow: visible)
- 2.5D torn-paper newspaper clippings, masking tape, parallax drift
- Animated hand-drawn red ink arrows and circles (stroke-dashoffset)
- Animated stat counters synced to narration
- Torn cost/impact receipt (serrated edge)
- Distressed red ink rubber stamps
- Paper-rip scene transitions + 35mm film grain overlay
- Boxless Kanit Safe-Zone subtitles (x: 80..879, y: 270..1248)
- Bottom-right Paper News watermark logo on every frame
- Newsroom documentary BGM (auto-ducked under ElevenLabs VO) + synthesized SFX
- 2-pass ffmpeg loudnorm mastering to -14 LUFS / True Peak <= -1.0 dBTP
- 3x2 contact-sheet.jpg for visual QA

Usage:
    python build_collage_news.py <path/to/spec.json> --out-dir <out_dir>
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import math
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal
from scipy.io import wavfile


SKILL_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = SKILL_DIR.parent.parent.parent
FONTS_DIR = SKILL_DIR / "assets" / "fonts"


def find_browser_executable() -> tuple[str | None, str | None]:
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        pw_root = Path(local_app) / "ms-playwright"
        if pw_root.exists():
            for pattern in (
                "chromium_headless_shell-*/*/chrome-headless-shell.exe",
                "chromium_headless_shell-*/*/*headless_shell*.exe",
                "chromium-*/*/chrome.exe",
            ):
                for candidate in sorted(pw_root.glob(pattern), reverse=True):
                    if candidate.is_file():
                        return str(candidate), None
    for chrome_path in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(local_app, r"Google\Chrome\Application\chrome.exe") if local_app else "",
    ):
        if chrome_path and Path(chrome_path).is_file():
            return chrome_path, None
    if Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe").is_file():
        return None, "msedge"
    return None, None


def file_to_data_uri(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        mime = "application/octet-stream"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def resolve_asset_path(raw_path: str, spec_dir: Path) -> Path:
    p = Path(raw_path)
    if p.is_absolute() and p.exists():
        return p
    for base in (spec_dir, Path.cwd(), SKILL_DIR, WORKSPACE_ROOT):
        cand = (base / p).resolve()
        if cand.exists():
            return cand
    raise FileNotFoundError(f"Asset not found: {raw_path} (searched relative to {spec_dir}, {Path.cwd()}, {SKILL_DIR}, {WORKSPACE_ROOT})")


def probe_duration(path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(proc.stdout.strip())


def build_font_css() -> str:
    weights = [
        ("Kanit-Medium.ttf", 500),
        ("Kanit-SemiBold.ttf", 600),
        ("Kanit-Bold.ttf", 700),
        ("Kanit-ExtraBold.ttf", 800),
    ]
    blocks = []
    for fname, weight in weights:
        fpath = FONTS_DIR / fname
        if not fpath.is_file():
            raise FileNotFoundError(f"Missing required font: {fpath}")
        b64 = base64.b64encode(fpath.read_bytes()).decode("ascii")
        blocks.append(
            f"@font-face {{ font-family: 'Kanit'; font-style: normal; font-weight: {weight}; "
            f"font-display: block; src: url('data:font/ttf;base64,{b64}') format('truetype'); }}"
        )
    return "\n".join(blocks)


def make_torn_polygon_css(seed: int, amp_y: float = 1.8, amp_x: float = 1.2, steps: int = 24) -> str:
    rng = np.random.default_rng(seed)
    pts = []
    # top edge
    for i in range(steps + 1):
        x = (i / steps) * 100.0
        y = float(rng.uniform(0.0, amp_y))
        pts.append(f"{x:.2f}% {y:.2f}%")
    # right edge
    for i in range(1, steps):
        x = 100.0 - float(rng.uniform(0.0, amp_x))
        y = (i / steps) * 100.0
        pts.append(f"{x:.2f}% {y:.2f}%")
    # bottom edge
    for i in range(steps, -1, -1):
        x = (i / steps) * 100.0
        y = 100.0 - float(rng.uniform(0.0, amp_y))
        pts.append(f"{x:.2f}% {y:.2f}%")
    # left edge
    for i in range(steps - 1, 0, -1):
        x = float(rng.uniform(0.0, amp_x))
        y = (i / steps) * 100.0
        pts.append(f"{x:.2f}% {y:.2f}%")
    return f"polygon({', '.join(pts)})"


def make_receipt_clip_css(teeth: int = 22) -> str:
    pts = []
    for i in range(teeth * 2 + 1):
        x = (i / (teeth * 2)) * 100.0
        y = 0.0 if i % 2 == 0 else 1.7
        pts.append(f"{x:.2f}% {y:.2f}%")
    for i in range(teeth * 2, -1, -1):
        x = (i / (teeth * 2)) * 100.0
        y = 100.0 if i % 2 == 0 else 98.1
        pts.append(f"{x:.2f}% {y:.2f}%")
    return f"polygon({', '.join(pts)})"


def build_html(spec: dict[str, Any], spec_dir: Path) -> str:
    font_css = build_font_css()
    width = int(spec["video"]["width"])
    height = int(spec["video"]["height"])
    duration = float(spec["project"]["duration_sec"])
    date_label = spec["project"].get("thai_date_label", "วันนี้ในอดีต")
    grain_intensity = float(spec["video"].get("film_grain_35mm", {}).get("intensity", 0.14))

    # Prepare watermark
    wm_cfg = spec["video"].get("watermark", {})
    wm_enabled = bool(wm_cfg.get("enabled", False))
    wm_data_uri = ""
    if wm_enabled:
        wm_path = resolve_asset_path(wm_cfg["path"], spec_dir)
        wm_data_uri = file_to_data_uri(wm_path)

    # Prepare scenes payload with embedded base64 editorial images
    scenes_payload = []
    for i, sc in enumerate(spec["scenes"]):
        img_path = resolve_asset_path(sc["editorial_image"], spec_dir)
        sc_copy = dict(sc)
        sc_copy["image_uri"] = file_to_data_uri(img_path)
        sc_copy["torn_poly"] = make_torn_polygon_css(100 + i * 17, amp_y=2.6, amp_x=1.6, steps=26)
        sc_copy["torn_poly_alt"] = make_torn_polygon_css(300 + i * 29, amp_y=2.0, amp_x=1.3, steps=22)
        sc_copy["receipt_poly"] = make_receipt_clip_css(22)
        scenes_payload.append(sc_copy)

    # Build grain SVG noise data URI (tileable)
    tear_edge_top = make_torn_polygon_css(777, amp_y=3.2, amp_x=0.8, steps=34)

    runtime_cfg = {
        "width": width,
        "height": height,
        "duration": duration,
        "dateLabel": date_label,
        "grainIntensity": grain_intensity,
        "scenes": scenes_payload,
        "safeZone": spec.get("safe_zone", {"top_px": 270, "bottom_px": 1248, "left_px": 80, "right_px": 879}),
        "tearEdge": tear_edge_top,
        "watermark": {
            "enabled": wm_enabled,
            "width": int(wm_cfg.get("width_px", 175)),
            "right": int(wm_cfg.get("margin_right_px", 36)),
            "bottom": int(wm_cfg.get("margin_bottom_px", 44)),
            "opacity": float(wm_cfg.get("opacity", 0.78)),
            "halo": bool(wm_cfg.get("light_halo", True)),
        },
        "subtitles": spec.get("subtitles", {}),
    }

    payload_json = json.dumps(runtime_cfg, ensure_ascii=False)

    wm_html = ""
    if wm_enabled:
        if runtime_cfg["watermark"]["halo"]:
            wm_style = (
                f"position:fixed; right:{runtime_cfg['watermark']['right']}px; "
                f"bottom:{runtime_cfg['watermark']['bottom']}px; "
                f"width:{runtime_cfg['watermark']['width'] + 26}px; "
                f"padding:10px 13px; border-radius:18px; "
                f"background:radial-gradient(ellipse at center, rgba(255,250,240,0.82) 0%, rgba(255,250,240,0.58) 58%, rgba(255,250,240,0.0) 96%); "
                f"z-index:95; pointer-events:none; display:flex; align-items:center; justify-content:center;"
            )
            img_filter = "drop-shadow(0 0 2px rgba(255,252,245,0.98)) drop-shadow(0 0 6px rgba(255,250,240,0.92)) drop-shadow(0 3px 8px rgba(0,0,0,0.42))"
        else:
            wm_style = (
                f"position:fixed; right:{runtime_cfg['watermark']['right']}px; "
                f"bottom:{runtime_cfg['watermark']['bottom']}px; "
                f"width:{runtime_cfg['watermark']['width']}px; z-index:95; pointer-events:none;"
            )
            img_filter = "drop-shadow(0 3px 10px rgba(0,0,0,0.45))"
        wm_html = (
            f'<div id="watermark-wrap" style="{wm_style}">'
            f'<img id="watermark-logo" src="{wm_data_uri}" alt="Paper News" '
            f'style="width:{runtime_cfg["watermark"]["width"]}px; height:auto; display:block; '
            f'opacity:{max(0.86, runtime_cfg["watermark"]["opacity"])}; filter:{img_filter};" />'
            f'</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="utf-8" />
<style>
{font_css}

* {{
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}}

html, body {{
  width: {width}px;
  height: {height}px;
  overflow: hidden;
  background: #0d0b09;
  font-family: 'Kanit', sans-serif;
  -webkit-font-smoothing: antialiased;
}}

#stage {{
  position: relative;
  width: {width}px;
  height: {height}px;
  overflow: hidden;
  background: #0d0b09;
}}

.scene-layer {{
  position: absolute;
  inset: 0;
  width: {width}px;
  height: {height}px;
  overflow: hidden;
  opacity: 0;
}}

.bg-wrap {{
  position: absolute;
  inset: -40px;
  overflow: hidden;
}}

.bg-img {{
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center;
  transform-origin: center center;
  filter: contrast(1.06) saturate(0.88) brightness(0.76);
}}

.bg-vignette {{
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse at 45% 42%, rgba(0,0,0,0.06) 0%, rgba(10,8,6,0.58) 72%, rgba(6,4,3,0.88) 100%),
    linear-gradient(180deg, rgba(8,6,5,0.56) 0%, rgba(8,6,5,0.16) 24%, rgba(8,6,5,0.22) 56%, rgba(6,5,4,0.78) 100%);
  pointer-events: none;
}}

/* Subtle archival sepia wash */
.bg-tint {{
  position: absolute;
  inset: 0;
  background: rgba(58, 40, 22, 0.14);
  mix-blend-mode: multiply;
  pointer-events: none;
}}

/* Safe-zone Masthead Ribbon (top >= 270px, x: 80..879) */
#masthead {{
  position: fixed;
  left: 80px;
  top: 278px;
  max-width: 799px;
  z-index: 60;
  filter: drop-shadow(0 10px 18px rgba(0,0,0,0.52));
}}

#masthead-inner {{
  display: inline-flex;
  align-items: center;
  gap: 14px;
  background: linear-gradient(135deg, #f5edd9 0%, #e7dcc0 100%);
  color: #161412;
  padding: 10px 26px 12px 22px;
  border-left: 10px solid #c62828;
  font-size: 27px;
  font-weight: 700;
  line-height: 1.44;
  letter-spacing: 0.3px;
  overflow: visible;
  transform: rotate(-1.2deg);
  clip-path: polygon(0% 4%, 14% 0%, 28% 5%, 44% 1%, 62% 5%, 79% 0%, 96% 4%, 100% 0%, 99% 96%, 84% 100%, 67% 95%, 49% 100%, 30% 96%, 12% 100%, 0% 95%);
}}

.masthead-dot {{
  width: 13px;
  height: 13px;
  border-radius: 50%;
  background: #d62828;
  flex-shrink: 0;
}}

/* Tape strips */
.tape {{
  position: absolute;
  width: 134px;
  height: 36px;
  background: linear-gradient(180deg, rgba(242, 229, 186, 0.78) 0%, rgba(226, 209, 158, 0.68) 100%);
  box-shadow: 0 3px 6px rgba(0,0,0,0.28), inset 0 0 8px rgba(255,255,255,0.35);
  border-left: 2px dotted rgba(200,180,120,0.55);
  border-right: 2px dotted rgba(200,180,120,0.55);
  z-index: 25;
  pointer-events: none;
}}

/* 2.5D Torn Newspaper Card */
.collage-wrap {{
  position: absolute;
  filter: drop-shadow(0 20px 30px rgba(0,0,0,0.62)) drop-shadow(0 6px 10px rgba(0,0,0,0.45));
  z-index: 20;
  will-change: transform, opacity;
}}

.news-card {{
  position: relative;
  background:
    repeating-linear-gradient(
      0deg,
      rgba(90, 74, 52, 0.035) 0px,
      rgba(90, 74, 52, 0.035) 2px,
      transparent 2px,
      transparent 28px
    ),
    radial-gradient(circle at 18% 22%, #faf3e3 0%, #f0e4ca 55%, #dfd0b0 100%);
  color: #171411;
  padding: 28px 34px 32px 34px;
  overflow: visible;
}}

.news-rule {{
  height: 3px;
  background: #231f1b;
  margin: 6px 0 12px 0;
  opacity: 0.78;
}}

.news-rule-thin {{
  height: 1.5px;
  background: #3d352d;
  margin: 8px 0;
  opacity: 0.45;
}}

.news-kicker {{
  font-size: 23px;
  font-weight: 700;
  color: #b71c1c;
  letter-spacing: 0.8px;
  line-height: 1.42;
  overflow: visible;
  text-transform: uppercase;
}}

.news-headline {{
  font-size: 42px;
  font-weight: 800;
  color: #141210;
  line-height: 1.40;
  overflow: visible;
  padding-top: 2px;
}}

.news-sub {{
  font-size: 27px;
  font-weight: 600;
  color: #362f27;
  line-height: 1.44;
  overflow: visible;
  margin-top: 6px;
}}

.news-columns {{
  display: flex;
  gap: 12px;
  margin-top: 12px;
  opacity: 0.28;
}}

.news-col-lines {{
  flex: 1;
  height: 22px;
  background: repeating-linear-gradient(
    180deg,
    #2b251f 0px,
    #2b251f 3px,
    transparent 3px,
    transparent 8px
  );
}}

/* Stat counter block */
.stat-card-wrap {{
  position: absolute;
  filter: drop-shadow(0 18px 26px rgba(0,0,0,0.65));
  z-index: 28;
  will-change: transform, opacity;
}}

.stat-card {{
  background: linear-gradient(145deg, #1b1815 0%, #2a241f 100%);
  border-top: 8px solid #d62828;
  color: #fbf4e4;
  padding: 20px 30px 24px 30px;
  overflow: visible;
}}

.stat-label {{
  font-size: 24px;
  font-weight: 600;
  color: #f4d37e;
  line-height: 1.42;
  overflow: visible;
}}

.stat-value {{
  font-size: 74px;
  font-weight: 800;
  color: #ffffff;
  line-height: 1.24;
  letter-spacing: -1px;
  overflow: visible;
  font-variant-numeric: tabular-nums;
}}

.stat-unit {{
  font-size: 29px;
  font-weight: 700;
  color: #ff6b6b;
  line-height: 1.40;
  overflow: visible;
  margin-top: 2px;
}}

/* Badges row inside Scene 2 */
.badge-row {{
  display: flex;
  flex-wrap: nowrap;
  gap: 14px;
  margin-top: 14px;
}}

.mini-badge {{
  flex: 1;
  background: #1b1815;
  color: #f8f1e0;
  padding: 12px 14px 14px 14px;
  border-bottom: 5px solid #d62828;
  text-align: center;
  overflow: visible;
}}

.mini-badge-val {{
  font-size: 32px;
  font-weight: 800;
  color: #ffd166;
  line-height: 1.32;
  overflow: visible;
}}

.mini-badge-lbl {{
  font-size: 19px;
  font-weight: 600;
  color: #e8dfd0;
  line-height: 1.42;
  overflow: visible;
}}

/* Torn Cost Receipt */
.receipt-wrap {{
  position: absolute;
  filter: drop-shadow(0 22px 32px rgba(0,0,0,0.72));
  z-index: 32;
  will-change: transform, opacity;
}}

.receipt-paper {{
  background: linear-gradient(180deg, #faf6ea 0%, #ede6d4 100%);
  color: #191613;
  padding: 30px 30px 36px 30px;
  overflow: visible;
}}

.receipt-title {{
  font-size: 26px;
  font-weight: 800;
  letter-spacing: 1.5px;
  text-align: center;
  color: #1a1714;
  line-height: 1.40;
  border-bottom: 3px dashed #3d352d;
  padding-bottom: 10px;
  margin-bottom: 12px;
  overflow: visible;
}}

.receipt-row {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  padding: 7px 0;
  border-bottom: 1.5px dotted rgba(60,50,40,0.42);
  font-size: 24px;
  font-weight: 600;
  line-height: 1.44;
  overflow: visible;
}}

.receipt-val {{
  font-weight: 800;
  color: #b71c1c;
  white-space: nowrap;
  overflow: visible;
}}

.receipt-total {{
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 3px solid #1a1714;
  font-size: 28px;
  font-weight: 800;
  line-height: 1.44;
  overflow: visible;
}}

.receipt-total-val {{
  color: #d62828;
  font-size: 30px;
  overflow: visible;
}}

/* Red Ink Rubber Stamp */
.stamp-wrap {{
  position: absolute;
  z-index: 42;
  pointer-events: none;
  will-change: transform, opacity;
}}

.red-stamp {{
  display: inline-block;
  padding: 8px 22px 10px 22px;
  border: 7px solid #d91c1c;
  outline: 2.5px solid #d91c1c;
  outline-offset: -11px;
  border-radius: 6px;
  color: #c81515;
  background: rgba(255, 245, 232, 0.80);
  font-size: 36px;
  font-weight: 800;
  letter-spacing: 2.2px;
  line-height: 1.32;
  text-transform: uppercase;
  box-shadow: inset 0 0 14px rgba(180,20,20,0.18), 0 8px 18px rgba(0,0,0,0.48);
  overflow: visible;
  mix-blend-mode: normal;
}}

/* Hand-drawn Red Ink SVG Layer */
.ink-svg {{
  position: absolute;
  inset: 0;
  width: {width}px;
  height: {height}px;
  pointer-events: none;
  z-index: 38;
  overflow: visible;
}}

/* Paper-Rip Transition Sheet */
#paper-rip {{
  position: fixed;
  left: -80px;
  top: -120px;
  width: {width + 160}px;
  height: {height + 240}px;
  z-index: 80;
  pointer-events: none;
  opacity: 0;
  filter: drop-shadow(0 18px 34px rgba(0,0,0,0.75));
}}

#paper-rip-sheet {{
  width: 100%;
  height: 100%;
  background:
    repeating-linear-gradient(
      0deg,
      rgba(90, 72, 48, 0.05) 0px,
      rgba(90, 72, 48, 0.05) 3px,
      transparent 3px,
      transparent 32px
    ),
    linear-gradient(155deg, #f3ebd7 0%, #e4d6b8 55%, #d6c5a0 100%);
  clip-path: polygon(
    0% 5%, 8% 2%, 17% 6%, 26% 1%, 36% 5%, 45% 2%, 55% 6%, 64% 1%, 74% 5%, 84% 2%, 93% 6%, 100% 2%,
    100% 94%, 91% 98%, 82% 93%, 72% 99%, 63% 94%, 53% 98%, 43% 93%, 33% 99%, 24% 94%, 14% 98%, 5% 93%, 0% 97%
  );
  border-top: 14px solid #fff8ea;
  border-bottom: 14px solid #fff8ea;
}}

/* Boxless Kanit Subtitles strictly inside Safe Zone (x: 80..879, y <= 1248) */
#subtitle-zone {{
  position: fixed;
  left: 80px;
  width: 799px;
  bottom: 690px;
  z-index: 75;
  text-align: center;
  pointer-events: none;
  overflow: visible;
}}

#subtitle-text {{
  display: inline-block;
  font-family: 'Kanit', sans-serif;
  font-size: 46px;
  font-weight: 800;
  line-height: 1.44;
  color: #ffffff;
  background: transparent;
  padding: 12px 6px 14px 6px;
  overflow: visible;
  text-shadow:
    -3px -3px 0 #0d0b09,
     3px -3px 0 #0d0b09,
    -3px  3px 0 #0d0b09,
     3px  3px 0 #0d0b09,
     0px -4px 0 #0d0b09,
     0px  4px 0 #0d0b09,
    -4px  0px 0 #0d0b09,
     4px  0px 0 #0d0b09,
     0px  8px 22px rgba(0, 0, 0, 0.92);
}}

#subtitle-text .hl-red {{
  color: #ff5e5e;
}}

#subtitle-text .hl-gold {{
  color: #ffd166;
}}

/* Subtle progress line at very top (outside safe zone, subtle editorial touch) */
#progress-bar-bg {{
  position: fixed;
  left: 0;
  top: 0;
  width: 100%;
  height: 7px;
  background: rgba(255,255,255,0.16);
  z-index: 90;
}}

#progress-bar-fill {{
  height: 100%;
  width: 0%;
  background: linear-gradient(90deg, #d62828 0%, #ff6b6b 100%);
}}

/* 35mm Film Grain Canvas */
#grain-canvas {{
  position: fixed;
  inset: 0;
  width: {width}px;
  height: {height}px;
  z-index: 88;
  pointer-events: none;
  mix-blend-mode: overlay;
  opacity: {grain_intensity:.2f};
}}
</style>
</head>
<body>
<div id="stage">
  <div id="scenes-root"></div>

  <div id="masthead">
    <div id="masthead-inner">
      <span class="masthead-dot"></span>
      <span id="masthead-text"></span>
    </div>
  </div>

  <div id="subtitle-zone">
    <div id="subtitle-text"></div>
  </div>

  <div id="paper-rip"><div id="paper-rip-sheet"></div></div>

  <canvas id="grain-canvas" width="270" height="480"></canvas>

  <div id="progress-bar-bg"><div id="progress-bar-fill"></div></div>
  {wm_html}
</div>

<script>
const CFG = {payload_json};

function clamp(v, lo, hi) {{
  return Math.max(lo, Math.min(hi, v));
}}

function easeOutCubic(x) {{
  const t = clamp(x, 0, 1);
  return 1 - Math.pow(1 - t, 3);
}}

function easeOutBack(x) {{
  const t = clamp(x, 0, 1);
  const c1 = 1.70158;
  const c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}}

function escapeHtml(s) {{
  return String(s).replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));
}}

function formatCaption(raw) {{
  // Supports {{red:text}} and {{gold:text}} markup
  let s = escapeHtml(raw);
  s = s.replace(/\\{{\\{{red:(.*?)\\}}\\}}|\\{{red:(.*?)\\}}/g, (_, a, b) => `<span class="hl-red">${{a || b}}</span>`);
  s = s.replace(/\\{{\\{{gold:(.*?)\\}}\\}}|\\{{gold:(.*?)\\}}/g, (_, a, b) => `<span class="hl-gold">${{a || b}}</span>`);
  return s;
}}

function formatCounterValue(sc, val) {{
  const cfg = sc.stat_counter;
  if (!cfg) return '';
  const dec = Number(cfg.decimals || 0);
  const prefix = cfg.prefix || '';
  const suffix = cfg.suffix || '';
  let numStr = dec > 0 ? val.toFixed(dec) : Math.round(val).toLocaleString('en-US');
  return prefix + numStr + suffix;
}}

// Build deterministic scene DOM once
const scenesRoot = document.getElementById('scenes-root');
document.getElementById('masthead-text').textContent = CFG.dateLabel;

const sceneRefs = CFG.scenes.map((sc, idx) => {{
  const el = document.createElement('div');
  el.className = 'scene-layer';
  el.id = `scene-${{idx}}`;

  // Background
  const bgWrap = document.createElement('div');
  bgWrap.className = 'bg-wrap';
  const bgImg = document.createElement('img');
  bgImg.className = 'bg-img';
  bgImg.src = sc.image_uri;
  bgWrap.appendChild(bgImg);
  el.appendChild(bgWrap);

  const tint = document.createElement('div');
  tint.className = 'bg-tint';
  el.appendChild(tint);

  const vig = document.createElement('div');
  vig.className = 'bg-vignette';
  el.appendChild(vig);

  // Per-scene layout coordinates (all strictly inside Safe Zone x:80..879, y:365..1030)
  const cardCfg = sc.card || {{}};
  const cardLeft = cardCfg.left_px ?? 84;
  const cardTop = cardCfg.top_px ?? 382;
  const cardWidth = cardCfg.width_px ?? 788;
  const cardRot = cardCfg.rotate_deg ?? (idx % 2 === 0 ? -1.4 : 1.3);

  const collageWrap = document.createElement('div');
  collageWrap.className = 'collage-wrap';
  collageWrap.style.left = cardLeft + 'px';
  collageWrap.style.top = cardTop + 'px';
  collageWrap.style.width = cardWidth + 'px';

  const newsCard = document.createElement('div');
  newsCard.className = 'news-card';
  newsCard.style.clipPath = sc.torn_poly;

  let badgesHtml = '';
  if (Array.isArray(sc.badges) && sc.badges.length > 0) {{
    badgesHtml = '<div class="badge-row">' + sc.badges.map(b =>
      `<div class="mini-badge"><div class="mini-badge-val">${{escapeHtml(b.value)}}</div><div class="mini-badge-lbl">${{escapeHtml(b.label)}}</div></div>`
    ).join('') + '</div>';
  }}

  newsCard.innerHTML = `
    <div class="news-kicker">${{escapeHtml(sc.kicker || sc.stage || '')}}</div>
    <div class="news-rule"></div>
    <div class="news-headline">${{escapeHtml(sc.headline || '')}}</div>
    ${{sc.subtext ? `<div class="news-sub">${{escapeHtml(sc.subtext)}}</div>` : ''}}
    ${{badgesHtml}}
    <div class="news-rule-thin"></div>
    <div class="news-columns">
      <div class="news-col-lines"></div>
      <div class="news-col-lines"></div>
      <div class="news-col-lines"></div>
    </div>
  `;
  collageWrap.appendChild(newsCard);

  // Masking tape corners
  if (sc.collage_layers && sc.collage_layers.masking_tape) {{
    const t1 = document.createElement('div');
    t1.className = 'tape';
    t1.style.left = '-22px';
    t1.style.top = '-14px';
    t1.style.transform = 'rotate(-16deg)';
    collageWrap.appendChild(t1);

    const t2 = document.createElement('div');
    t2.className = 'tape';
    t2.style.right = '-24px';
    t2.style.top = '-16px';
    t2.style.transform = 'rotate(14deg)';
    collageWrap.appendChild(t2);
  }}
  el.appendChild(collageWrap);

  // Animated Stat Counter card
  let statWrap = null;
  let statValEl = null;
  if (sc.stat_counter && sc.stat_counter.enabled) {{
    const st = sc.stat_counter;
    statWrap = document.createElement('div');
    statWrap.className = 'stat-card-wrap';
    statWrap.style.left = (st.left_px ?? 112) + 'px';
    statWrap.style.top = (st.top_px ?? 720) + 'px';
    statWrap.style.width = (st.width_px ?? 540) + 'px';

    const stRot = st.rotate_deg ?? (idx % 2 === 0 ? 1.8 : -1.6);
    statWrap.dataset.rot = String(stRot);

    const statCard = document.createElement('div');
    statCard.className = 'stat-card';
    statCard.style.clipPath = sc.torn_poly_alt;
    statCard.innerHTML = `
      <div class="stat-label">${{escapeHtml(st.label || '')}}</div>
      <div class="stat-value"></div>
      ${{st.unit ? `<div class="stat-unit">${{escapeHtml(st.unit)}}</div>` : ''}}
    `;
    statValEl = statCard.querySelector('.stat-value');
    statWrap.appendChild(statCard);

    const ts = document.createElement('div');
    ts.className = 'tape';
    ts.style.width = '112px';
    ts.style.height = '30px';
    ts.style.right = '24px';
    ts.style.top = '-14px';
    ts.style.transform = 'rotate(8deg)';
    statWrap.appendChild(ts);

    el.appendChild(statWrap);
  }}

  // Torn Cost Receipt (Scene 3)
  let receiptWrap = null;
  if (sc.receipt && sc.receipt.enabled) {{
    const rc = sc.receipt;
    receiptWrap = document.createElement('div');
    receiptWrap.className = 'receipt-wrap';
    receiptWrap.style.left = (rc.left_px ?? 148) + 'px';
    receiptWrap.style.top = (rc.top_px ?? 606) + 'px';
    receiptWrap.style.width = (rc.width_px ?? 668) + 'px';

    const rcPaper = document.createElement('div');
    rcPaper.className = 'receipt-paper';
    rcPaper.style.clipPath = sc.receipt_poly;
    const rowsHtml = (rc.items || []).map(it =>
      `<div class="receipt-row"><span>${{escapeHtml(it.label)}}</span><span class="receipt-val">${{escapeHtml(it.value)}}</span></div>`
    ).join('');
    rcPaper.innerHTML = `
      <div class="receipt-title">${{escapeHtml(rc.title || 'COST RECEIPT')}}</div>
      ${{rowsHtml}}
      <div class="receipt-total">
        <span>${{escapeHtml(rc.total_label || 'TOTAL')}}</span>
        <span class="receipt-total-val">${{escapeHtml(rc.total_value || '')}}</span>
      </div>
    `;
    receiptWrap.appendChild(rcPaper);

    const rt = document.createElement('div');
    rt.className = 'tape';
    rt.style.width = '130px';
    rt.style.height = '32px';
    rt.style.left = 'calc(50% - 65px)';
    rt.style.top = '-12px';
    rt.style.transform = 'rotate(-4deg)';
    receiptWrap.appendChild(rt);

    el.appendChild(receiptWrap);
  }}

  // Red Ink Rubber Stamp
  let stampWrap = null;
  if (sc.collage_layers && sc.collage_layers.red_stamp && sc.collage_layers.red_stamp.enabled) {{
    const sp = sc.collage_layers.red_stamp;
    stampWrap = document.createElement('div');
    stampWrap.className = 'stamp-wrap';
    stampWrap.style.left = (sp.left_px ?? 435) + 'px';
    stampWrap.style.top = (sp.top_px ?? 842) + 'px';
    stampWrap.dataset.rot = String(sp.rotate_deg ?? -9);
    stampWrap.innerHTML = `<div class="red-stamp">${{escapeHtml(sp.text)}}</div>`;
    el.appendChild(stampWrap);
  }}

  // Hand-drawn Red Ink SVG (arrow + circle)
  const svgNS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('class', 'ink-svg');
  svg.setAttribute('viewBox', `0 0 ${{CFG.width}} ${{CFG.height}}`);

  let arrowPath = null;
  let arrowHead = null;
  if (sc.collage_layers && sc.collage_layers.red_ink_arrow) {{
    const arr = sc.arrow_geom || {{ d: 'M 755 620 Q 815 700 680 760', hx: 680, hy: 760, hrot: 150 }};
    arrowPath = document.createElementNS(svgNS, 'path');
    arrowPath.setAttribute('d', arr.d);
    arrowPath.setAttribute('fill', 'none');
    arrowPath.setAttribute('stroke', '#e02424');
    arrowPath.setAttribute('stroke-width', '10');
    arrowPath.setAttribute('stroke-linecap', 'round');
    arrowPath.setAttribute('stroke-linejoin', 'round');
    arrowPath.style.filter = 'drop-shadow(0 3px 6px rgba(0,0,0,0.45))';
    svg.appendChild(arrowPath);

    arrowHead = document.createElementNS(svgNS, 'path');
    arrowHead.setAttribute('d', 'M -24 -16 L 2 0 L -24 16');
    arrowHead.setAttribute('fill', 'none');
    arrowHead.setAttribute('stroke', '#e02424');
    arrowHead.setAttribute('stroke-width', '10');
    arrowHead.setAttribute('stroke-linecap', 'round');
    arrowHead.setAttribute('stroke-linejoin', 'round');
    arrowHead.setAttribute('transform', `translate(${{arr.hx}}, ${{arr.hy}}) rotate(${{arr.hrot}})`);
    arrowHead.style.filter = 'drop-shadow(0 3px 6px rgba(0,0,0,0.45))';
    svg.appendChild(arrowHead);
  }}

  let circlePath = null;
  if (sc.collage_layers && sc.collage_layers.red_ink_circle) {{
    const cir = sc.circle_geom || {{ cx: 382, cy: 842, rx: 245, ry: 95 }};
    // Hand-drawn imperfect double loop ellipse path
    const pts = [];
    for (let k = 0; k <= 36; k++) {{
      const a = (k / 36) * Math.PI * 2.08 - 0.35;
      const wob = 1.0 + 0.04 * Math.sin(k * 1.7 + idx) + 0.03 * Math.cos(k * 2.3);
      const px = cir.cx + Math.cos(a) * cir.rx * wob;
      const py = cir.cy + Math.sin(a) * cir.ry * wob;
      pts.push((k === 0 ? 'M ' : 'L ') + px.toFixed(1) + ' ' + py.toFixed(1));
    }}
    circlePath = document.createElementNS(svgNS, 'path');
    circlePath.setAttribute('d', pts.join(' '));
    circlePath.setAttribute('fill', 'none');
    circlePath.setAttribute('stroke', '#e02424');
    circlePath.setAttribute('stroke-width', '8');
    circlePath.setAttribute('stroke-linecap', 'round');
    circlePath.setAttribute('stroke-linejoin', 'round');
    circlePath.style.filter = 'drop-shadow(0 3px 6px rgba(0,0,0,0.45))';
    svg.appendChild(circlePath);
  }}
  el.appendChild(svg);

  scenesRoot.appendChild(el);
  return {{
    sc,
    idx,
    el,
    bgImg,
    collageWrap,
    cardRot,
    statWrap,
    statValEl,
    receiptWrap,
    stampWrap,
    arrowPath,
    arrowHead,
    circlePath,
    arrowLen: 0,
    circleLen: 0,
  }};
}});

// Measure SVG path lengths after mount
sceneRefs.forEach(r => {{
  if (r.arrowPath) {{
    r.arrowLen = r.arrowPath.getTotalLength();
    r.arrowPath.style.strokeDasharray = r.arrowLen;
    r.arrowPath.style.strokeDashoffset = r.arrowLen;
  }}
  if (r.circlePath) {{
    r.circleLen = r.circlePath.getTotalLength();
    r.circlePath.style.strokeDasharray = r.circleLen;
    r.circlePath.style.strokeDashoffset = r.circleLen;
  }}
}});

// Deterministic pseudo-random 35mm film grain drawer
const grainCanvas = document.getElementById('grain-canvas');
const gCtx = grainCanvas.getContext('2d');
const grainImgData = gCtx.createImageData(grainCanvas.width, grainCanvas.height);

function drawGrain(frameIdx) {{
  const data = grainImgData.data;
  let seed = (frameIdx * 2654435761 + 1013904223) >>> 0;
  for (let i = 0; i < data.length; i += 4) {{
    seed = (Math.imul(seed ^ (seed >>> 15), 2246822519) + 3266489917) >>> 0;
    const v = 100 + ((seed >>> 24) & 0x7f);
    data[i] = v;
    data[i + 1] = v - 2;
    data[i + 2] = v - 6;
    data[i + 3] = 255;
  }}
  gCtx.putImageData(grainImgData, 0, 0);
}}

const ripEl = document.getElementById('paper-rip');
const subTextEl = document.getElementById('subtitle-text');
const progressFill = document.getElementById('progress-bar-fill');
const mastheadInner = document.getElementById('masthead-inner');

// Precompute transition timestamps (scene boundaries)
const transitions = [];
for (let i = 1; i < CFG.scenes.length; i++) {{
  transitions.push(CFG.scenes[i].start_sec);
}}

window.renderAt = function(t) {{
  const dur = CFG.duration;
  const frameIdx = Math.round(t * 30);
  progressFill.style.width = `${{clamp((t / dur) * 100, 0, 100).toFixed(3)}}%`;

  // Subtle masthead breathing
  const mDrop = easeOutBack(clamp(t / 0.45, 0, 1));
  mastheadInner.style.transform = `translateY(${{(1 - mDrop) * -28}}px) rotate(${{-1.2 + Math.sin(t * 0.8) * 0.25}}deg)`;
  mastheadInner.style.opacity = clamp(t / 0.22, 0.35, 1);

  // Determine active scene
  let activeIdx = 0;
  for (let i = 0; i < CFG.scenes.length; i++) {{
    if (t >= CFG.scenes[i].start_sec) activeIdx = i;
  }}

  let activeCaption = '';
  let captionT = 0;

  sceneRefs.forEach((r, idx) => {{
    const sc = r.sc;
    const isActive = idx === activeIdx;
    r.el.style.opacity = isActive ? '1' : '0';
    if (!isActive) return;

    const localT = t - sc.start_sec;
    const scDur = Math.max(0.1, sc.end_sec - sc.start_sec);
    const p = clamp(localT / scDur, 0, 1);

    // Full-bleed Ken Burns motion + gentle parallax
    const zoom = (idx % 2 === 0) ? (1.03 + p * 0.09) : (1.12 - p * 0.08);
    const panX = Math.sin(p * Math.PI + idx) * 18;
    const panY = (idx % 2 === 0 ? -1 : 1) * (p - 0.5) * 26;
    r.bgImg.style.transform = `translate(${{panX.toFixed(2)}}px, ${{panY.toFixed(2)}}px) scale(${{zoom.toFixed(4)}})`;

    // Main 2.5D Torn Newspaper Card entrance + parallax drift
    const cardEnter = easeOutBack(clamp(localT / 0.52, 0, 1));
    const cardFloatX = Math.sin(t * 0.9 + idx * 1.4) * 5;
    const cardFloatY = Math.cos(t * 0.75 + idx) * 4;
    const cardSlideY = (1 - cardEnter) * 56;
    r.collageWrap.style.opacity = String(clamp(localT / 0.22, idx === 0 ? 0.85 : 0, 1));
    r.collageWrap.style.transform = `translate(${{cardFloatX.toFixed(2)}}px, ${{(cardSlideY + cardFloatY).toFixed(2)}}px) rotate(${{(r.cardRot + Math.sin(t * 0.5) * 0.35).toFixed(2)}}deg)`;

    // Stat Counter animation
    if (r.statWrap && sc.stat_counter) {{
      const st = sc.stat_counter;
      const stLocal = t - st.start_sec;
      const showAt = st.show_at_sec ?? (st.start_sec - 0.25);
      const stEnter = easeOutBack(clamp((t - showAt) / 0.42, 0, 1));
      const countP = easeOutCubic(clamp(stLocal / Math.max(0.2, st.duration_sec), 0, 1));
      const hideAfter = st.hide_after_sec ?? 9999;
      const fadeOut = t > hideAfter ? clamp(1 - (t - hideAfter) / 0.35, 0, 1) : 1;

      const curVal = st.from_value + (st.to_value - st.from_value) * countP;
      if (t >= st.start_sec + st.duration_sec && st.final_display) {{
        r.statValEl.textContent = st.final_display;
      }} else {{
        r.statValEl.textContent = formatCounterValue(sc, curVal);
      }}

      const stRot = parseFloat(r.statWrap.dataset.rot || '1.2');
      r.statWrap.style.opacity = String(clamp((t - showAt) / 0.2, 0, 1) * fadeOut);
      r.statWrap.style.transform = `translateY(${{((1 - stEnter) * 44).toFixed(1)}}px) scale(${{(0.84 + 0.16 * stEnter).toFixed(3)}}) rotate(${{stRot}}deg)`;
    }}

    // Torn Cost Receipt animation
    if (r.receiptWrap && sc.receipt) {{
      const rc = sc.receipt;
      const rLocal = t - rc.show_at_sec;
      const rEnter = easeOutBack(clamp(rLocal / 0.55, 0, 1));
      const rRot = rc.rotate_deg ?? -1.5;
      r.receiptWrap.style.opacity = String(clamp(rLocal / 0.22, 0, 1));
      r.receiptWrap.style.transform = `translateY(${{((1 - rEnter) * 160).toFixed(1)}}px) rotate(${{(rRot + Math.sin(t * 0.7) * 0.3).toFixed(2)}}deg)`;
    }}

    // Red Ink Rubber Stamp slam-in
    if (r.stampWrap && sc.collage_layers.red_stamp) {{
      const sp = sc.collage_layers.red_stamp;
      const sLocal = t - sp.at_sec;
      const sRot = parseFloat(r.stampWrap.dataset.rot || '-9');
      if (sLocal < 0) {{
        r.stampWrap.style.opacity = '0';
      }} else {{
        const sP = clamp(sLocal / 0.22, 0, 1);
        const sScale = 2.4 - 1.4 * easeOutCubic(sP) + (sP > 0.75 ? Math.sin((sP - 0.75) * Math.PI * 4) * 0.04 : 0);
        r.stampWrap.style.opacity = String(clamp(sLocal / 0.08, 0, 0.94));
        r.stampWrap.style.transform = `scale(${{sScale.toFixed(3)}}) rotate(${{sRot}}deg)`;
      }}
    }}

    // Hand-drawn Red Ink Arrow
    if (r.arrowPath && r.arrowHead) {{
      const drawStart = (sc.arrow_geom && sc.arrow_geom.draw_at_sec) ?? (sc.start_sec + 0.7);
      const drawDur = (sc.arrow_geom && sc.arrow_geom.draw_dur_sec) ?? 0.65;
      const ap = easeOutCubic(clamp((t - drawStart) / drawDur, 0, 1));
      r.arrowPath.style.strokeDashoffset = String((r.arrowLen * (1 - ap)).toFixed(2));
      r.arrowHead.style.opacity = ap > 0.85 ? String(clamp((ap - 0.85) / 0.15, 0, 1)) : '0';
    }}

    // Hand-drawn Red Ink Circle
    if (r.circlePath) {{
      const cStart = (sc.circle_geom && sc.circle_geom.draw_at_sec) ?? (sc.start_sec + 1.0);
      const cDur = (sc.circle_geom && sc.circle_geom.draw_dur_sec) ?? 0.7;
      const cp = easeOutCubic(clamp((t - cStart) / cDur, 0, 1));
      r.circlePath.style.strokeDashoffset = String((r.circleLen * (1 - cp)).toFixed(2));
    }}

    // Active subtitle
    if (Array.isArray(sc.captions)) {{
      for (const cap of sc.captions) {{
        if (t >= cap.start_sec && t <= cap.end_sec) {{
          activeCaption = cap.text;
          captionT = t - cap.start_sec;
          break;
        }}
      }}
    }}
  }});

  // Update kinetic boxless subtitle
  if (activeCaption) {{
    const pop = easeOutBack(clamp(captionT / 0.18, 0, 1));
    subTextEl.innerHTML = formatCaption(activeCaption);
    subTextEl.style.opacity = String(clamp(captionT / 0.1, 0, 1));
    subTextEl.style.transform = `translateY(${{((1 - pop) * 14).toFixed(1)}}px) scale(${{(0.93 + 0.07 * pop).toFixed(3)}})`;
  }} else {{
    subTextEl.innerHTML = '';
    subTextEl.style.opacity = '0';
  }}

  // Paper-rip transitions (at scene cuts, plus energetic opening rip & final loop bridge rip)
  let ripOpacity = 0;
  let ripX = -1400;
  let ripRot = -6;
  const ripHalf = 0.24;

  // Opening quick reveal rip (0.0 .. 0.30s) so frame 0 has motion!
  if (t < 0.30) {{
    const rp = t / 0.30;
    ripOpacity = 1 - rp * 0.15;
    ripX = -180 + easeOutCubic(rp) * 1480;
    ripRot = -4 + rp * 8;
  }}

  for (const tr of transitions) {{
    const dt = t - tr;
    if (Math.abs(dt) <= ripHalf) {{
      const u = (dt + ripHalf) / (ripHalf * 2); // 0 -> 1
      ripOpacity = 1;
      ripX = -1320 + u * 2640;
      ripRot = -7 + u * 14;
      break;
    }}
  }}

  // Final loop bridge rip (last 0.28s)
  if (t > dur - 0.28) {{
    const u = (t - (dur - 0.28)) / 0.28;
    ripOpacity = clamp(u * 1.4, 0, 1);
    ripX = -1320 + easeOutCubic(u) * 1260;
    ripRot = -6 + u * 3;
  }}

  if (ripOpacity > 0.01) {{
    ripEl.style.opacity = String(ripOpacity.toFixed(3));
    ripEl.style.transform = `translateX(${{ripX.toFixed(1)}}px) rotate(${{ripRot.toFixed(2)}}deg)`;
  }} else {{
    ripEl.style.opacity = '0';
  }}

  // 35mm film grain update (changes every 2 frames for authentic cinema shimmer)
  drawGrain(Math.floor(frameIdx / 2));
}};

// Render frame 0 once fonts ready
window.renderAt(0);
</script>
</body>
</html>
"""


async def render_segment(
    browser,
    html_path: Path,
    seg_idx: int,
    start_frame: int,
    end_frame: int,
    fps: int,
    seg_mp4: Path,
) -> None:
    page = await browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
    await page.goto(html_path.as_uri(), wait_until="load")
    await page.evaluate("() => document.fonts.ready")
    # Small warm-up render
    await page.evaluate("() => window.renderAt(0)")

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "image2pipe",
        "-vcodec",
        "mjpeg",
        "-framerate",
        str(fps),
        "-i",
        "-",
        "-vf",
        "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-r",
        str(fps),
        "-an",
        str(seg_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    total = end_frame - start_frame
    t0 = time.time()
    for local_i, f in enumerate(range(start_frame, end_frame)):
        t = f / fps
        await page.evaluate(f"() => window.renderAt({t:.5f})")
        jpg = await page.screenshot(type="jpeg", quality=92, animations="disabled")
        proc.stdin.write(jpg)
        if local_i % 90 == 0 or local_i == total - 1:
            elapsed = time.time() - t0
            rate = (local_i + 1) / max(elapsed, 0.01)
            print(f"[render seg {seg_idx}] frame {local_i + 1}/{total} ({rate:.1f} fps)")

    proc.stdin.close()
    ret = proc.wait()
    await page.close()
    if ret != 0:
        raise RuntimeError(f"ffmpeg segment {seg_idx} failed with exit code {ret}")


async def render_video_async(html_path: Path, duration: float, fps: int, out_mp4: Path, workers: int = 4) -> None:
    from playwright.async_api import async_playwright

    total_frames = int(round(duration * fps))
    exe, channel = find_browser_executable()
    launch_kwargs: dict[str, Any] = {
        "headless": True,
        "args": [
            "--disable-gpu",
            "--disable-gpu-sandbox",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--font-render-hinting=none",
        ],
    }
    if exe:
        launch_kwargs["executable_path"] = exe
    elif channel:
        launch_kwargs["channel"] = channel

    with tempfile.TemporaryDirectory(prefix="collage_segs_") as tmpdir:
        tmp_path = Path(tmpdir)
        seg_files: list[Path] = []
        ranges: list[tuple[int, int]] = []
        chunk = math.ceil(total_frames / workers)
        for i in range(workers):
            s = i * chunk
            e = min(total_frames, (i + 1) * chunk)
            if s >= e:
                continue
            ranges.append((s, e))
            seg_files.append(tmp_path / f"seg_{i}.mp4")

        async with async_playwright() as p:
            browser = await p.chromium.launch(**launch_kwargs)
            await asyncio.gather(
                *[
                    render_segment(browser, html_path, i, s, e, fps, seg_files[i])
                    for i, (s, e) in enumerate(ranges)
                ]
            )
            await browser.close()

        concat_txt = tmp_path / "concat.txt"
        concat_txt.write_text(
            "\n".join(f"file '{sf.as_posix()}'" for sf in seg_files),
            encoding="utf-8",
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-c",
                "copy",
                str(out_mp4),
            ],
            check=True,
        )


def synth_bgm(duration: float, sr: int = 44100) -> np.ndarray:
    """Synthesize tense documentary newsroom BGM (stereo float32)."""
    n = int(round(duration * sr))
    t = np.arange(n, dtype=np.float32) / sr

    # Dark D-minor drone pad (D2, A2, F3 -> subtle chord movement)
    chord_freqs = np.array([73.42, 110.0, 146.83, 174.61], dtype=np.float32)
    pad = np.zeros(n, dtype=np.float32)
    for k, f in enumerate(chord_freqs):
        lfo = 0.72 + 0.28 * np.sin(2 * np.pi * (0.09 + 0.03 * k) * t + k)
        det = 1.0 + 0.002 * math.sin(k + 1)
        pad += (0.28 / (k * 0.4 + 1.0)) * lfo * (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * det * t))

    # Low-pass filter pad for warmth
    sos = signal.butter(3, 520, btype="low", fs=sr, output="sos")
    pad = signal.sosfilt(sos, pad).astype(np.float32)

    # Newsroom rhythmic bass pulse (116 BPM eighth-note drive)
    bpm = 116.0
    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0
    pulse = np.zeros(n, dtype=np.float32)
    step_idx = 0
    pos = 0.0
    while pos < duration:
        start_i = int(pos * sr)
        dur_i = min(int(0.22 * sr), n - start_i)
        if dur_i <= 0:
            break
        lt = np.arange(dur_i, dtype=np.float32) / sr
        accent = 1.0 if step_idx % 4 == 0 else (0.55 if step_idx % 2 == 0 else 0.28)
        # Switch root slightly every 16 steps for tension
        bar = (step_idx // 16) % 4
        root = [73.42, 73.42, 65.41, 69.30][bar]
        env = np.exp(-lt * 16.0)
        tone = np.sin(2 * np.pi * root * lt) + 0.35 * np.sin(2 * np.pi * root * 2 * lt)
        pulse[start_i : start_i + dur_i] += 0.42 * accent * env * tone
        step_idx += 1
        pos += step_sec

    # Subtle newsroom clock tick (gentle high percussive pulse)
    ticks = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(42)
    pos = 0.0
    tk_idx = 0
    while pos < duration:
        start_i = int(pos * sr)
        dur_i = min(int(0.032 * sr), n - start_i)
        if dur_i <= 0:
            break
        lt = np.arange(dur_i, dtype=np.float32) / sr
        noise = rng.standard_normal(dur_i).astype(np.float32)
        env = np.exp(-lt * 190.0)
        amp = 0.14 if tk_idx % 2 == 0 else 0.08
        ticks[start_i : start_i + dur_i] += amp * env * noise
        tk_idx += 1
        pos += beat_sec * 0.5
    sos_hi = signal.butter(3, [1800, 5600], btype="band", fs=sr, output="sos")
    ticks = signal.sosfilt(sos_hi, ticks).astype(np.float32)

    # Tension arc swell during Escalation (roughly 30%-65% of duration)
    swell = 0.8 + 0.35 * np.exp(-((t - duration * 0.50) / (duration * 0.22)) ** 2)

    # Combine mono + subtle stereo widening
    left = (pad * 0.46 + pulse * 0.52 + ticks * 0.34) * swell
    right = (pad * 0.44 + pulse * 0.50 + np.roll(ticks, int(0.011 * sr)) * 0.32) * swell

    # Smooth fade in (0.3s) and loop-friendly fade out (0.6s)
    fade_in = int(0.3 * sr)
    fade_out = int(0.6 * sr)
    left[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)
    right[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)
    left[-fade_out:] *= np.linspace(1, 0.15, fade_out, dtype=np.float32)
    right[-fade_out:] *= np.linspace(1, 0.15, fade_out, dtype=np.float32)

    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo))) + 1e-6
    return (stereo / peak * 0.65).astype(np.float32)


def synth_sfx_paper_rip(sr: int = 44100, seed: int = 10) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dur = 0.38
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    noise = rng.standard_normal(n).astype(np.float32)
    # Rapid tear modulation
    mod = (0.55 + 0.45 * np.sin(2 * np.pi * 42 * t)) * np.exp(-((t - 0.14) / 0.11) ** 2)
    sos = signal.butter(4, [900, 6200], btype="band", fs=sr, output="sos")
    rip = signal.sosfilt(sos, noise).astype(np.float32) * mod
    # Sharp crisp crack transient
    crack = rng.standard_normal(n).astype(np.float32) * np.exp(-((t - 0.09) / 0.018) ** 2) * 0.8
    out = rip + signal.sosfilt(sos, crack).astype(np.float32)
    peak = float(np.max(np.abs(out))) + 1e-6
    return (out / peak * 0.72).astype(np.float32)


def synth_sfx_stamp_thud(sr: int = 44100) -> np.ndarray:
    rng = np.random.default_rng(22)
    dur = 0.32
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    freq = 125.0 * np.exp(-t * 14.0) + 42.0
    phase = 2 * np.pi * np.cumsum(freq) / sr
    thump = np.sin(phase) * np.exp(-t * 18.0)
    slap = signal.sosfilt(
        signal.butter(3, [400, 3200], btype="band", fs=sr, output="sos"),
        rng.standard_normal(n).astype(np.float32),
    ) * np.exp(-t * 55.0) * 0.45
    out = thump + slap
    peak = float(np.max(np.abs(out))) + 1e-6
    return (out / peak * 0.88).astype(np.float32)


def synth_sfx_whoosh(sr: int = 44100) -> np.ndarray:
    rng = np.random.default_rng(33)
    dur = 0.42
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    noise = rng.standard_normal(n).astype(np.float32)
    env = np.sin(np.pi * t / dur) ** 1.6
    low = signal.sosfilt(signal.butter(3, [220, 950], btype="band", fs=sr, output="sos"), noise)
    mid = signal.sosfilt(signal.butter(3, [900, 3100], btype="band", fs=sr, output="sos"), noise)
    out = (low * (1 - t / dur) + mid * (t / dur)) * env
    peak = float(np.max(np.abs(out))) + 1e-6
    return (out / peak * 0.48).astype(np.float32)


def synth_sfx_ticks(count: int = 12, span_sec: float = 1.6, sr: int = 44100) -> np.ndarray:
    rng = np.random.default_rng(44)
    n = int((span_sec + 0.1) * sr)
    out = np.zeros(n, dtype=np.float32)
    for k in range(count):
        # Accelerating then settling spacing
        u = k / max(1, count - 1)
        at = (1 - (1 - u) ** 1.5) * span_sec
        si = int(at * sr)
        di = min(int(0.025 * sr), n - si)
        if di <= 0:
            continue
        lt = np.arange(di, dtype=np.float32) / sr
        f = 1100.0 + k * 60.0
        blip = np.sin(2 * np.pi * f * lt) * np.exp(-lt * 160.0)
        click = rng.standard_normal(di).astype(np.float32) * np.exp(-lt * 220.0) * 0.25
        out[si : si + di] += blip + click
    peak = float(np.max(np.abs(out))) + 1e-6
    return (out / peak * 0.26).astype(np.float32)


def place_mono(mix: np.ndarray, sfx: np.ndarray, at_sec: float, gain: float = 1.0, sr: int = 44100) -> None:
    si = max(0, int(round(at_sec * sr)))
    if si >= mix.shape[0]:
        return
    ei = min(mix.shape[0], si + len(sfx))
    seg = sfx[: ei - si] * gain
    mix[si:ei, 0] += seg
    mix[si:ei, 1] += seg


def decode_audio_to_stereo_f32(audio_path: Path, sr: int = 44100) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_wav = Path(tf.name)
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(audio_path),
                "-ac",
                "2",
                "-ar",
                str(sr),
                "-c:a",
                "pcm_f32le",
                str(tmp_wav),
            ],
            check=True,
        )
        got_sr, data = wavfile.read(str(tmp_wav))
        assert got_sr == sr
        if data.ndim == 1:
            data = np.stack([data, data], axis=1)
        return data.astype(np.float32)
    finally:
        tmp_wav.unlink(missing_ok=True)


def build_audio_master(spec: dict[str, Any], spec_dir: Path, out_wav: Path) -> dict[str, Any]:
    sr = 44100
    duration = float(spec["project"]["duration_sec"])
    n = int(round(duration * sr))

    vo_file = spec.get("voiceover", {}).get("audio_file")
    if not vo_file:
        raise ValueError("spec.voiceover.audio_file must be set before building video.")
    vo_path = resolve_asset_path(vo_file, spec_dir)
    vo_raw = decode_audio_to_stereo_f32(vo_path, sr=sr)

    vo_track = np.zeros((n, 2), dtype=np.float32)
    copy_n = min(n, vo_raw.shape[0])
    # Tiny 0.12s lead-in so first frame rip sits cleanly right before first syllable
    lead_i = min(int(0.12 * sr), max(0, n - copy_n))
    vo_track[lead_i : lead_i + copy_n] = vo_raw[:copy_n]

    # Auto-ducking envelope from VO RMS (smooth 120ms window)
    vo_mono = np.mean(np.abs(vo_track), axis=1)
    win = int(0.12 * sr)
    kernel = np.ones(win, dtype=np.float32) / win
    env = np.convolve(vo_mono, kernel, mode="same")
    # Threshold speech presence
    speech_active = np.clip((env - 0.012) / 0.045, 0.0, 1.0)
    # Smooth release so BGM doesn't pump
    sos_env = signal.butter(2, 4.0, btype="low", fs=sr, output="sos")
    speech_smooth = np.clip(signal.sosfiltfilt(sos_env, speech_active), 0.0, 1.0)

    bgm_cfg = spec.get("audio", {}).get("bgm", {})
    base_gain = 10.0 ** (float(bgm_cfg.get("base_gain_db", -18.0)) / 20.0)
    duck_gain = 10.0 ** (float(bgm_cfg.get("ducked_gain_db", -26.0)) / 20.0)
    duck_curve = base_gain + (duck_gain - base_gain) * speech_smooth

    bgm = synth_bgm(duration, sr=sr)
    bgm_ducked = bgm * duck_curve[:, None]

    # SFX timeline
    sfx_track = np.zeros((n, 2), dtype=np.float32)
    rip_sfx = synth_sfx_paper_rip(sr=sr, seed=11)
    rip_sfx_alt = synth_sfx_paper_rip(sr=sr, seed=29)
    stamp_sfx = synth_sfx_stamp_thud(sr=sr)
    whoosh_sfx = synth_sfx_whoosh(sr=sr)

    # Opening rip for energetic 0:00 hook
    place_mono(sfx_track, rip_sfx, 0.02, gain=0.34, sr=sr)

    for idx, sc in enumerate(spec["scenes"]):
        if idx > 0:
            place_mono(sfx_track, rip_sfx if idx % 2 == 1 else rip_sfx_alt, max(0.0, sc["start_sec"] - 0.10), gain=0.32, sr=sr)
        if sc.get("collage_layers", {}).get("red_stamp", {}).get("enabled"):
            at = float(sc["collage_layers"]["red_stamp"].get("at_sec", sc["start_sec"] + 0.4))
            place_mono(sfx_track, stamp_sfx, at, gain=0.42, sr=sr)
        if sc.get("stat_counter", {}) and sc["stat_counter"].get("enabled"):
            st = sc["stat_counter"]
            tks = synth_sfx_ticks(count=12, span_sec=float(st.get("duration_sec", 1.6)), sr=sr)
            place_mono(sfx_track, tks, float(st["start_sec"]), gain=0.36, sr=sr)
        if sc.get("receipt", {}) and sc["receipt"].get("enabled"):
            rc = sc["receipt"]
            place_mono(sfx_track, whoosh_sfx, float(rc["show_at_sec"]) - 0.08, gain=0.30, sr=sr)
        if "whoosh" in (sc.get("sfx") or []) and not (sc.get("receipt") and sc["receipt"].get("enabled")):
            place_mono(sfx_track, whoosh_sfx, sc["start_sec"] + 0.8, gain=0.22, sr=sr)

    # Final loop rip cue
    place_mono(sfx_track, rip_sfx_alt, max(0.0, duration - 0.30), gain=0.24, sr=sr)

    mix_raw = vo_track * 1.0 + bgm_ducked + sfx_track
    # Soft limiter before loudnorm to protect peaks
    peak = float(np.max(np.abs(mix_raw))) + 1e-6
    if peak > 0.98:
        mix_raw = mix_raw / peak * 0.95

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        raw_wav = Path(tf.name)
    try:
        wavfile.write(str(raw_wav), sr, (mix_raw * 32767.0).astype(np.int16))

        target_i = float(spec.get("audio", {}).get("target_lufs", -14.0))
        # Leave 0.5 dB headroom below spec true peak so AAC encode stays strictly <= -1.0 dBTP
        target_tp = min(-1.5, float(spec.get("audio", {}).get("true_peak_dbtp", -1.0)) - 0.5)
        target_lra = float(spec.get("audio", {}).get("lra", 11.0))

        # Pass 1: measure
        p1 = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(raw_wav),
                "-af",
                f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        m = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", p1.stderr)
        if not m:
            raise RuntimeError("Could not parse loudnorm pass-1 JSON from ffmpeg stderr.")
        stats = json.loads(m.group(0))
        print(
            f"[audio] Pass 1 measured: I={stats['input_i']} LUFS, TP={stats['input_tp']} dBTP, LRA={stats['input_lra']}"
        )

        # Pass 2: exact linear loudnorm
        af_pass2 = (
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true:print_format=summary"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(raw_wav),
                "-af",
                af_pass2,
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(out_wav),
            ],
            check=True,
        )
        return stats
    finally:
        raw_wav.unlink(missing_ok=True)


def make_contact_sheet(video_mp4: Path, sample_secs: list[float], out_jpg: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="cs_frames_") as tmpdir:
        tmp = Path(tmpdir)
        frame_paths = []
        for idx, sec in enumerate(sample_secs[:6]):
            fp = tmp / f"f_{idx}.png"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-ss",
                    f"{sec:.3f}",
                    "-i",
                    str(video_mp4),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=540:960",
                    str(fp),
                ],
                check=True,
            )
            frame_paths.append(fp)

        # Build 3x2 grid using xstack/tile
        inputs = []
        for fp in frame_paths:
            inputs.extend(["-i", str(fp)])
        filter_str = (
            "[0:v][1:v][2:v]hstack=inputs=3[top];"
            "[3:v][4:v][5:v]hstack=inputs=3[bot];"
            "[top][bot]vstack=inputs=2[out]"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                *inputs,
                "-filter_complex",
                filter_str,
                "-map",
                "[out]",
                "-q:v",
                "2",
                str(out_jpg),
            ],
            check=True,
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build 9:16 2.5D Torn-Paper Collage News Video.")
    parser.add_argument("spec", type=Path, help="Path to episode spec.json")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for clip.mp4 and contact-sheet.jpg")
    parser.add_argument("--workers", type=int, default=4, help="Parallel Playwright render pages (default: 4)")
    args = parser.parse_args()

    spec_path = args.spec.resolve()
    spec_dir = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    duration = float(spec["project"]["duration_sec"])
    fps = int(spec["video"]["fps"])

    t_start = time.time()
    print(f"[build] Project: {spec['project']['title']} ({duration:.2f}s @ {fps}fps)")

    with tempfile.TemporaryDirectory(prefix="collage_build_") as tmpdir:
        tmp = Path(tmpdir)
        html_path = tmp / "index.html"
        silent_mp4 = tmp / "video_silent.mp4"
        master_wav = tmp / "audio_master.wav"

        print("[build] Building 2.5D Collage HTML bundle...")
        html_path.write_text(build_html(spec, spec_dir), encoding="utf-8")

        print(f"[build] Rendering {int(round(duration * fps))} frames using {args.workers} parallel workers...")
        asyncio.run(render_video_async(html_path, duration, fps, silent_mp4, workers=args.workers))

        print("[build] Synthesizing BGM/SFX, ducking under VO, and mastering to -14 LUFS...")
        build_audio_master(spec, spec_dir, master_wav)

        clip_mp4 = out_dir / spec.get("qa", {}).get("output_video", "clip.mp4")
        print(f"[build] Muxing final MP4 -> {clip_mp4}")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(silent_mp4),
                "-i",
                str(master_wav),
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                "-movflags",
                "+faststart",
                "-shortest",
                str(clip_mp4),
            ],
            check=True,
        )

    cs_cfg = spec.get("qa", {}).get("contact_sheet", {})
    if cs_cfg.get("enabled", True):
        sample_secs = cs_cfg.get("sample_sec") or [
            duration * 0.04,
            duration * 0.20,
            duration * 0.40,
            duration * 0.56,
            duration * 0.78,
            duration * 0.94,
        ]
        cs_jpg = out_dir / cs_cfg.get("output_file", "contact-sheet.jpg")
        print(f"[build] Generating contact sheet -> {cs_jpg}")
        make_contact_sheet(clip_mp4, [float(s) for s in sample_secs], cs_jpg)

    print(f"[build] DONE in {time.time() - t_start:.1f}s -> {clip_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

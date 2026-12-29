#!/usr/bin/env python3
"""Environment & asset self-test for the shot-news-video skill.

Never prints secret values from .env.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = SKILL_DIR.parent.parent.parent
FONTS_DIR = SKILL_DIR / "assets" / "fonts"
WATERMARK_PATH = SKILL_DIR / "assets" / "logo-watermark.png"
REQUIRED_FONTS = [
    "Kanit-Medium.ttf",
    "Kanit-SemiBold.ttf",
    "Kanit-Bold.ttf",
    "Kanit-ExtraBold.ttf",
]
REQUIRED_ENV_KEYS = [
    "ELEVENLABS_API_KEY",
    "ELEVENLABS_VOICE_ID",
    "ELEVENLABS_MODEL_ID",
    "ELEVENLABS_LANGUAGE_CODE",
]


def find_browser_executable() -> tuple[str | None, str | None]:
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        pw_root = Path(local_app) / "ms-playwright"
        if pw_root.exists():
            for candidate in sorted(pw_root.glob("chromium_headless_shell-*/*/chrome-headless-shell.exe"), reverse=True):
                if candidate.is_file():
                    return str(candidate), None
            for candidate in sorted(pw_root.glob("chromium_headless_shell-*/*/*headless_shell*.exe"), reverse=True):
                if candidate.is_file():
                    return str(candidate), None
            for candidate in sorted(pw_root.glob("chromium-*/*/chrome.exe"), reverse=True):
                if candidate.is_file():
                    return str(candidate), None
    for chrome_path in [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(local_app, r"Google\Chrome\Application\chrome.exe") if local_app else "",
    ]:
        if chrome_path and Path(chrome_path).is_file():
            return chrome_path, None
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if Path(edge_path).is_file():
        return None, "msedge"
    return None, None


def main() -> int:
    ok = True
    print("=== shot-news-video selftest ===")

    # 1. Python modules
    print(f"[python] {sys.version.split()[0]}")
    for mod in ["playwright", "numpy", "scipy", "PIL", "requests"]:
        try:
            __import__(mod)
            print(f"  [PASS] module: {mod}")
        except Exception as exc:
            print(f"  [FAIL] module: {mod} ({exc})")
            ok = False

    # 2. ffmpeg / ffprobe
    for bin_name in ["ffmpeg", "ffprobe"]:
        path = shutil.which(bin_name)
        if path:
            proc = subprocess.run([bin_name, "-version"], capture_output=True, text=True)
            first = proc.stdout.splitlines()[0] if proc.stdout else path
            print(f"  [PASS] {bin_name}: {first}")
        else:
            print(f"  [FAIL] {bin_name}: not found on PATH")
            ok = False

    # 3. Fonts
    for font_name in REQUIRED_FONTS:
        fpath = FONTS_DIR / font_name
        if fpath.is_file() and fpath.stat().st_size > 50_000:
            print(f"  [PASS] font: {font_name} ({fpath.stat().st_size:,} bytes)")
        else:
            print(f"  [FAIL] font missing or too small: {fpath}")
            ok = False

    # 4. Watermark logo
    if WATERMARK_PATH.is_file():
        try:
            from PIL import Image
            with Image.open(WATERMARK_PATH) as im:
                if im.mode == "RGBA" and im.width > 100 and im.height > 100:
                    print(f"  [PASS] watermark: {WATERMARK_PATH.name} ({im.width}x{im.height}, {im.mode})")
                else:
                    print(f"  [FAIL] watermark invalid mode/size: {im.size}, {im.mode}")
                    ok = False
        except Exception as exc:
            print(f"  [FAIL] watermark unreadable: {exc}")
            ok = False
    else:
        print(f"  [FAIL] watermark missing: {WATERMARK_PATH}")
        ok = False

    # 5. .env keys (NEVER print values!)
    env_candidates = [Path.cwd() / ".env", WORKSPACE_ROOT / ".env"]
    env_path = next((p for p in env_candidates if p.is_file()), env_candidates[0])
    if env_path.is_file():
        found: set[str] = set()
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            if v.strip():
                found.add(k.strip())
        for key in REQUIRED_ENV_KEYS:
            state = "SET" if key in found else "MISSING"
            tag = "PASS" if state == "SET" else "FAIL"
            print(f"  [{tag}] .env {key}: {state}")
            if state != "SET":
                ok = False
    else:
        print(f"  [FAIL] .env missing at {env_path}")
        ok = False

    # 6. Headless browser launch + screenshot test
    exe, channel = find_browser_executable()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            kwargs = {
                "headless": True,
                "args": ["--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage"],
            }
            if exe:
                kwargs["executable_path"] = exe
                desc = f"executable={exe}"
            elif channel:
                kwargs["channel"] = channel
                desc = f"channel={channel}"
            else:
                desc = "default playwright chromium"
            browser = p.chromium.launch(**kwargs)
            page = browser.new_page(viewport={"width": 320, "height": 240})
            page.set_content("<html><body style='margin:0;background:#1a1a1a;color:#fff;font:20px sans-serif'>ทดสอบ</body></html>")
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                tmp_png = Path(tf.name)
            page.screenshot(path=str(tmp_png))
            size = tmp_png.stat().st_size
            tmp_png.unlink(missing_ok=True)
            browser.close()
            if size > 500:
                print(f"  [PASS] playwright browser ({desc}, test png={size:,} bytes)")
            else:
                print(f"  [FAIL] playwright screenshot unexpectedly small ({size} bytes)")
                ok = False
    except Exception as exc:
        print(f"  [FAIL] playwright browser launch failed: {exc}")
        ok = False

    print("=== RESULT:", "PASS ===" if ok else "FAIL ===")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

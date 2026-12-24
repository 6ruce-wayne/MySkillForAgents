#!/usr/bin/env python3
"""Optional SAP Business ByDesign browser session helper.

Uses Playwright connected to a dedicated Chromium/Edge instance over CDP.
Credentials are read from the workspace .env inside this helper and are never
printed. The script only opens the tenant, logs in when needed, captures a
screenshot/text snapshot, and prints a sanitized JSON summary.

Requirements: Python Playwright, installed Edge or Chrome (Windows default paths).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key.strip()] = value
    return values


def find_browser() -> str:
    candidates = [
        Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'),
        Path(r'C:\Program Files\Microsoft\Edge\Application\msedge.exe'),
        Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe'),
        Path(r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe'),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    raise RuntimeError('No Edge/Chrome executable found in standard Windows paths')


def cdp_available(port: int) -> bool:
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/json/version', timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def start_browser(port: int, profile_dir: Path) -> None:
    profile_dir.mkdir(parents=True, exist_ok=True)
    exe = find_browser()
    subprocess.Popen(
        [
            exe,
            f'--remote-debugging-port={port}',
            f'--user-data-dir={profile_dir}',
            '--no-first-run',
            '--no-default-browser-check',
            '--start-maximized',
            'about:blank',
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if cdp_available(port):
            return
        time.sleep(0.5)
    raise RuntimeError(f'Browser CDP port {port} did not become available')


def body_text(page) -> str:
    try:
        return re.sub(r'\s+', ' ', page.locator('body').inner_text(timeout=5000)).strip()
    except Exception:
        return ''


def login_if_needed(page, env: dict[str, str]) -> dict:
    info: dict = {'login_submitted': False}
    text = body_text(page).casefold()
    if 'user id' in text and 'password' in text and 'log on' in text:
        inputs = page.locator('input')
        if inputs.count() < 2:
            raise RuntimeError(f'login_inputs_not_found:{inputs.count()}')
        inputs.nth(0).fill(env['SAP_BYDESIGN_USERNAME'])
        inputs.nth(1).fill(env['SAP_BYDESIGN_PASSWORD'])
        button = page.get_by_role('button', name=re.compile(r'log\s*on', re.I))
        if button.count():
            try:
                button.first.click(timeout=10000)
            except Exception:
                inputs.nth(1).press('Enter')
        else:
            inputs.nth(1).press('Enter')
        info['login_submitted'] = True
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            page.wait_for_timeout(1000)
            lower = body_text(page).casefold()
            if any(marker in lower for marker in (
                'invalid', 'locked', 'password has expired', 'change password',
                'captcha', 'verification', 'password must be changed',
            )):
                info['login_error'] = body_text(page)[:400]
                break
            if 'user id:' not in lower and 'log on' not in lower:
                break
        page.wait_for_load_state('networkidle', timeout=30000)
    return info


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env', default='.env')
    parser.add_argument('--url', help='Target tenant URL; defaults to SAP_BYDESIGN_URL from .env')
    parser.add_argument('--out', required=True, help='Output directory for screenshot and page text')
    parser.add_argument('--port', type=int, default=9333, help='CDP port for dedicated browser')
    parser.add_argument('--profile-dir', default='.tmp/sap-browser-profile')
    parser.add_argument('--no-start', action='store_true', help='Connect to an already-running CDP browser')
    args = parser.parse_args()

    env = read_env(Path(args.env))
    for key in ('SAP_BYDESIGN_USERNAME', 'SAP_BYDESIGN_PASSWORD'):
        if not env.get(key):
            print(json.dumps({'ok': False, 'error': f'Missing .env key: {key}'}), file=sys.stderr)
            return 2
    url = args.url or env.get('SAP_BYDESIGN_URL')
    if not url:
        print(json.dumps({'ok': False, 'error': 'Missing --url and SAP_BYDESIGN_URL'}), file=sys.stderr)
        return 2
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not args.no_start and not cdp_available(args.port):
        start_browser(args.port, Path(args.profile_dir))

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(f'http://127.0.0.1:{args.port}')
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        pages = [pg for pg in context.pages if pg.url and not pg.is_closed()]
        page = pages[0] if pages else context.new_page()
        page.goto(url, wait_until='domcontentloaded', timeout=90000)
        info = login_if_needed(page, env)
        page.wait_for_timeout(8000)
        png = out_dir / 'sap-login.png'
        txt = out_dir / 'sap-page.txt'
        page.screenshot(path=str(png), full_page=True)
        content = body_text(page)
        txt.write_text(content, encoding='utf-8')
        info.update({
            'ok': not bool(info.get('login_error')),
            'url': page.url,
            'title': page.title(),
            'tenant': url,
            'username': env['SAP_BYDESIGN_USERNAME'],
            'screenshot': str(png.resolve()),
            'text_file': str(txt.resolve()),
            'text_preview': content[:1000],
        })
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0 if info['ok'] else 2


if __name__ == '__main__':
    raise SystemExit(main())

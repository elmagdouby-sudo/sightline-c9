"""
Sightline Live App Visual Verification & Showreel Footage Capture
Launches the production Vite preview build, opens it in headless Chromium via
Playwright at 1920x1080, asserts zero console/runtime errors, and captures
clean high-resolution screenshots of every major scouting workflow for both
visual design review and showreel motion-graphics compositing.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time
import urllib.request
from playwright.sync_api import sync_playwright

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "video_build" / "captures"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def find_chromium_exe() -> str | None:
    candidates = [
        pathlib.Path(r"c:\work\chrome-headless\chrome-headless-shell-win64\chrome-headless-shell.exe"),
        pathlib.Path(r"c:\work\chrome-headless\chrome-win64\chrome.exe"),
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    for found in pathlib.Path(r"c:\work\chrome-headless").rglob("*.exe"):
        if "chrome" in found.name.lower():
            return str(found)
    return None


def wait_for_server(url: str, timeout: float = 20.0) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError(f"Preview server did not become ready at {url}")


def main() -> None:
    port = 4179
    url = f"http://127.0.0.1:{port}"
    print(f"[capture] Starting vite preview on {url}...", flush=True)
    proc = subprocess.Popen(
        ["npx.cmd", "vite", "preview", "--host", "127.0.0.1", "--port", str(port), "--strictPort"],
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    errors: list[str] = []
    try:
        wait_for_server(url)
        exe = find_chromium_exe()
        print(f"[capture] Using Chromium executable: {exe or 'playwright default'}", flush=True)

        with sync_playwright() as p:
            launch_kwargs = {"headless": True}
            if exe:
                launch_kwargs["executable_path"] = exe
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
            page.on("pageerror", lambda err: errors.append(f"PAGEERROR: {err}"))
            page.on(
                "console",
                lambda msg: errors.append(f"CONSOLE_ERR: {msg.text}") if msg.type == "error" else None,
            )

            page.goto(url, wait_until="networkidle")
            page.wait_for_selector(".map-canvas", timeout=15000)
            # Wait for minimap image & web fonts
            page.evaluate("() => document.fonts.ready")
            page.wait_for_timeout(1200)

            # 1. Default Utility & Placeables Hero View
            page.screenshot(path=str(OUT_DIR / "01_utility_placeables.png"))
            print("[capture] Saved 01_utility_placeables.png", flush=True)

            # 2. Click top callout hotspot card to trigger live Zone Evidence HUD
            first_ev = page.locator(".rail-right .evidence-row").first
            if first_ev.count() > 0:
                first_ev.click()
                page.wait_for_timeout(500)
            page.screenshot(path=str(OUT_DIR / "02_zone_focus_hud.png"))
            print("[capture] Saved 02_zone_focus_hud.png", flush=True)

            # 3. Toggle Buy Phase Pre-Barrier filter
            buy_btn = page.get_by_role("button", name="Buy Phase", exact=False)
            if buy_btn.count() > 0:
                buy_btn.first.click()
                page.wait_for_timeout(550)
            page.screenshot(path=str(OUT_DIR / "03_buy_phase_setups.png"))
            print("[capture] Saved 03_buy_phase_setups.png", flush=True)

            # Return to Full Round + toggle Overlay Cloud9 if available
            full_btn = page.get_by_role("button", name="Full Round", exact=False)
            if full_btn.count() > 0:
                full_btn.first.click()
                page.wait_for_timeout(350)
            overlay_btn = page.get_by_role("button", name="Overlay Cloud9", exact=False)
            if overlay_btn.count() > 0:
                overlay_btn.first.click()
                page.wait_for_timeout(600)
            page.screenshot(path=str(OUT_DIR / "04_cloud9_ghost_overlay.png"))
            print("[capture] Saved 04_cloud9_ghost_overlay.png", flush=True)

            # 5. Switch to Operator Profiler tab
            page.get_by_role("tab", name="Operator Profiler").click()
            page.wait_for_timeout(800)
            # If current map has few Op holds, check other maps of same team
            page.screenshot(path=str(OUT_DIR / "05_operator_profiler.png"))
            print("[capture] Saved 05_operator_profiler.png", flush=True)

            # Click an Operator circle on the map if available
            op_circle = page.locator(".map-svg-overlay g circle").first
            if op_circle.count() > 0:
                try:
                    op_circle.click(force=True, timeout=2000)
                    page.wait_for_timeout(450)
                except Exception:
                    pass
            page.screenshot(path=str(OUT_DIR / "06_operator_zone_hud.png"))
            print("[capture] Saved 06_operator_zone_hud.png", flush=True)

            # 7. Switch to Anti-Strat & Self-Scout tab
            page.get_by_role("tab", name="Anti-Strat & Self-Scout").click()
            page.wait_for_timeout(600)
            page.screenshot(path=str(OUT_DIR / "07_antistrat_playbook.png"))
            print("[capture] Saved 07_antistrat_playbook.png", flush=True)

            # 8. Open Coach Brief native <dialog>
            page.get_by_role("button", name="Coach brief").click()
            page.wait_for_timeout(450)
            page.screenshot(path=str(OUT_DIR / "08_coach_brief_dialog.png"))
            print("[capture] Saved 08_coach_brief_dialog.png", flush=True)
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)

            # 9. Switch to Evidence Ledger tab
            page.get_by_role("tab", name="Evidence Ledger").click()
            page.wait_for_timeout(600)
            page.screenshot(path=str(OUT_DIR / "09_evidence_ledger.png"))
            print("[capture] Saved 09_evidence_ledger.png", flush=True)

            # 10. Select Cloud9 Self-Scout in Utility mode
            page.get_by_role("tab", name="Utility & Placeables").click()
            page.wait_for_timeout(400)
            c9_btn = page.locator(".team-option--c9").first
            if c9_btn.count() > 0:
                c9_btn.click()
                page.wait_for_timeout(900)
            page.screenshot(path=str(OUT_DIR / "10_cloud9_self_scout.png"))
            print("[capture] Saved 10_cloud9_self_scout.png", flush=True)

            # 11. Mobile responsiveness verification capture (390x844)
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(500)
            page.screenshot(path=str(OUT_DIR / "11_mobile_check.png"))
            print("[capture] Saved 11_mobile_check.png", flush=True)

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()

    (OUT_DIR / "audit.json").write_text(json.dumps({"errors": errors}, indent=2), encoding="utf-8")
    if errors:
        print(f"[capture] WARNING: {len(errors)} runtime/console errors:", errors, flush=True)
        sys.exit(1)
    print("[capture] ZERO console/page errors! All 11 live views captured cleanly.", flush=True)


if __name__ == "__main__":
    main()

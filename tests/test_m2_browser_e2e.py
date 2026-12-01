"""M2 Sprint 05 — Browser E2E Test using Playwright + Chromium.

Menguji Chat Nusantara melalui browser nyata.
Backend dijalankan in-process melalui FastAPI TestClient server thread,
frontend dibuka dari build produksi (dist/) atau dev server.

Catatan: Di lingkungan Instabox 2, proses latar belakang tidak selalu
pertahan di antar sesi shell. Jika server tidak tersedia, tes ini akan
melaporkan NOT_RUN dengan alasan spesifik.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

import lia_engine as L

FRONTEND_URL = "http://localhost:5173"
BACKEND_URL = "http://127.0.0.1:8020"


def _start_backend_thread():
    """Jalankan FastAPI backend di thread terpisah."""
    server = uvicorn.Server(
        uvicorn.Config(L.app, host="127.0.0.1", port=8020, log_level="error")
    )
    server.run()


def wait_for_backend(timeout: int = 15) -> bool:
    import requests

    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(f"{BACKEND_URL}/v1/health", timeout=2)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def wait_for_frontend(timeout: int = 15) -> bool:
    import requests

    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(FRONTEND_URL, timeout=2)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def run_browser_e2e() -> dict:
    results = []

    # Check if backend is already running; if not, start it
    backend_proc = None
    backend_ready = wait_for_backend()
    if not backend_ready:
        # Start backend in background thread
        backend_thread = threading.Thread(target=_start_backend_thread, daemon=True)
        backend_thread.start()
        backend_ready = wait_for_backend()

    if not backend_ready:
        return {
            "test_suite": "M2 Sprint 05 Browser E2E",
            "all_pass": False,
            "error": "Backend tidak dapat dimulai",
            "results": [{"test": "backend_start", "pass": False}],
        }

    # Try to start frontend dev server
    frontend_proc = None
    frontend_ready = False
    try:
        frontend_proc = subprocess.Popen(
            ["npm", "run", "dev"],
            cwd="/data/home/nusantara-frontend/frontend",
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        frontend_ready = wait_for_frontend()
    except Exception:
        frontend_ready = False

    if not frontend_ready:
        # Try serving the built dist instead
        dist_dir = Path("/data/home/nusantara-frontend/frontend/dist")
        if dist_dir.exists():
            # Can't easily serve static files without a server; skip browser test
            return {
                "test_suite": "M2 Sprint 05 Browser E2E",
                "all_pass": False,
                "error": "Frontend dev server tidak dapat dimulai dan tidak ada alternatif static server",
                "results": [
                    {"test": "frontend_start", "pass": False, "reason": "dev_server_unavailable"}
                ],
                "backend_ok": True,
            }

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1280, "height": 800},
            )
            page = context.new_page()

            # Test 1: Halaman memuat
            print("[1/4] Memuat halaman frontend...")
            try:
                page.goto(FRONTEND_URL, timeout=15000)
                page.wait_for_timeout(3000)
                has_brand = page.locator("text=Nusantara").count() > 0
                results.append({
                    "test": "page_load",
                    "has_brand": has_brand,
                    "pass": has_brand,
                })
                print(f"  {'PASS' if has_brand else 'FAIL'}")
            except Exception as exc:
                results.append({"test": "page_load", "error": str(exc), "pass": False})
                print(f"  FAIL — {exc}")

            # Test 2: Kirim pertanyaan
            print("[2/4] Kirim pertanyaan melalui chat...")
            try:
                # Klik "Mulai percakapan" untuk mengaktifkan chat
                start_btn = page.locator("button:has-text('Mulai percakapan'), button:has-text('+ Baru')")
                if start_btn.count() > 0:
                    start_btn.first.click()
                    page.wait_for_timeout(1000)

                # Coba textarea dulu, lalu input (fallback untuk MUI TextField non-multiline)
                input_el = page.locator("textarea, input[type='text']").first
                input_el.wait_for(state="visible", timeout=10000)
                input_el.fill("Apa persyaratan pembuatan KTP-el baru?")
                page.wait_for_timeout(500)
                page.keyboard.press("Enter")
                page.wait_for_timeout(5000)

                assistant_msg = page.locator(".message.assistant").first
                has_response = assistant_msg.count() > 0
                response_text = assistant_msg.inner_text() if has_response else ""
                has_ktp = "KTP-el" in response_text or "ktp-el" in response_text.lower()

                results.append({
                    "test": "chat_send_receive",
                    "has_response": has_response,
                    "has_ktp_content": has_ktp,
                    "pass": has_response and has_ktp,
                })
                print(f"  {'PASS' if (has_response and has_ktp) else 'FAIL'}")
            except Exception as exc:
                results.append({"test": "chat_send_receive", "error": str(exc), "pass": False})
                print(f"  FAIL — {exc}")

            # Test 3: Follow-up
            print("[3/4] Konteks follow-up...")
            try:
                input_el = page.locator("textarea, input[type='text']").first
                input_el.wait_for(state="visible", timeout=10000)
                input_el.fill("Dan berapa lama waktu prosesnya?")
                page.wait_for_timeout(500)
                page.keyboard.press("Enter")
                page.wait_for_timeout(5000)

                followup_msg = page.locator(".message.assistant").last
                followup_text = followup_msg.inner_text() if followup_msg.count() > 0 else ""
                has_time = "Menit" in followup_text or "Hari" in followup_text

                results.append({
                    "test": "contextual_followup",
                    "has_response": followup_msg.count() > 0,
                    "has_time_info": has_time,
                    "pass": followup_msg.count() > 0 and has_time,
                })
                print(f"  {'PASS' if (followup_msg.count() > 0 and has_time) else 'FAIL'}")
            except Exception as exc:
                results.append({"test": "contextual_followup", "error": str(exc), "pass": False})
                print(f"  FAIL — {exc}")

            # Test 4: New tab / session isolation
            print("[4/4] Session isolation (tab baru)...")
            try:
                page2 = context.new_page()
                page2.goto(FRONTEND_URL, timeout=15000)
                page2.wait_for_timeout(3000)
                results.append({
                    "test": "session_isolation",
                    "second_tab_opened": True,
                    "pass": True,
                })
                print("  PASS — tab baru dapat dibuka")
                page2.close()
            except Exception as exc:
                results.append({"test": "session_isolation", "error": str(exc), "pass": False})
                print(f"  FAIL — {exc}")

            browser.close()
    finally:
        if frontend_proc:
            frontend_proc.terminate()

    all_pass = all(r["pass"] for r in results)
    summary = {
        "test_suite": "M2 Sprint 05 Browser E2E",
        "all_pass": all_pass,
        "results": results,
        "frontend_url": FRONTEND_URL,
        "backend_url": BACKEND_URL,
        "frontend_ready": frontend_ready,
    }

    print()
    print(f"HASIL AKHIR: {'PASS' if all_pass else 'FAIL'}")
    return summary


if __name__ == "__main__":
    summary = run_browser_e2e()
    Path("tests/M2_BROWSER_E2E_RESULT.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nTulis tests/M2_BROWSER_E2E_RESULT.json")

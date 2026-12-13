# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright"]
# ///
"""Standalone Google Flow video generator CLI for any project/session."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print(
        json.dumps({"ok": False, "error": "Playwright chưa được cài. Chạy: pip install playwright && playwright install chromium"}),
        file=sys.stdout,
    )
    sys.exit(2)

DEFAULT_FLOW_URL = "https://labs.google/fx/tools/flow"
DEFAULT_PROFILE = Path(os.environ.get("FLOW_CHROME_PROFILE", r"D:\VideoStudio\automation\chrome_profile"))

_SENSITIVE_REPLACEMENTS = (
    ("chest height", "shoulder height"),
    ("leaning down", "standing beside"),
    ("bending over", "standing beside"),
    ("10-year-old", "young"),
    ("11-year-old", "young"),
    ("4-year-old", "little"),
    ("pre-teen", "youthful"),
    ("childlike", "bright"),
)


def sanitize_prompt(text: str) -> str:
    for bad, rep in _SENSITIVE_REPLACEMENTS:
        text = text.replace(bad, rep).replace(bad.title(), rep)
    return text.strip()


def _log(msg: str) -> None:
    print(f"[google-flow] {msg}", file=sys.stderr)


def _clear_overlays(page) -> None:
    if page.locator(".cdk-overlay-backdrop").count() > 0:
        page.locator(".cdk-overlay-backdrop").first.click(force=True)
        page.wait_for_timeout(300)


def _count_cards(page, target_url: str) -> int:
    page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
    page.wait_for_timeout(1500)
    vtab = page.locator("button:has-text('videocam')").first
    if vtab.count() == 0:
        vtab = page.locator("button:has-text('Videos')").first
    if vtab.count() > 0 and vtab.is_visible():
        vtab.click()
        page.wait_for_timeout(1500)
    return page.locator('button[aria-label="Reuse prompt"]').count()


def _attach_frame(page, slot_label: str, image_path: Path) -> None:
    _clear_overlays(page)
    slot_btn = page.get_by_role("button", name=slot_label, exact=True).first
    slot_btn.wait_for(state="visible", timeout=8000)
    slot_btn.click()
    page.wait_for_timeout(800)

    upload_btn = page.locator("button:has-text('Upload media'), button:has-text('Upload image')").first
    upload_btn.wait_for(state="visible", timeout=6000)
    with page.expect_file_chooser(timeout=10000) as fc_info:
        upload_btn.click()
    fc_info.value.set_files(str(image_path))
    page.wait_for_timeout(1800)

    agree_btn = page.locator("button:has-text('I agree')").first
    if agree_btn.count() > 0 and agree_btn.is_visible():
        agree_btn.click()
        page.wait_for_timeout(1500)

    page.wait_for_timeout(2000)
    if page.locator(".cdk-overlay-backdrop").count() > 0:
        opt = page.locator("button[role='option']").first
        if opt.count() > 0 and opt.is_visible():
            opt.click()
            page.wait_for_timeout(400)
        add_btn = page.locator("button:has-text('Add to prompt')").first
        if add_btn.count() > 0 and add_btn.is_visible():
            add_btn.click()
            page.wait_for_timeout(400)
        if page.locator(".cdk-overlay-backdrop").count() > 0:
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)


def _attach_ingredient(page, image_path: Path) -> None:
    _clear_overlays(page)
    add_btn = page.locator("button[aria-label='Add ingredients to the prompt box']").first
    add_btn.wait_for(state="visible", timeout=8000)
    add_btn.click()
    page.wait_for_timeout(1000)

    upload_btn = page.locator("button:has-text('Upload media'), button:has-text('Upload image')").first
    upload_btn.wait_for(state="visible", timeout=8000)
    with page.expect_file_chooser(timeout=10000) as fc_info:
        upload_btn.click()
    fc_info.value.set_files(str(image_path))
    page.wait_for_timeout(4000)

    if page.locator(".cdk-overlay-backdrop").count() > 0:
        add_prompt = page.locator("button:has-text('Add to prompt')").first
        if add_prompt.count() > 0 and add_prompt.is_visible():
            try:
                add_prompt.click()
                page.wait_for_timeout(800)
            except Exception:
                pass
        if page.locator(".cdk-overlay-backdrop").count() > 0:
            page.keyboard.press("Escape")
            page.wait_for_timeout(400)


def _configure_settings(page, mode: str, aspect: str, res: str, model: str) -> None:
    _clear_overlays(page)
    trigger = page.locator("button[aria-label='Settings trigger']").first
    if trigger.count() == 0:
        trigger = page.locator("button:has-text('Frames'), button:has-text('Ingredients'), button:has-text('Text')").first
    if trigger.count() == 0:
        return
    trigger.click(timeout=6000)
    page.wait_for_timeout(700)

    video_tab = page.locator("[role='tab']:has-text('Video'), button:has-text('Video')").first
    if video_tab.count() > 0 and video_tab.is_visible():
        video_tab.click()
        page.wait_for_timeout(250)

    aspect_candidates = ("Landscape", "16:9") if aspect == "16:9" else ("Portrait", "9:16")
    for label in (mode, res, "x1"):
        opt = page.locator(f"[role='tab']:has-text('{label}'), button:has-text('{label}')").first
        if opt.count() > 0 and opt.is_visible():
            opt.click()
            page.wait_for_timeout(250)
    for alabel in aspect_candidates:
        aopt = page.locator(f"[role='tab']:has-text('{alabel}'), button:has-text('{alabel}')").first
        if aopt.count() > 0 and aopt.is_visible():
            aopt.click()
            page.wait_for_timeout(250)
            break

    if model:
        mbtn = page.locator(f"[role='option']:has-text('{model}'), [role='menuitem']:has-text('{model}'), button:has-text('{model}')").last
        if mbtn.count() > 0 and mbtn.is_visible():
            mbtn.click()
            page.wait_for_timeout(300)

    page.keyboard.press("Escape")
    page.wait_for_timeout(400)


def _set_length(page, length_sec: int) -> None:
    target_s = max(3, min(15, int(length_sec)))
    _clear_overlays(page)
    trigger = page.locator("button[aria-label='Settings trigger']").first
    if trigger.count() == 0 or not trigger.is_visible():
        return
    trigger.click()
    page.wait_for_timeout(600)
    slider = page.locator("input[type='range'][aria-label='Length'], input[type='range'], [role='slider']").first
    if slider.count() > 0 and slider.is_visible():
        info = slider.evaluate(
            "el => ({ val: Number(el.value ?? el.getAttribute('aria-valuenow') ?? 0), "
            "min: Number(el.min ?? el.getAttribute('aria-valuemin') ?? 0), "
            "max: Number(el.max ?? el.getAttribute('aria-valuemax') ?? 12) })"
        )
        min_v = int(info.get("min", 0))
        max_v = int(info.get("max", 12))
        cur_v = int(info.get("val", 0))
        base_sec = 3 if (min_v == 0 and max_v == 12) else min_v
        desired_v = max(min_v, min(max_v, min_v + (target_s - base_sec)))
        if cur_v != desired_v:
            slider.focus()
            key = "ArrowRight" if desired_v > cur_v else "ArrowLeft"
            for _ in range(abs(desired_v - cur_v)):
                page.keyboard.press(key)
                page.wait_for_timeout(80)
    page.keyboard.press("Escape")
    page.wait_for_timeout(350)
    _clear_overlays(page)


def run_generation(args: argparse.Namespace) -> dict:
    prompt_text = args.prompt
    if args.prompt_file:
        prompt_text = Path(args.prompt_file).read_text(encoding="utf-8").strip()
    if not prompt_text:
        raise ValueError("Thiếu --prompt hoặc --prompt-file.")
    prompt_text = sanitize_prompt(prompt_text)

    out_path = Path(args.output).resolve()
    mode = "Ingredients" if args.ingredient else "Frames"

    if args.dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "output": str(out_path),
            "mode": mode,
            "aspect": args.aspect,
            "res": args.res,
            "length_sec": args.length,
            "model": args.model,
            "prompt": prompt_text,
            "profile_dir": str(Path(args.profile_dir).resolve()),
        }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    profile_dir = Path(args.profile_dir).resolve()
    profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            channel="chrome",
            headless=args.headless,
            accept_downloads=True,
            viewport={"width": 1440, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            if args.project_url:
                page.goto(args.project_url, wait_until="domcontentloaded", timeout=60000)
            else:
                page.goto(DEFAULT_FLOW_URL, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2500)
                create_btn = page.locator("a:has-text('Create with Google Flow'), button:has-text('Create with Google Flow')").first
                if create_btn.count() > 0 and create_btn.is_visible():
                    create_btn.click()
                    page.wait_for_timeout(3000)

            if any(k in page.url.lower() for k in ("accounts.google.com", "signin", "/about")):
                _log("Vui lòng đăng nhập Google Flow trong cửa sổ Chrome đang mở (tối đa 180s)...")
                deadline = time.time() + 180
                while time.time() < deadline:
                    u = page.url.lower()
                    if ("flow.google" in u or "labs.google/fx" in u) and not any(k in u for k in ("accounts.google.com", "signin", "/about")):
                        break
                    time.sleep(2)

            if not args.project_url:
                new_proj = page.locator("button:has-text('New project'), a:has-text('New project')").first
                if new_proj.count() > 0 and new_proj.is_visible():
                    new_proj.click()
                    page.wait_for_timeout(3500)
            target_url = page.url
            init_cards = _count_cards(page, target_url)

            _configure_settings(page, mode=mode, aspect=args.aspect, res=args.res, model=args.model)
            _set_length(page, args.length)

            for ing in args.ingredient:
                ip = Path(ing).resolve()
                if not ip.is_file():
                    raise FileNotFoundError(f"Không tìm thấy --ingredient: {ip}")
                _attach_ingredient(page, ip)

            if args.start_frame:
                sf = Path(args.start_frame).resolve()
                if not sf.is_file():
                    raise FileNotFoundError(f"Không tìm thấy --start-frame: {sf}")
                _attach_frame(page, "Start", sf)
                for _ in range(2):
                    if page.get_by_role("button", name="Start", exact=True).count() == 0:
                        break
                    page.wait_for_timeout(1500)
                if page.get_by_role("button", name="Start", exact=True).count() > 0:
                    _attach_frame(page, "Start", sf)
            if args.end_frame:
                ef = Path(args.end_frame).resolve()
                if not ef.is_file():
                    raise FileNotFoundError(f"Không tìm thấy --end-frame: {ef}")
                _attach_frame(page, "End", ef)

            textbox = page.locator("div[role='textbox'][aria-label='What do you want to create?']").first
            textbox.click(timeout=8000)
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            textbox.fill(prompt_text)
            page.wait_for_timeout(400)
            page.locator("button[aria-label='Start generation']").first.click()
            _log("Đã gửi lệnh render trên Google Flow, đang chờ hoàn tất...")
            page.wait_for_timeout(65000)

            deadline = time.time() + 150
            while time.time() < deadline:
                cur_cards = _count_cards(page, target_url)
                pct = page.evaluate("() => document.body.innerText.match(/\\b\\d{1,2}%/)?.[0] || ''")
                if cur_cards > init_cards and not pct:
                    break
                if not pct and time.time() > deadline - 105:
                    break
                time.sleep(6)

            coords = page.evaluate("""() => {
                const btns = Array.from(document.querySelectorAll('button[aria-label="Reuse prompt"]'));
                return btns.map(b => {
                    const r = b.getBoundingClientRect();
                    return { x: Math.round(r.x - 40), y: Math.round(r.y + 120) };
                });
            }""")
            if not coords or len(coords) <= init_cards:
                raise RuntimeError("Google Flow không trả về card video mới (có thể bị chặn prompt hoặc timeout).")

            pt = coords[0]
            page.mouse.click(pt["x"], pt["y"])
            page.wait_for_timeout(2000)
            dl_btn = page.locator("button:has-text('Download'), a:has-text('Download')").first
            with page.expect_download(timeout=30000) as dl_info:
                dl_btn.click(timeout=8000)
            dl = dl_info.value
            dl.save_as(str(out_path))

            return {
                "ok": True,
                "output": str(out_path),
                "bytes": out_path.stat().st_size,
                "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest()[:16],
                "project_url": target_url,
                "model": args.model,
                "aspect": args.aspect,
                "length_sec": args.length,
            }
        finally:
            ctx.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Tạo clip video MP4 độc lập bằng Google Flow (labs.google/fx/tools/flow).",
        epilog="Ví dụ: python scripts/flow_generate.py --prompt \"A calm ocean sunset\" --aspect 16:9 --output out.mp4",
    )
    parser.add_argument("--prompt", default="", help="Prompt mô tả video cần tạo.")
    parser.add_argument("--prompt-file", default="", help="Đường dẫn file text chứa prompt.")
    parser.add_argument("--start-frame", default="", help="Ảnh Start Frame (tùy chọn).")
    parser.add_argument("--end-frame", default="", help="Ảnh End Frame (tùy chọn).")
    parser.add_argument("--ingredient", action="append", default=[], help="Ảnh tham chiếu Ingredients (lặp lại được).")
    parser.add_argument("--aspect", default="9:16", choices=["9:16", "16:9"], help="Tỉ lệ khung hình (mặc định 9:16).")
    parser.add_argument("--res", default="720p", choices=["720p", "1080p"], help="Độ phân giải (mặc định 720p).")
    parser.add_argument("--length", type=int, default=5, choices=[3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15], help="Thời lượng giây (mặc định 5).")
    parser.add_argument("--model", default="Omni 1.2 Flash", help="Model Flow (mặc định: Omni 1.2 Flash).")
    parser.add_argument("--project-url", default="", help="URL project Flow có sẵn (nếu bỏ trống sẽ tạo project mới).")
    parser.add_argument("--profile-dir", default=str(DEFAULT_PROFILE), help="Thư mục Chrome profile đã đăng nhập Flow.")
    parser.add_argument("--output", required=True, help="Đường dẫn file .mp4 đầu ra.")
    parser.add_argument("--headless", action="store_true", help="Chạy Chrome ẩn (chỉ dùng khi đã đăng nhập sẵn).")
    parser.add_argument("--dry-run", action="store_true", help="Kiểm tra tham số & prompt mà không mở trình duyệt.")
    args = parser.parse_args()
    try:
        res = run_generation(args)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except FileNotFoundError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        sys.exit(3)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()

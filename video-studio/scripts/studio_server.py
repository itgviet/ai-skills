#!/usr/bin/env python3
"""Local Web Video Studio & Version Manager for video-studio projects.

Usage:
  python -X utf8 scripts/studio_server.py --root D:\\Projects\\NCISSX\\tutorial-videos --port 8787
"""
import argparse
import difflib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

try:
    import yaml
except ImportError:
    print("Missing PyYAML. Install with: pip install pyyaml", file=sys.stderr)
    sys.exit(2)

ASSETS_HTML = Path(__file__).resolve().parent.parent / "assets" / "studio.html"
SKIP_SRC = {"common.yaml", "frames.yaml", "links.yaml"}


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def dump_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120)
    path.write_text(text, encoding="utf-8")


def list_versions(root: Path, vid: str) -> list[dict]:
    vdir = root / "versions" / vid
    if not vdir.exists():
        return []
    out = []
    for p in sorted(vdir.iterdir(), key=lambda x: _ver_num(x.name)):
        if p.is_dir() and re.match(r"^v\d+$", p.name):
            meta_p = p / "meta.json"
            meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
            mp4 = p / f"{vid}.mp4"
            out.append({
                "version": p.name,
                "created_at": meta.get("created_at", ""),
                "note": meta.get("note", ""),
                "has_mp4": mp4.exists(),
                "mp4_mb": round(mp4.stat().st_size / 1e6, 2) if mp4.exists() else 0,
                "media_url": f"/media/versions/{vid}/{p.name}/{vid}.mp4" if mp4.exists() else None,
            })
    return list(reversed(out))


def _ver_num(name: str) -> int:
    m = re.match(r"^v(\d+)$", name)
    return int(m.group(1)) if m else 0


def next_version(root: Path, vid: str) -> str:
    existing = list_versions(root, vid)
    mx = max((_ver_num(v["version"]) for v in existing), default=0)
    return f"v{mx + 1}"


def resolve_scenes(root: Path, vid: str) -> dict:
    vdata = load_yaml(root / "src" / f"{vid}.yaml")
    common = load_yaml(root / "src" / "common.yaml").get("scenes", {})
    edit_data = load_yaml(root / "src" / "edit" / f"{vid}.yaml")
    edit_scenes = edit_data.get("scenes", {})
    timings_p = root / "gates" / "G3-animatic" / "timings.json"
    timings = {}
    if timings_p.exists():
        tjson = json.loads(timings_p.read_text(encoding="utf-8")).get(vid, {})
        if isinstance(tjson.get("scenes"), list):
            timings = {s["id"]: s for s in tjson["scenes"] if "id" in s}
        elif isinstance(tjson, dict):
            timings = tjson

    # Load TTS index (e.g. build/tts/index-Kazuha.json) if present
    tts_index = {}
    links_p = root / "src" / "links.yaml"
    links = (yaml.safe_load(links_p.read_text(encoding="utf-8")) or {}) if links_p.exists() else {}
    tts_root = root / "build" / "tts"
    if tts_root.exists():
        idx_files = sorted(tts_root.glob("index-*.json"))
        pref = tts_root / "index-Kazuha.json"
        if pref.exists():
            idx_files = [pref] + [p for p in idx_files if p != pref]
        for idx_p in idx_files:
            try:
                raw_idx = json.loads(idx_p.read_text(encoding="utf-8"))
                for k, v in raw_idx.items():
                    if k not in tts_index:
                        tts_index[k] = v
                break
            except Exception:
                pass

    resolved = []
    for item in vdata.get("scenes", []):
        if "use" in item:
            sid = item["use"]
            base = dict(common.get(sid, {}))
            base["id"] = sid
            base["shared"] = True
        else:
            sid = item.get("id", "")
            base = dict(item)
            base["shared"] = False

        segs = edit_scenes.get(sid)
        if segs is None:
            # Default fallback: storyboard frame 1
            segs = [{"frame": 1, "share": 1.0}]

        # Determine source status
        kinds = []
        for s in segs:
            if "clip" in s:
                kinds.append("real")
            elif "image" in s:
                kinds.append("still")
            else:
                kinds.append("mockup")
        if all(k == "real" for k in kinds):
            status = "Real"
        elif any(k == "real" for k in kinds):
            status = "Mixed"
        else:
            status = "Mockup"

        # Preview assets for all segments with local time ranges
        t_info = timings.get(sid, {})
        dur = t_info.get("dur")
        if dur is None:
            dur = sum(float(s.get("secs") or 4.0) for s in segs)
        dur = round(float(dur), 2)

        fixed_s = sum(float(s["secs"]) for s in segs if "secs" in s)
        rem_s = max(0.5, dur - fixed_s)
        tot_sh = sum(float(s.get("share", 1.0)) for s in segs if "secs" not in s) or 1.0
        seg_previews = []
        seg_t = 0.0
        for s in segs:
            sd = float(s["secs"]) if "secs" in s else round(rem_s * float(s.get("share", 1.0)) / tot_sh, 2)
            sp = None
            if "clip" in s and (root / s["clip"]).exists():
                sp = {"type": "video", "url": f"/media/{s['clip']}"}
            elif "image" in s and (root / s["image"]).exists():
                sp = {"type": "image", "url": f"/media/{s['image']}"}
            elif "frame" in s:
                fp = root / "build" / "frames-anim" / f"{vid}__{sid}.{s['frame']}.png"
                if fp.exists():
                    sp = {"type": "image", "url": f"/media/build/frames-anim/{vid}__{sid}.{s['frame']}.png"}
            qr_key = s.get("qr")
            qr_data = None
            if qr_key and qr_key in links and (root / "assets" / "qr" / f"{qr_key}.png").exists():
                qr_data = {
                    "key": qr_key,
                    "img": f"/media/assets/qr/{qr_key}.png",
                    "label": links[qr_key].get("label", ""),
                    "url": links[qr_key].get("url", ""),
                }
            seg_previews.append({
                "t0": round(seg_t, 2),
                "t1": round(seg_t + sd, 2),
                "preview": sp,
                "blur": s.get("blur", []),
                "highlight": s.get("highlight", []),
                "telop": s.get("telop", True),
                "kind": s.get("kind", ""),
                "qr_data": qr_data,
                "effects": s.get("effects") or {
                    k: s[k] for k in ("fade_in", "fade_out", "bg_fade_in", "bg_fade_out", "crossfade") if k in s
                },
            })
            seg_t += sd
        preview = next((x["preview"] for x in seg_previews if x["preview"]), None)
        tts_mp3 = root / "build" / "tts" / vid / f"{sid}.mp3"
        tts_wav = root / "build" / "tts" / vid / f"{sid}.wav"
        tts_url = None
        if f"{vid}/{sid}" in tts_index:
            tp = Path(tts_index[f"{vid}/{sid}"])
            if not tp.is_absolute():
                tp = root / tp
            if tp.exists():
                try:
                    tts_url = "/media/" + tp.resolve().relative_to(root.resolve()).as_posix()
                except ValueError:
                    pass
        if not tts_url:
            tts_url = f"/media/build/tts/{vid}/{sid}.mp3" if tts_mp3.exists() else (f"/media/build/tts/{vid}/{sid}.wav" if tts_wav.exists() else None)
        resolved.append({
            "id": sid,
            "shared": base.get("shared", False),
            "section": base.get("section", ""),
            "source": base.get("source", ""),
            "telop": base.get("telop", ""),
            "sub": base.get("sub", ""),
            "ja": base.get("ja", ""),
            "vi": base.get("vi", ""),
            "visual": base.get("visual", ""),
            "duration": round(float(dur), 2),
            "start": t_info.get("start"),
            "status": status,
            "segments": segs,
            "preview": preview,
            "seg_previews": seg_previews,
            "tts_url": tts_url,
        })

    # Ensure cumulative start/end timestamps exist with zero gaps between scenes
    cur_t = 0.0
    for i, sc in enumerate(resolved):
        if sc["start"] is None:
            sc["start"] = round(cur_t, 2)
        if i + 1 < len(resolved) and resolved[i + 1]["start"] is not None:
            sc["end"] = resolved[i + 1]["start"]
            sc["duration"] = round(max(0.1, sc["end"] - sc["start"]), 2)
            cur_t = sc["end"]
        else:
            cur_t = sc["start"] + sc["duration"]
            sc["end"] = round(cur_t, 2)

    clips_dir = root / "clips" / vid
    avail_clips = sorted(
        f"clips/{vid}/{p.name}" for p in clips_dir.iterdir()
    ) if clips_dir.exists() else []

    gen_dir = root / "assets" / "gen"
    avail_images = sorted(
        f"assets/gen/{p.name}" for p in gen_dir.iterdir()
    ) if gen_dir.exists() else []

    final_mp4 = root / "gates" / "G5-final" / f"{vid}.mp4"
    final_srt = root / "gates" / "G5-final" / f"{vid}.srt"
    rev_p = root / "gates" / "G5-final" / f"review.{vid}.json"
    reviews = json.loads(rev_p.read_text(encoding="utf-8")) if rev_p.exists() else {}

    return {
        "video": vdata.get("video", {"id": vid}),
        "scenes": resolved,
        "edit_scenes": edit_scenes,
        "available_clips": avail_clips,
        "available_images": avail_images,
        "reviews": reviews,
        "final": {
            "exists": final_mp4.exists(),
            "url": f"/media/gates/G5-final/{vid}.mp4?t={int(final_mp4.stat().st_mtime)}" if final_mp4.exists() else None,
            "srt_url": f"/media/gates/G5-final/{vid}.srt" if final_srt.exists() else None,
            "size_mb": round(final_mp4.stat().st_size / 1e6, 2) if final_mp4.exists() else 0,
        },
        "versions": list_versions(root, vid),
    }


class StudioHandler(BaseHTTPRequestHandler):
    root: Path = Path(".")

    def log_message(self, fmt, *args):
        sys.stderr.write(f"[studio] {fmt % args}\n")

    def _send_json(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            html = ASSETS_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if path == "/api/videos":
            src_dir = self.root / "src"
            vids = []
            if src_dir.exists():
                for p in sorted(src_dir.glob("*.yaml")):
                    if p.name in SKIP_SRC:
                        continue
                    data = load_yaml(p)
                    v = data.get("video", {})
                    vid = v.get("id", p.stem)
                    mp4 = self.root / "gates" / "G5-final" / f"{vid}.mp4"
                    vids.append({
                        "id": vid,
                        "number": v.get("number", 0),
                        "title_ja": v.get("title_ja", vid),
                        "title_vi": v.get("title_vi", ""),
                        "target_seconds": v.get("target_seconds", 0),
                        "scenes_count": len(data.get("scenes", [])),
                        "has_final": mp4.exists(),
                        "final_mb": round(mp4.stat().st_size / 1e6, 2) if mp4.exists() else 0,
                        "versions_count": len(list_versions(self.root, vid)),
                    })
            self._send_json(200, {"root": str(self.root), "videos": vids})
            return

        if path == "/api/video":
            vid = qs.get("id", [""])[0]
            if not vid or not (self.root / "src" / f"{vid}.yaml").exists():
                self._send_json(404, {"error": f"Video not found: {vid}"})
                return
            self._send_json(200, resolve_scenes(self.root, vid))
            return

        if path == "/api/versions/diff":
            vid = qs.get("id", [""])[0]
            v1 = qs.get("v1", [""])[0]
            v2 = qs.get("v2", ["current"])[0]
            p1 = self.root / "versions" / vid / v1 / "edit.yaml"
            p2 = (self.root / "src" / "edit" / f"{vid}.yaml") if v2 == "current" else (self.root / "versions" / vid / v2 / "edit.yaml")
            if not p1.exists():
                self._send_json(404, {"error": f"Version not found: {v1}"})
                return
            t1 = p1.read_text(encoding="utf-8").splitlines(keepends=True)
            t2 = p2.read_text(encoding="utf-8").splitlines(keepends=True) if p2.exists() else []
            diff = "".join(difflib.unified_diff(t1, t2, fromfile=f"{v1}/edit.yaml", tofile=f"{v2}/edit.yaml"))
            self._send_json(200, {"diff": diff or "(Không có thay đổi)"})
            return

        if path.startswith("/media/"):
            rel = unquote(path[len("/media/"):]).lstrip("/")
            target = (self.root / rel).resolve()
            if not str(target).startswith(str(self.root.resolve())) or not target.is_file():
                self.send_error(404, "File not found")
                return
            self._serve_file_range(target)
            return

        self.send_error(404, "Not found")

    def _serve_file_range(self, target: Path):
        size = target.stat().st_size
        ctype, _ = mimetypes.guess_type(str(target))
        ctype = ctype or "application/octet-stream"
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d+)-(\d*)", rng)
            if m:
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
                end = min(end, size - 1)
                if start <= end:
                    length = end - start + 1
                    self.send_response(HTTPStatus.PARTIAL_CONTENT)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.send_header("Content-Length", str(length))
                    self.send_header("Accept-Ranges", "bytes")
                    self.end_headers()
                    with target.open("rb") as f:
                        f.seek(start)
                        left = length
                        while left > 0:
                            chunk = f.read(min(left, 65536))
                            if not chunk:
                                break
                            try:
                                self.wfile.write(chunk)
                            except (BrokenPipeError, ConnectionResetError):
                                break
                            left -= len(chunk)
                    return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(size))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        with target.open("rb") as f:
            try:
                shutil.copyfileobj(f, self.wfile)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/upload":
            vid = qs.get("id", [""])[0]
            fname = re.sub(r"[^\w.\- ]", "_", Path(qs.get("filename", ["clip.mp4"])[0]).name) or "clip.mp4"
            if not vid:
                self._send_json(400, {"error": "Missing video id"})
                return
            n = int(self.headers.get("Content-Length", 0))
            out_dir = self.root / "clips" / vid
            out_dir.mkdir(parents=True, exist_ok=True)
            out_p = out_dir / fname
            with out_p.open("wb") as f:
                left = n
                while left > 0:
                    chunk = self.rfile.read(min(left, 65536))
                    if not chunk:
                        break
                    f.write(chunk)
                    left -= len(chunk)
            rel = f"clips/{vid}/{fname}"
            self._send_json(200, {"ok": True, "path": rel})
            return

        data = self._read_json()

        if path == "/api/videos/create":
            vid = re.sub(r"[^a-zA-Z0-9_-]", "-", data.get("id", "").strip()).strip("-")
            title = data.get("title", "").strip() or vid
            scenes_cnt = max(1, min(30, int(data.get("scenes_count", 4))))
            if not vid:
                self._send_json(400, {"error": "Missing video id"})
                return
            vp = self.root / "src" / f"{vid}.yaml"
            if vp.exists():
                self._send_json(400, {"error": f"Video {vid} already exists"})
                return
            scenes = [
                {"id": f"S{i:02d}", "section": "Opening" if i == 1 else "Main", "telop": f"{title} - {i}", "ja": "", "vi": f"Cảnh {i}"}
                for i in range(1, scenes_cnt + 1)
            ]
            dump_yaml(vp, {"video": {"id": vid, "title_ja": title, "title_vi": title, "target_seconds": scenes_cnt * 10}, "scenes": scenes})
            dump_yaml(self.root / "src" / "edit" / f"{vid}.yaml", {"scenes": {s["id"]: [{"frame": 1, "share": 1.0}] for s in scenes}})
            (self.root / "clips" / vid).mkdir(parents=True, exist_ok=True)
            self._send_json(200, {"ok": True, "id": vid})
            return

        if path == "/api/tts":
            vid = data.get("id", "")
            lang = data.get("lang", "ja")
            voice = data.get("voice", "Kazuha")
            tts_py = Path(__file__).resolve().parent / "tts_engine.py"
            proc = subprocess.run(
                [sys.executable, "-X", "utf8", str(tts_py), "--root", str(self.root), "--video", vid, "--lang", lang, "--voice", voice],
                capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            if proc.returncode != 0:
                self._send_json(500, {"error": proc.stderr or proc.stdout})
                return
            self._send_json(200, json.loads(proc.stdout.strip() or "{}"))
            return

        if path == "/api/review":
            vid = data.get("id", "")
            rev_p = self.root / "gates" / "G5-final" / f"review.{vid}.json"
            rev_p.parent.mkdir(parents=True, exist_ok=True)
            reviews = json.loads(rev_p.read_text(encoding="utf-8")) if rev_p.exists() else {}
            if data.get("reset_all"):
                reviews = {}
            elif data.get("approve_all"):
                vdata = load_yaml(self.root / "src" / f"{vid}.yaml")
                for item in vdata.get("scenes", []):
                    sid = item.get("use") or item.get("id")
                    reviews[sid] = {"status": "approved", "note": reviews.get(sid, {}).get("note", "")}
            else:
                sid = data.get("scene", "")
                if sid:
                    reviews[sid] = {"status": data.get("status", "pending"), "note": data.get("note", "")}
            rev_p.write_text(json.dumps(reviews, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json(200, {"ok": True, "reviews": reviews})
            return

        if path == "/api/save":
            vid = data.get("id", "")
            scenes_edit = data.get("scenes_edit", {})
            script_updates = data.get("script_updates", {})
            if not vid:
                self._send_json(400, {"error": "Missing video id"})
                return
            edit_p = self.root / "src" / "edit" / f"{vid}.yaml"
            existing_edit = load_yaml(edit_p)
            existing_edit["scenes"] = scenes_edit
            dump_yaml(edit_p, existing_edit)

            if script_updates:
                sp = self.root / "src" / f"{vid}.yaml"
                sdata = load_yaml(sp)
                for sc in sdata.get("scenes", []):
                    sid = sc.get("id")
                    if sid and sid in script_updates:
                        for k in ("section", "telop", "ja", "vi"):
                            if k in script_updates[sid]:
                                sc[k] = script_updates[sid][k]
                dump_yaml(sp, sdata)
            self._send_json(200, {"ok": True})
            return

        if path == "/api/render":
            vid = data.get("id", "")
            scenes = data.get("scenes", [])
            fc = self.root / "tools" / "final_cut.py"
            if not fc.exists():
                fc = Path(__file__).resolve().parent / "default_render.py"
            cmd = [sys.executable, "-X", "utf8", str(fc), "--video", vid]
            if scenes:
                cmd += ["--scenes", ",".join(scenes)]
            t0 = time.time()
            proc = subprocess.run(cmd, cwd=str(self.root), capture_output=True, text=True, encoding="utf-8", errors="replace")
            dt = round(time.time() - t0, 1)
            self._send_json(200 if proc.returncode == 0 else 500, {
                "ok": proc.returncode == 0,
                "duration_sec": dt,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
            })
            return

        if path == "/api/versions/commit":
            vid = data.get("id", "")
            note = data.get("note", "").strip() or "Snapshot from Web Studio"
            ver = next_version(self.root, vid)
            vdir = self.root / "versions" / vid / ver
            vdir.mkdir(parents=True, exist_ok=True)
            for src_p, dst_name in [
                (self.root / "src" / "edit" / f"{vid}.yaml", "edit.yaml"),
                (self.root / "src" / f"{vid}.yaml", "script.yaml"),
                (self.root / "gates" / "G5-final" / f"{vid}.mp4", f"{vid}.mp4"),
                (self.root / "gates" / "G5-final" / f"{vid}.srt", f"{vid}.srt"),
            ]:
                if src_p.exists():
                    shutil.copy2(src_p, vdir / dst_name)
            meta = {
                "version": ver,
                "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
                "note": note,
            }
            (vdir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json(200, {"ok": True, "version": ver, "versions": list_versions(self.root, vid)})
            return

        if path == "/api/versions/rollback":
            vid = data.get("id", "")
            ver = data.get("version", "")
            vdir = self.root / "versions" / vid / ver
            if not vdir.exists():
                self._send_json(404, {"error": f"Version {ver} not found"})
                return
            pairs = [
                (vdir / "edit.yaml", self.root / "src" / "edit" / f"{vid}.yaml"),
                (vdir / "script.yaml", self.root / "src" / f"{vid}.yaml"),
                (vdir / f"{vid}.mp4", self.root / "gates" / "G5-final" / f"{vid}.mp4"),
                (vdir / f"{vid}.srt", self.root / "gates" / "G5-final" / f"{vid}.srt"),
            ]
            for s, d in pairs:
                if s.exists():
                    d.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(s, d)
            self._send_json(200, {"ok": True, "restored": ver})
            return

        self.send_error(404, "Not found")


def main():
    ap = argparse.ArgumentParser(description="Start the Video Studio Web Editor.")
    ap.add_argument("--root", default=".", help="Video project root directory")
    ap.add_argument("--port", type=int, default=8787, help="HTTP port (default: 8787)")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    if not (root / "src").exists():
        print(f"Error: {root} does not look like a video project (missing src/)", file=sys.stderr)
        sys.exit(1)

    StudioHandler.root = root
    server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioHandler)
    print(f"Video Studio running at http://127.0.0.1:{args.port} (root: {root})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Standalone professional G5 renderer for video-studio projects without custom tools/final_cut.py.

Supports:
  - clip (with blur boxes, taps speedup, fade), image (photo zoom or phone still), frame (storyboard)
  - Cached TTS audio mixing (build/tts/<vid>/<sid>.mp3|.wav) + uniform AAC stereo output
  - Section chip + Telop bar + SRT subtitles (gates/G5-final/<vid>.srt)
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
    from PIL import Image, ImageDraw, ImageFont
except ImportError as e:
    print(f"Missing dependency ({e}). Install with: pip install pyyaml pillow", file=sys.stderr)
    sys.exit(2)

W, H, FPS = 1920, 1080, 30
BG = (20, 26, 42)
ENC_V = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS)]
ENC_A = ["-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]


def run_ffmpeg(args: list):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True
    )
    try:
        return float(r.stdout.strip() or 4.0)
    except ValueError:
        return 4.0


def load_yaml(p: Path) -> dict:
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {} if p.exists() else {}


def make_overlay(path: Path, section: str, telop: str):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    try:
        font_b = ImageFont.truetype("C:/Windows/Fonts/meiryob.ttc", 30)
        font_t = ImageFont.truetype("C:/Windows/Fonts/meiryo.ttc", 42)
    except OSError:
        font_b = font_t = ImageFont.load_default()
    if section:
        w = d.textlength(section, font=font_b)
        d.rounded_rectangle((40, 40, 40 + w + 32, 96), 8, fill=(30, 45, 110, 230))
        d.text((56, 68), section, font=font_b, fill="white", anchor="lm")
    if telop:
        d.rectangle((320, 40, 1600, 112), fill=(18, 24, 48, 215))
        d.text((960, 76), telop, font=font_t, fill="white", anchor="mm")
    im.save(path)


def blur_filter(boxes: list, stream: str = "base") -> tuple[str, str]:
    if not boxes:
        return "", stream
    parts, cur = [], stream
    for i, b in enumerate(boxes):
        x = max(0, int(round(b[0] * W / 2) * 2))
        y = max(0, int(round(b[1] * H / 2) * 2))
        w = max(2, min(int(round(b[2] * W / 2) * 2), W - x))
        h = max(2, min(int(round(b[3] * H / 2) * 2), H - y))
        r = max(1, min(12, w // 4 - 1, h // 4 - 1))
        en = f":enable='between(t,{b[4]},{b[5]})'" if len(b) >= 6 else ""
        parts.append(
            f"[{cur}]split[m{i}][c{i}];[c{i}]crop={w}:{h}:{x}:{y},boxblur={r}:2[b{i}];"
            f"[m{i}][b{i}]overlay={x}:{y}{en}[o{i}]"
        )
        cur = f"o{i}"
    return ";".join(parts), cur


def srt_ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    ap = argparse.ArgumentParser(description="Standalone G5 renderer for video-studio.")
    ap.add_argument("--video", required=True)
    ap.add_argument("--scenes", default="", help="Comma-separated scene IDs to re-render")
    args = ap.parse_args()

    if not shutil.which("ffmpeg"):
        print("ffmpeg not found in PATH", file=sys.stderr)
        sys.exit(2)

    root = Path.cwd()
    vid = args.video
    vdata = load_yaml(root / "src" / f"{vid}.yaml")
    common = load_yaml(root / "src" / "common.yaml").get("scenes", {})
    edit_scenes = load_yaml(root / "src" / "edit" / f"{vid}.yaml").get("scenes", {})
    timings_p = root / "gates" / "G3-animatic" / "timings.json"
    timings = json.loads(timings_p.read_text(encoding="utf-8")).get(vid, {}) if timings_p.exists() else {}
    only = {s.strip() for s in args.scenes.split(",") if s.strip()}

    work = root / "build" / "final" / vid
    work.mkdir(parents=True, exist_ok=True)
    out_dir = root / "gates" / "G5-final"
    out_dir.mkdir(parents=True, exist_ok=True)

    concat_list = []
    srt_lines = []
    cur_t = 0.0

    for idx, item in enumerate(vdata.get("scenes", []), 1):
        sid = item.get("use") or item.get("id")
        sc = dict(common.get(sid, {})) if "use" in item else dict(item)
        segs = edit_scenes.get(sid) or [{"frame": 1, "share": 1.0}]

        target_dur = timings.get(sid, {}).get("dur")
        fixed_durs = [float(s["secs"]) for s in segs if "secs" in s]
        rem_dur = max(1.0, (target_dur - sum(fixed_durs))) if target_dur else None
        total_share = sum(float(s.get("share", 1.0)) for s in segs if "secs" not in s) or 1.0

        # Audio for this scene (if TTS exists)
        tts_mp3 = root / "build" / "tts" / vid / f"{sid}.mp3"
        tts_wav = root / "build" / "tts" / vid / f"{sid}.wav"
        scene_audio = tts_mp3 if tts_mp3.exists() else (tts_wav if tts_wav.exists() else None)

        seg_files = []
        sc_dur = 0.0
        for j, seg in enumerate(segs):
            seg_out = work / f"{sid}_{j}.mp4"
            if "secs" in seg:
                dur = float(seg["secs"])
            elif rem_dur is not None:
                dur = round(rem_dur * float(seg.get("share", 1.0)) / total_share, 2)
            elif "clip" in seg and (root / seg["clip"]).exists():
                dur = probe_duration(root / seg["clip"])
            else:
                dur = 4.0
            dur = max(0.5, dur)
            sc_dur += dur

            if not only or sid in only or not seg_out.exists():
                ov = work / f"{sid}_{j}_ov.png"
                make_overlay(ov, sc.get("section", ""), "" if seg.get("telop") is False else sc.get("telop", ""))

                # Audio input: only attach scene_audio on segment 0, silent on others
                aud_in = ["-i", scene_audio] if (j == 0 and scene_audio) else ["-f", "lavfi", "-t", dur, "-i", "anullsrc=r=48000:cl=stereo"]
                aud_map = ["-af", f"apad=whole_dur={dur}", *ENC_A] if (j == 0 and scene_audio) else [*ENC_A]

                if "clip" in seg and (root / seg["clip"]).exists():
                    clip_p = root / seg["clip"]
                    c_len = probe_duration(clip_p)
                    spd = max(0.25, c_len / dur) if c_len > dur + 0.1 else 1.0
                    bf, b_out = blur_filter(seg.get("blur", []), "base")
                    fc = f"[0:v]setpts=PTS/{spd},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=#141a2a,setsar=1[base];"
                    if bf:
                        fc += bf + ";"
                    fc += f"[{b_out}][1:v]overlay=0:0,trim=duration={dur}[v]"
                    run_ffmpeg(["-i", clip_p, "-i", ov, *aud_in, "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-t", dur, *ENC_V, *aud_map, seg_out])
                else:
                    img_p = None
                    if "image" in seg and (root / seg["image"]).exists():
                        img_p = root / seg["image"]
                    elif "frame" in seg:
                        fp = root / "build" / "frames-anim" / f"{vid}__{sid}.{seg['frame']}.png"
                        if fp.exists():
                            img_p = fp
                    if img_p:
                        fc = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=#141a2a,setsar=1[base];[base][1:v]overlay=0:0[v]"
                        run_ffmpeg(["-loop", 1, "-t", dur, "-i", img_p, "-i", ov, *aud_in, "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-t", dur, *ENC_V, *aud_map, seg_out])
                    else:
                        bg = work / f"{sid}_{j}_bg.png"
                        Image.new("RGB", (W, H), BG).save(bg)
                        fc = "[0:v][1:v]overlay=0:0[v]"
                        run_ffmpeg(["-loop", 1, "-t", dur, "-i", bg, "-i", ov, *aud_in, "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-t", dur, *ENC_V, *aud_map, seg_out])
            seg_files.append(seg_out)

        concat_list.extend(seg_files)
        sub_txt = sc.get("ja") or sc.get("vi") or sc.get("telop") or ""
        if sub_txt:
            srt_lines.append(f"{idx}\n{srt_ts(cur_t)} --> {srt_ts(cur_t + sc_dur)}\n{sub_txt}\n")
        cur_t += sc_dur

    list_file = work / "concat.txt"
    list_file.write_text("\n".join(f"file '{p.as_posix()}'" for p in concat_list), encoding="utf-8")
    out_mp4 = out_dir / f"{vid}.mp4"
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", out_mp4])
    (out_dir / f"{vid}.srt").write_text("\n".join(srt_lines), encoding="utf-8")
    print(f"{vid}: {cur_t:.1f}s -> {out_mp4}")


if __name__ == "__main__":
    main()

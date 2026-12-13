#!/usr/bin/env python3
"""Automated TTS & scene timing generator for video-studio.

Priority:
  1. Cached audio in build/tts/<vid>/<sid>.mp3 (zero cost)
  2. AWS Polly (if boto3 + credentials work)
  3. Windows SAPI / PowerShell SpeechSynthesizer fallback (free, offline)
  4. Duration estimate from text length (if no TTS engine available)

Writes:
  - build/tts/<vid>/<sid>.mp3 (or .wav)
  - gates/G3-animatic/timings.json (merged for <vid>)
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Missing PyYAML", file=sys.stderr)
    sys.exit(2)


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True
    )
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 4.0


def try_polly(text: str, voice: str, out_mp3: Path) -> bool:
    try:
        import boto3
        polly = boto3.client("polly", region_name=os.environ.get("AWS_REGION", "ap-northeast-1"))
        resp = polly.synthesize_speech(Text=text, OutputFormat="mp3", VoiceId=voice, Engine="neural")
        out_mp3.write_bytes(resp["AudioStream"].read())
        return True
    except Exception:
        return False


def try_sapi_wav(text: str, out_wav: Path) -> bool:
    if sys.platform != "win32":
        return False
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        f"$s.SetOutputToWaveFile('{str(out_wav).replace(chr(39), chr(39)*2)}');"
        f"$s.Speak('{text.replace(chr(39), chr(39)*2)}');"
        "$s.Dispose()"
    )
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)
    return r.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 1000


def generate_tts_for_video(root: Path, vid: str, lang: str = "ja", voice: str = "Kazuha") -> dict:
    vdata = yaml.safe_load((root / "src" / f"{vid}.yaml").read_text(encoding="utf-8")) or {}
    common = (yaml.safe_load((root / "src" / "common.yaml").read_text(encoding="utf-8")) or {}).get("scenes", {})

    tts_dir = root / "build" / "tts" / vid
    tts_dir.mkdir(parents=True, exist_ok=True)
    timings_p = root / "gates" / "G3-animatic" / "timings.json"
    timings_p.parent.mkdir(parents=True, exist_ok=True)
    all_timings = json.loads(timings_p.read_text(encoding="utf-8")) if timings_p.exists() else {}

    vid_timings = {}
    cur_t = 0.0
    generated = 0
    cached = 0

    for item in vdata.get("scenes", []):
        sid = item.get("use") or item.get("id")
        sc = dict(common.get(sid, {})) if "use" in item else dict(item)
        text = (sc.get(lang) or sc.get("ja") or sc.get("vi") or sc.get("telop") or "").strip()
        pause = float(sc.get("pause", 1.0))

        h = hashlib.sha1(f"{voice}:{text}".encode("utf-8")).hexdigest()[:10]
        mp3_p = tts_dir / f"{sid}.mp3"
        wav_p = tts_dir / f"{sid}.wav"
        hash_p = tts_dir / f"{sid}.hash"

        dur = None
        if text:
            if hash_p.exists() and hash_p.read_text(encoding="utf-8").strip() == h and (mp3_p.exists() or wav_p.exists()):
                cached += 1
                audio_p = mp3_p if mp3_p.exists() else wav_p
                dur = probe_duration(audio_p) + pause
            else:
                if try_polly(text, voice, mp3_p):
                    hash_p.write_text(h, encoding="utf-8")
                    dur = probe_duration(mp3_p) + pause
                    generated += 1
                elif try_sapi_wav(text, wav_p):
                    hash_p.write_text(h, encoding="utf-8")
                    dur = probe_duration(wav_p) + pause
                    generated += 1
        if dur is None:
            dur = max(3.5, round(len(text) * 0.14 + pause, 1)) if text else 4.0

        dur = round(dur, 2)
        vid_timings[sid] = {"start": round(cur_t, 2), "dur": dur}
        cur_t += dur

    all_timings[vid] = vid_timings
    timings_p.write_text(json.dumps(all_timings, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"video": vid, "total_sec": round(cur_t, 2), "generated": generated, "cached": cached}


def main():
    ap = argparse.ArgumentParser(description="Generate cached TTS audio & timings.json for a video.")
    ap.add_argument("--root", default=".", help="Project root")
    ap.add_argument("--video", required=True, help="Video ID")
    ap.add_argument("--lang", default="ja", help="Script field to speak (ja, vi, en)")
    ap.add_argument("--voice", default="Kazuha", help="Polly VoiceId")
    args = ap.parse_args()
    res = generate_tts_for_video(Path(args.root).resolve(), args.video, args.lang, args.voice)
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()

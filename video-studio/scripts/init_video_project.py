#!/usr/bin/env python3
"""Scaffold a new video project compatible with video-studio Web Editor.

Usage:
  python scripts/init_video_project.py <project_dir> [--video-id intro]
"""
import argparse
import sys
from pathlib import Path

DIRS = [
    "src/edit",
    "src/capture",
    "clips",
    "assets/qr",
    "assets/gen",
    "gates/G0-brief",
    "gates/G1-script",
    "gates/G2-storyboard",
    "gates/G3-animatic",
    "gates/G4-capture",
    "gates/G5-final",
    "versions",
    "tools",
]

COMMON_YAML = """scenes: {}
"""

VIDEO_YAML = """video:
  id: {vid}
  number: 1
  title_ja: "{vid}"
  title_vi: "Video {vid}"
  target_seconds: 120

scenes:
  - id: S01
    section: Opening
    source: card
    visual: "Title card + product overview"
    ja: ""
    vi: "Giới thiệu tổng quan sản phẩm."
    telop: "{vid}"
    pause: 2
"""

EDIT_YAML = """scenes:
  S01:
    - {{frame: 1, share: 1.0}}
"""


def main():
    ap = argparse.ArgumentParser(description="Initialize a video-studio project directory.")
    ap.add_argument("project_dir", help="Target directory for the video project")
    ap.add_argument("--video-id", default="video-01", help="Initial video ID (default: video-01)")
    args = ap.parse_args()

    root = Path(args.project_dir).resolve()
    for d in DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "clips" / args.video_id).mkdir(parents=True, exist_ok=True)

    common = root / "src/common.yaml"
    if not common.exists():
        common.write_text(COMMON_YAML, encoding="utf-8")

    vfile = root / f"src/{args.video_id}.yaml"
    if not vfile.exists():
        vfile.write_text(VIDEO_YAML.format(vid=args.video_id), encoding="utf-8")

    efile = root / f"src/edit/{args.video_id}.yaml"
    if not efile.exists():
        efile.write_text(EDIT_YAML, encoding="utf-8")

    print(f"Initialized video-studio project at {root} (video: {args.video_id})")


if __name__ == "__main__":
    sys.exit(main())

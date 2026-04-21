#!/usr/bin/env python3
"""
process_fmv.py — Local FMV processor CLI

Extracts MISB ST 0601 metadata from a STANAG 4609 / MPEG-2 TS video file
and produces GeoJSON, CSV, and optional HTML map outputs — all without QGIS.

Usage examples:
  python process_fmv.py flight.ts
  python process_fmv.py flight.ts -o ./output
  python process_fmv.py flight.ts --frames --every 10 --map
  python process_fmv.py flight.ts --keep-klv
"""

import argparse
import os
import sys


def _check_ffmpeg():
    import shutil
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        print("ERROR: ffmpeg / ffprobe not found in PATH.")
        print("  Ubuntu/Debian: sudo apt install ffmpeg")
        print("  macOS:         brew install ffmpeg")
        print("  Windows:       https://ffmpeg.org/download.html")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Local FMV processor — MISB ST 0601 KLV → GeoJSON / CSV",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("video",
                        help="Input FMV video file (.ts, .mp4, .mpg, ...)")
    parser.add_argument("-o", "--output", default=None, metavar="DIR",
                        help="Output directory (default: same folder as video)")
    parser.add_argument("--frames", action="store_true",
                        help="Extract JPEG keyframes alongside the metadata")
    parser.add_argument("--every", type=int, default=30, metavar="N",
                        help="Extract 1 JPEG per N KLV packets (default: 30)")
    parser.add_argument("--map", action="store_true",
                        help="Generate an interactive HTML map (requires folium)")
    parser.add_argument("--keep-klv", action="store_true",
                        help="Keep the intermediate .klv file")

    args = parser.parse_args()

    if not os.path.isfile(args.video):
        print(f"ERROR: file not found: {args.video}")
        sys.exit(1)

    _check_ffmpeg()

    from fmv_local.fmv_processor import process_fmv
    process_fmv(
        video_path=args.video,
        output_dir=args.output,
        extract_keyframes=args.frames,
        every_n_frames=args.every,
        html_map=args.map,
        keep_klv=args.keep_klv,
    )


if __name__ == "__main__":
    main()

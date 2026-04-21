"""
FMV local processing pipeline.

Replicates the core workflow of the QGIS FMV plugin without requiring QGIS:

  Step 1  Extract raw KLV data track from the video with ffmpeg
  Step 2  Parse MISB ST 0601 packets (klv_parser)
  Step 3  Compute per-frame ground footprints (geo_utils)
  Step 4  Export:
            <stem>_track.geojson      — platform flight path (LineString)
            <stem>_footprints.geojson — per-frame footprint polygons
            <stem>_metadata.csv       — full decoded metadata table
          Optionally:
            <stem>_frames/            — extracted JPEG keyframes
            <stem>_map.html           — interactive Folium map
"""

import csv
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from fmv_local.klv_parser import find_klv_packets
from fmv_local.geo_utils import metadata_to_footprint, bbox


# ---------------------------------------------------------------------------
# KLV extraction via ffmpeg
# ---------------------------------------------------------------------------

def _probe_streams(video_path: str) -> list[dict]:
    cmd = [
        "ffprobe", "-v", "quiet",
        "-print_format", "json",
        "-show_streams", video_path,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return json.loads(result.stdout).get("streams", [])
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        return []


def extract_klv(video_path: str, klv_path: str) -> None:
    """Use ffmpeg to copy the KLV/data track to a raw binary file."""
    streams = _probe_streams(video_path)

    # Prefer a stream tagged explicitly as KLV; fall back to any data stream
    stream_index = None
    for s in streams:
        tag = s.get("codec_tag_string", "").strip()
        ctype = s.get("codec_type", "")
        if tag == "klv" or (ctype == "data" and stream_index is None):
            stream_index = s["index"]
            if tag == "klv":
                break

    stream_spec = f"0:{stream_index}" if stream_index is not None else "0:d:0"

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-map", stream_spec,
        "-c", "copy",
        "-f", "data",
        klv_path,
    ]
    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"ffmpeg failed (exit {result.returncode}):\n"
            + result.stderr.decode(errors="replace")
        )


# ---------------------------------------------------------------------------
# GeoJSON builders
# ---------------------------------------------------------------------------

def _ts_iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def build_track_geojson(packets: list[dict]) -> dict | None:
    coords = []
    for p in packets:
        lat, lon, alt = p.get("sensor_lat"), p.get("sensor_lon"), p.get("sensor_alt")
        if lat is None or lon is None:
            continue
        coord = [lon, lat]
        if alt is not None:
            coord.append(alt)
        coords.append(coord)

    if not coords:
        return None

    return {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {
                "description": "Platform track",
                "packet_count": len(packets),
                "point_count": len(coords),
            },
        }],
    }


def build_footprints_geojson(packets: list[dict]) -> dict:
    features = []
    for i, meta in enumerate(packets):
        corners = metadata_to_footprint(meta)
        if not corners or len(corners) != 4:
            continue

        ring = corners + [corners[0]]  # close polygon ring
        features.append({
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [ring]},
            "properties": {
                "frame_index": i,
                "timestamp": _ts_iso(meta.get("timestamp")),
                "platform_heading": meta.get("platform_heading"),
                "sensor_alt": meta.get("sensor_alt"),
                "slant_range": meta.get("slant_range"),
                "sensor_hfov": meta.get("sensor_hfov"),
                "sensor_vfov": meta.get("sensor_vfov"),
            },
        })

    return {"type": "FeatureCollection", "features": features}


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def write_metadata_csv(packets: list[dict], csv_path: str) -> None:
    if not packets:
        return
    fieldnames = sorted({k for p in packets for k in p})
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(packets)


# ---------------------------------------------------------------------------
# Optional: keyframe extraction
# ---------------------------------------------------------------------------

def extract_frames(video_path: str, packets: list[dict],
                   out_dir: str, every_n: int = 30) -> None:
    os.makedirs(out_dir, exist_ok=True)
    for i, p in enumerate(packets):
        if i % every_n != 0:
            continue
        ts = p.get("timestamp")
        if ts is None:
            continue
        out_file = os.path.join(out_dir, f"frame_{i:06d}.jpg")
        subprocess.run(
            ["ffmpeg", "-y", "-ss", str(ts), "-i", video_path,
             "-frames:v", "1", "-q:v", "2", out_file],
            capture_output=True,
        )


# ---------------------------------------------------------------------------
# Optional: interactive HTML map (requires folium)
# ---------------------------------------------------------------------------

def write_html_map(track_geojson: dict | None,
                   footprints_geojson: dict,
                   out_path: str) -> None:
    try:
        import folium
    except ImportError:
        print("  folium not installed — skipping HTML map (pip install folium)")
        return

    # Determine map centre from track or first footprint
    center = [0.0, 0.0]
    if track_geojson:
        coords = track_geojson["features"][0]["geometry"]["coordinates"]
        lats = [c[1] for c in coords]
        lons = [c[0] for c in coords]
        center = [sum(lats) / len(lats), sum(lons) / len(lons)]
    elif footprints_geojson["features"]:
        ring = footprints_geojson["features"][0]["geometry"]["coordinates"][0]
        center = [sum(c[1] for c in ring) / len(ring),
                  sum(c[0] for c in ring) / len(ring)]

    m = folium.Map(location=center, zoom_start=14,
                   tiles="CartoDB positron")

    if track_geojson:
        folium.GeoJson(
            track_geojson,
            name="Platform track",
            style_function=lambda _: {"color": "#e74c3c", "weight": 2},
        ).add_to(m)

    if footprints_geojson["features"]:
        folium.GeoJson(
            footprints_geojson,
            name="Frame footprints",
            style_function=lambda _: {
                "color": "#2980b9", "weight": 1,
                "fillColor": "#2980b9", "fillOpacity": 0.10,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["frame_index", "timestamp", "sensor_alt"],
                aliases=["Frame", "Time (UTC)", "Alt (m)"],
            ),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    m.save(out_path)


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def process_fmv(
    video_path: str,
    output_dir: str | None = None,
    extract_keyframes: bool = False,
    every_n_frames: int = 30,
    html_map: bool = False,
    keep_klv: bool = False,
) -> list[dict]:
    """
    Full FMV processing pipeline.

    Returns the list of parsed KLV metadata packets.
    """
    video_path = str(Path(video_path).resolve())
    stem = Path(video_path).stem
    if output_dir is None:
        output_dir = str(Path(video_path).parent)
    os.makedirs(output_dir, exist_ok=True)

    klv_path = os.path.join(output_dir, f"{stem}.klv")

    # -- Step 1: extract KLV ---------------------------------------------------
    print(f"[1/4] Extracting KLV data track …")
    try:
        extract_klv(video_path, klv_path)
    except RuntimeError as e:
        print(f"  ERROR: {e}")
        sys.exit(1)

    # -- Step 2: parse MISB ST 0601 --------------------------------------------
    print("[2/4] Parsing MISB ST 0601 packets …")
    with open(klv_path, "rb") as f:
        raw = f.read()
    packets = find_klv_packets(raw)
    print(f"  {len(packets)} packets found")

    if not packets:
        print("  No KLV packets found. Verify this is a STANAG 4609 / MISB FMV file.")
        sys.exit(1)

    # -- Step 3: build outputs -------------------------------------------------
    print("[3/4] Generating geospatial outputs …")

    track = build_track_geojson(packets)
    if track:
        p = os.path.join(output_dir, f"{stem}_track.geojson")
        with open(p, "w") as f:
            json.dump(track, f, indent=2)
        n = len(track["features"][0]["geometry"]["coordinates"])
        print(f"  Track   → {p}  ({n} pts)")
    else:
        print("  Track   — no sensor positions in metadata")

    footprints = build_footprints_geojson(packets)
    n_fp = len(footprints["features"])
    if n_fp:
        p = os.path.join(output_dir, f"{stem}_footprints.geojson")
        with open(p, "w") as f:
            json.dump(footprints, f, indent=2)
        print(f"  Footprints → {p}  ({n_fp} polygons)")
    else:
        print("  Footprints — insufficient sensor / FOV metadata")

    csv_path = os.path.join(output_dir, f"{stem}_metadata.csv")
    write_metadata_csv(packets, csv_path)
    print(f"  Metadata → {csv_path}")

    if html_map:
        map_path = os.path.join(output_dir, f"{stem}_map.html")
        write_html_map(track, footprints, map_path)
        print(f"  Map     → {map_path}")

    # -- Step 4: optional frame extraction ------------------------------------
    if extract_keyframes:
        print(f"[4/4] Extracting keyframes (1 per {every_n_frames} packets) …")
        frames_dir = os.path.join(output_dir, f"{stem}_frames")
        extract_frames(video_path, packets, frames_dir, every_n=every_n_frames)
        print(f"  Frames → {frames_dir}/")
    else:
        print("[4/4] Frame extraction skipped  (use --frames to enable)")

    if not keep_klv and os.path.exists(klv_path):
        os.remove(klv_path)

    print("\nDone.")
    return packets

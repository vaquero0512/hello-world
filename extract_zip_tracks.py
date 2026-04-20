import zipfile
import os
import json
import hashlib
from datetime import datetime


def compute_sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_zip_and_track(zip_path, output_dir="extracted", manifest_path="manifest.json"):
    """
    Extracts all files from a ZIP archive and records metadata for each
    extracted file in a JSON manifest (name, size, sha256, extraction time).
    """
    os.makedirs(output_dir, exist_ok=True)

    if not zipfile.is_zipfile(zip_path):
        raise ValueError(f"{zip_path} is not a valid ZIP file")

    manifest = {
        "source_zip": os.path.abspath(zip_path),
        "extracted_at": datetime.utcnow().isoformat() + "Z",
        "output_dir": os.path.abspath(output_dir),
        "files": [],
    }

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue

            dest = os.path.join(output_dir, info.filename)
            os.makedirs(os.path.dirname(dest), exist_ok=True)

            zf.extract(info, output_dir)

            entry = {
                "name": info.filename,
                "size_bytes": info.file_size,
                "compressed_bytes": info.compress_size,
                "sha256": compute_sha256(dest),
                "extracted_path": os.path.abspath(dest),
            }
            manifest["files"].append(entry)
            print(f"  extracted: {info.filename}  ({info.file_size} bytes)")

    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2)

    print(f"\nTotal files extracted: {len(manifest['files'])}")
    print(f"Manifest saved to: {manifest_path}")
    return manifest


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python extract_zip_tracks.py <file.zip> [output_dir] [manifest.json]")
        sys.exit(1)

    zip_file = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "extracted"
    manifest_file = sys.argv[3] if len(sys.argv) > 3 else "manifest.json"

    extract_zip_and_track(zip_file, out_dir, manifest_file)

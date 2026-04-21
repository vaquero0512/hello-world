"""Ingestor for drone/UAV orthomosaic imagery.

Drone orthomosaics are typically delivered as:
  - Single GeoTIFF ortomosaico (output from Pix4D, DroneDeploy, ODM, Agisoft, etc.)
  - Optional: sidecar .xml or .json with project metadata
  - Optionally a thumbnail .jpg/.png

The scene_id is derived from the filename + modification date to ensure uniqueness.
"""
from __future__ import annotations

import glob
import json
import logging
import os
import re
from datetime import datetime, timezone

from base_ingestor import BaseIngestor, ImageRecord

logger = logging.getLogger(__name__)

# Common suffixes output by drone processing software
DRONE_TIFF_PATTERNS = [
    "*_orthomosaic*.tif",
    "*_ortho*.tif",
    "*_orthophoto*.tif",
    "*ortomosaico*.tif",
    "*_dsm*.tif",         # Digital Surface Model
    "*_dem*.tif",         # Digital Elevation Model
    "*_chm*.tif",         # Canopy Height Model
    "odm_orthophoto.tif", # OpenDroneMap default output
]

# Fallback: any GeoTIFF that doesn't match known satellite patterns
EXCLUDE_PATTERNS = re.compile(r"(sentinel|S1_|S2_|perusat|PHR|SPOT|LANDSAT)", re.I)


class DroneIngestor(BaseIngestor):
    SOURCE = "drone"

    def __init__(self, *args, sensor: str = "RGB-UAV",
                 flight_altitude_m: float | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.sensor = sensor
        self.flight_altitude_m = flight_altitude_m

    def scan(self, root_dir: str) -> list[ImageRecord]:
        records: list[ImageRecord] = []
        found_files: set[str] = set()

        # First pass: use known drone patterns
        for pattern in DRONE_TIFF_PATTERNS:
            for ext in (pattern, pattern.replace(".tif", ".TIF")):
                for f in glob.glob(os.path.join(root_dir, "**", ext), recursive=True):
                    found_files.add(os.path.abspath(f))

        # Second pass: any .tif not matching satellite patterns
        for f in glob.glob(os.path.join(root_dir, "**", "*.tif"), recursive=True):
            if not EXCLUDE_PATTERNS.search(os.path.basename(f)):
                found_files.add(os.path.abspath(f))
        for f in glob.glob(os.path.join(root_dir, "**", "*.TIF"), recursive=True):
            if not EXCLUDE_PATTERNS.search(os.path.basename(f)):
                found_files.add(os.path.abspath(f))

        logger.info("Found %d drone GeoTIFF files under %s", len(found_files), root_dir)

        for tif in sorted(found_files):
            try:
                rec = self._parse_tiff(tif)
                if rec:
                    records.append(rec)
            except Exception as exc:
                logger.warning("Skipping %s: %s", tif, exc)
        return records

    def _parse_tiff(self, tif_path: str) -> ImageRecord | None:
        from osgeo import gdal
        gdal.UseExceptions()
        ds = gdal.Open(tif_path)
        if ds is None:
            return None

        footprint_wkt, epsg = self.geotiff_footprint(tif_path)

        # Estimate GSD from pixel size
        gt = ds.GetGeoTransform()
        gsd_m = self._estimate_gsd(gt, epsg)

        nbands = ds.RasterCount
        bands = self._infer_bands(tif_path, nbands, ds)

        acq_date = self._get_acquisition_date(tif_path, ds)
        scene_id = self._make_scene_id(tif_path, acq_date)
        metadata = self._collect_metadata(tif_path, ds, gsd_m)

        thumbnail = self._find_thumbnail(tif_path)

        return ImageRecord(
            source=self.SOURCE,
            sensor=self.sensor,
            scene_id=scene_id,
            acquisition_date=acq_date,
            processing_level="ORTHO",
            resolution_m=round(gsd_m, 4) if gsd_m else None,
            bands=bands,
            epsg_code=epsg,
            footprint_wkt=footprint_wkt,
            file_path=tif_path,
            thumbnail_path=thumbnail,
            file_size_mb=self.file_size_mb(tif_path),
            metadata=metadata,
            tags=self._infer_tags(tif_path, nbands),
        )

    # ---- helpers ----

    def _estimate_gsd(self, gt, epsg: int) -> float | None:
        """Pixel size in meters. GeoTIFFs may be in degrees (EPSG:4326) or meters."""
        pixel_size = abs(gt[1])
        if epsg == 4326 or pixel_size < 0.01:
            # Convert degrees to meters (rough: 1° ≈ 111 km)
            return pixel_size * 111_000
        return pixel_size  # already in metres

    def _infer_bands(self, path: str, nbands: int, ds) -> list[str]:
        name = os.path.basename(path).lower()
        if "dsm" in name or "dem" in name or "chm" in name:
            return ["elevation"]
        if nbands == 1:
            return ["gray"]
        if nbands == 3:
            return ["R", "G", "B"]
        if nbands == 4:
            return ["R", "G", "B", "A"] if "rgb" in name else ["R", "G", "B", "NIR"]
        if nbands == 5:
            return ["R", "G", "B", "RE", "NIR"]  # Micasense RedEdge
        return [f"Band{i+1}" for i in range(nbands)]

    def _get_acquisition_date(self, path: str, ds) -> datetime:
        # 1. EXIF-style metadata inside GeoTIFF
        metadata = ds.GetMetadata()
        for key in ("TIFFTAG_DATETIME", "EXIF_DateTimeOriginal",
                    "date", "acquisition_date"):
            val = metadata.get(key, "")
            if val:
                for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S",
                            "%Y-%m-%dT%H:%M:%S"):
                    try:
                        return datetime.strptime(val, fmt).replace(tzinfo=timezone.utc)
                    except ValueError:
                        pass

        # 2. Sidecar JSON from Pix4D/ODM
        base = os.path.splitext(path)[0]
        for ext in (".json", "_report.json", "_metadata.json"):
            json_path = base + ext
            if os.path.exists(json_path):
                with open(json_path) as f:
                    data = json.load(f)
                for key in ("date", "acquisition_date", "flight_date", "created_at"):
                    if key in data:
                        m = re.search(r"\d{4}-\d{2}-\d{2}", str(data[key]))
                        if m:
                            return datetime.strptime(m.group(), "%Y-%m-%d").replace(
                                tzinfo=timezone.utc)

        # 3. Date from filename  e.g. 20240315_ortho.tif
        m = re.search(r"(\d{8})", os.path.basename(path))
        if m:
            try:
                return datetime.strptime(m.group(1), "%Y%m%d").replace(tzinfo=timezone.utc)
            except ValueError:
                pass

        # 4. File modification time
        mtime = os.path.getmtime(path)
        return datetime.fromtimestamp(mtime, tz=timezone.utc)

    def _make_scene_id(self, path: str, acq_date: datetime) -> str:
        stem = os.path.splitext(os.path.basename(path))[0]
        date_str = acq_date.strftime("%Y%m%d")
        return f"DRONE_{date_str}_{stem}"[:255]

    def _collect_metadata(self, path: str, ds, gsd_m: float | None) -> dict:
        tif_meta = ds.GetMetadata()
        meta = {
            "gdal_driver": ds.GetDriver().ShortName,
            "raster_width": ds.RasterXSize,
            "raster_height": ds.RasterYSize,
            "bands_count": ds.RasterCount,
        }
        if gsd_m:
            meta["gsd_m"] = round(gsd_m, 4)
        if self.flight_altitude_m:
            meta["flight_altitude_m"] = self.flight_altitude_m
        for k, v in tif_meta.items():
            if k.startswith("EXIF_") or k.startswith("TIFFTAG_"):
                meta[k] = v
        return meta

    def _find_thumbnail(self, tif_path: str) -> str | None:
        base = os.path.splitext(tif_path)[0]
        for ext in (".jpg", ".jpeg", ".png", "_preview.jpg"):
            if os.path.exists(base + ext):
                return base + ext
        # Look for any preview in the same directory
        parent = os.path.dirname(tif_path)
        for pat in ("preview*.jpg", "thumbnail*.jpg", "*.png"):
            files = glob.glob(os.path.join(parent, pat))
            if files:
                return files[0]
        return None

    def _infer_tags(self, path: str, nbands: int) -> list[str]:
        name = os.path.basename(path).lower()
        tags = ["drone", "uav", "ortho"]
        if "dsm" in name:
            tags.append("DSM")
        if "dem" in name:
            tags.append("DEM")
        if "chm" in name:
            tags.append("CHM")
        if nbands >= 4:
            tags.append("multispectral")
        return tags

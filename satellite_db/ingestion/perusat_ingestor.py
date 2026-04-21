"""Ingestor for PeruSAT-1 imagery (CONIDA).

PeruSAT-1 delivers products similar to SPOT/Pléiades:
  - GeoTIFF pansharpened or multispectral
  - XML metadata file alongside the TIFF
  - Typical structure:
      DS_PHR1A_<id>/
          IMG_PHR1A_MS_<id>/
              DIM_<id>.XML          <- metadata
              IMG_<id>_R1C1.TIF     <- image tile
          PREVIEW_<id>.JPG
"""
from __future__ import annotations

import glob
import logging
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from base_ingestor import BaseIngestor, ImageRecord

logger = logging.getLogger(__name__)


class PeruSat1Ingestor(BaseIngestor):
    SOURCE = "perusat1"

    # PeruSAT-1 uses the same DIM_ XML format as SPOT/Pléiades (Airbus)
    # Bands: PAN (0.5 m), MS: R, G, B, NIR (2 m) -> pan-sharpened to 0.5 m

    def scan(self, root_dir: str) -> list[ImageRecord]:
        records: list[ImageRecord] = []
        # Look for DIM_*.XML metadata files recursively
        dim_files = glob.glob(os.path.join(root_dir, "**", "DIM_*.XML"), recursive=True)
        if not dim_files:
            # Also accept plain GeoTIFF delivery without standard DIM structure
            dim_files = glob.glob(os.path.join(root_dir, "**", "*.xml"), recursive=True)

        logger.info("Found %d PeruSAT-1 metadata files under %s", len(dim_files), root_dir)

        for xml_path in dim_files:
            try:
                rec = self._parse_dim(xml_path)
                if rec:
                    records.append(rec)
            except Exception as exc:
                logger.warning("Skipping %s: %s", xml_path, exc)

        # If no XML found, fall back to bare GeoTIFFs
        if not records:
            tif_files = glob.glob(os.path.join(root_dir, "**", "*.tif"), recursive=True)
            tif_files += glob.glob(os.path.join(root_dir, "**", "*.TIF"), recursive=True)
            for tif in tif_files:
                try:
                    rec = self._parse_geotiff_only(tif)
                    if rec:
                        records.append(rec)
                except Exception as exc:
                    logger.warning("Skipping %s: %s", tif, exc)

        return records

    # ---- XML-based parsing (Airbus/DIM format) ----

    def _parse_dim(self, xml_path: str) -> ImageRecord | None:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        # Try to identify it as a PeruSAT/Airbus product
        instrument = self._text(root, ".//INSTRUMENT") or ""
        mission    = self._text(root, ".//MISSION") or ""
        if not any(k in (instrument + mission).upper()
                   for k in ("PERUSAT", "PHR", "SPOT", "PERU")):
            return None  # not a PeruSAT product

        scene_id = (
            self._text(root, ".//DATASET_NAME") or
            self._text(root, ".//SCENE_ID") or
            os.path.splitext(os.path.basename(xml_path))[0]
        )

        # Acquisition date
        acq_raw = (self._text(root, ".//IMAGING_DATE") or
                   self._text(root, ".//ACQUISITION_DATE") or "")
        acq_time = self._text(root, ".//IMAGING_TIME") or "00:00:00"
        acquisition_date = self._parse_datetime(acq_raw, acq_time)

        # Processing level
        level = (self._text(root, ".//PROCESSING_LEVEL") or
                 self._text(root, ".//DATASET_TYPE") or "L1A")

        # Cloud cover
        cloud_str = self._text(root, ".//CLOUD_COVERAGE")
        cloud_pct = float(cloud_str) if cloud_str else None

        # Resolution
        res_str = self._text(root, ".//PIXEL_SIZE_X") or self._text(root, ".//RESOLUTION")
        resolution_m = float(res_str) if res_str else 0.7

        # Footprint from BOUNDING_BOX or polygon vertices
        footprint_wkt = self._extract_footprint(root)
        if not footprint_wkt:
            return None

        # Locate the corresponding image file
        img_dir = os.path.dirname(xml_path)
        tif = self._find_image_file(img_dir, root)
        if not tif:
            tif = img_dir  # use dir as fallback path

        # Bands
        bands = self._extract_bands(root)

        return ImageRecord(
            source=self.SOURCE,
            sensor=instrument or "PeruSAT-1",
            scene_id=scene_id,
            acquisition_date=acquisition_date,
            processing_level=level,
            resolution_m=resolution_m,
            cloud_cover_pct=cloud_pct,
            bands=bands,
            epsg_code=4326,
            footprint_wkt=footprint_wkt,
            file_path=tif,
            file_size_mb=self.file_size_mb(tif) if os.path.isfile(tif) else None,
            metadata={
                "xml_path": xml_path,
                "mission": mission,
                "instrument": instrument,
            },
            tags=["perusat1", level.lower()],
        )

    def _extract_footprint(self, root) -> str | None:
        # Airbus products expose a bounding box
        min_lon = self._text(root, ".//Dataset_Extent/Vertex[1]/LON") or \
                  self._text(root, ".//CORNER_LON_UL")
        # Try polygon vertices (4 corners)
        vertices = root.findall(".//Dataset_Extent/Vertex") or \
                   root.findall(".//Vertex")
        if len(vertices) >= 4:
            pts = []
            for v in vertices:
                lon = v.findtext("LON") or v.findtext("LONGITUDE")
                lat = v.findtext("LAT") or v.findtext("LATITUDE")
                if lon and lat:
                    pts.append((float(lon), float(lat)))
            if len(pts) >= 4:
                ring = pts + [pts[0]]
                coord_str = ", ".join(f"{x} {y}" for x, y in ring)
                return f"POLYGON(({coord_str}))"

        # Fallback: simple bbox
        lons = [self._text(root, f".//CORNER_LON_{c}") for c in ("UL","UR","LR","LL")]
        lats = [self._text(root, f".//CORNER_LAT_{c}") for c in ("UL","UR","LR","LL")]
        if all(lons) and all(lats):
            pts = list(zip([float(x) for x in lons], [float(y) for y in lats]))
            ring = pts + [pts[0]]
            coord_str = ", ".join(f"{x} {y}" for x, y in ring)
            return f"POLYGON(({coord_str}))"
        return None

    def _find_image_file(self, img_dir: str, root) -> str | None:
        # Try DATA_FILE_PATH element
        rel_path = self._text(root, ".//Data_Access/Data_File/DATA_FILE_PATH")
        if rel_path:
            candidate = os.path.join(os.path.dirname(img_dir), rel_path)
            if os.path.exists(candidate):
                return candidate

        for ext in ("*.TIF", "*.tif", "*.JP2", "*.jp2"):
            files = glob.glob(os.path.join(img_dir, ext))
            if files:
                return files[0]
        return None

    def _extract_bands(self, root) -> list[str]:
        band_els = root.findall(".//Band_Display_Order/BAND_NAME") or \
                   root.findall(".//Radiometry/Spectral_Bands/Band")
        if band_els:
            return [el.text.strip() for el in band_els if el.text]
        return ["PAN"] if "PAN" in (self._text(root, ".//SPECTRAL_PROCESSING") or "") \
               else ["R", "G", "B", "NIR"]

    # ---- GeoTIFF-only fallback ----

    def _parse_geotiff_only(self, tif_path: str) -> ImageRecord | None:
        from osgeo import gdal
        gdal.UseExceptions()
        ds = gdal.Open(tif_path)
        if ds is None:
            return None

        footprint_wkt, epsg = self.geotiff_footprint(tif_path)
        acq_date = self._date_from_filename(tif_path) or datetime.now(timezone.utc)
        scene_id = os.path.splitext(os.path.basename(tif_path))[0]
        nbands = ds.RasterCount

        return ImageRecord(
            source=self.SOURCE,
            sensor="PeruSAT-1",
            scene_id=scene_id,
            acquisition_date=acq_date,
            processing_level="ORTHO",
            resolution_m=0.7,
            bands=["PAN"] if nbands == 1 else ["R", "G", "B", "NIR"][:nbands],
            epsg_code=epsg,
            footprint_wkt=footprint_wkt,
            file_path=tif_path,
            file_size_mb=self.file_size_mb(tif_path),
            metadata={"source_file": tif_path, "bands_count": nbands},
            tags=["perusat1", "geotiff"],
        )

    # ---- small helpers ----

    def _text(self, root, xpath: str) -> str | None:
        el = root.find(xpath)
        return el.text.strip() if el is not None and el.text else None

    def _parse_datetime(self, date_str: str, time_str: str) -> datetime:
        raw = f"{date_str}T{time_str}"
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%d/%m/%YT%H:%M:%S"):
            try:
                return datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        return datetime.now(timezone.utc)

    def _date_from_filename(self, path: str) -> datetime | None:
        m = re.search(r"(\d{8})", os.path.basename(path))
        if m:
            try:
                return datetime.strptime(m.group(1), "%Y%m%d").replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        return None

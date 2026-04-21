"""Ingestor for Sentinel-1 and Sentinel-2 imagery.

Sentinel-2 L1C/L2A products come as .SAFE directories.
Sentinel-1 GRD products also use .SAFE directories.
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


# ---------------------------------------------------------------------------
# Sentinel-2 ingestor  (.SAFE directory structure)
# ---------------------------------------------------------------------------
class Sentinel2Ingestor(BaseIngestor):
    SOURCE = "sentinel2"

    def scan(self, root_dir: str) -> list[ImageRecord]:
        records: list[ImageRecord] = []
        safe_dirs = glob.glob(os.path.join(root_dir, "**", "*.SAFE"), recursive=True)
        logger.info("Found %d .SAFE directories under %s", len(safe_dirs), root_dir)

        for safe_dir in safe_dirs:
            try:
                rec = self._parse_safe(safe_dir)
                if rec:
                    records.append(rec)
            except Exception as exc:
                logger.warning("Skipping %s: %s", safe_dir, exc)
        return records

    def _parse_safe(self, safe_dir: str) -> ImageRecord | None:
        # Locate the main MTD_MSIL*.xml file
        mtd_files = glob.glob(os.path.join(safe_dir, "MTD_MSI*.xml"))
        if not mtd_files:
            logger.warning("No MTD_MSI*.xml in %s", safe_dir)
            return None
        mtd_path = mtd_files[0]

        tree = ET.parse(mtd_path)
        root = tree.getroot()
        ns = self._get_namespace(root)

        # Scene-level metadata
        scene_id = os.path.basename(safe_dir).replace(".SAFE", "")
        proc_level = self._find_text(root, ns, "PROCESSING_LEVEL") or "L1C"
        sensing_time = self._find_text(root, ns, "SENSING_TIME") or ""
        cloud_pct_str = self._find_text(root, ns, "Cloud_Coverage_Assessment") or "0"
        cloud_pct = float(cloud_pct_str) if cloud_pct_str else None

        acquisition_date = self._parse_sensing_time(sensing_time)

        # Footprint from EXT_POS_LIST or from GeoTIFF bands
        footprint_wkt = self._extract_footprint(root, ns, safe_dir)
        if footprint_wkt is None:
            logger.warning("Cannot extract footprint for %s", scene_id)
            return None

        # Locate the main true-colour composite or B04 as representative file
        main_file = self._find_main_file(safe_dir)
        size_mb = self.file_size_mb(main_file) if main_file else None

        bands = self._extract_bands(root, ns)

        return ImageRecord(
            source=self.SOURCE,
            sensor="MSI",
            scene_id=scene_id,
            acquisition_date=acquisition_date,
            processing_level=proc_level,
            resolution_m=10.0,
            cloud_cover_pct=cloud_pct,
            bands=bands,
            epsg_code=4326,
            footprint_wkt=footprint_wkt,
            file_path=main_file or safe_dir,
            file_size_mb=size_mb,
            metadata={
                "safe_dir": safe_dir,
                "mtd_path": mtd_path,
                "sensing_time": sensing_time,
            },
            tags=["sentinel2", proc_level.lower()],
        )

    # ---- helpers ----

    def _get_namespace(self, root) -> str:
        m = re.match(r"\{(.+?)\}", root.tag)
        return f"{{{m.group(1)}}}" if m else ""

    def _find_text(self, root, ns: str, tag: str) -> str | None:
        el = root.find(f".//{ns}{tag}")
        if el is None:
            el = root.find(f".//{tag}")
        return el.text.strip() if el is not None and el.text else None

    def _parse_sensing_time(self, raw: str) -> datetime:
        for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ",
                    "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        return datetime.now(timezone.utc)

    def _extract_footprint(self, root, ns: str, safe_dir: str) -> str | None:
        # Try EXT_POS_LIST (space-separated lat lon pairs)
        pos_el = root.find(f".//{ns}EXT_POS_LIST") or root.find(".//EXT_POS_LIST")
        if pos_el is not None and pos_el.text:
            coords = pos_el.text.strip().split()
            pairs = [(float(coords[i+1]), float(coords[i]))   # lon, lat
                     for i in range(0, len(coords) - 1, 2)]
            if pairs:
                ring = pairs + [pairs[0]]
                coord_str = ", ".join(f"{lon} {lat}" for lon, lat in ring)
                return f"POLYGON(({coord_str}))"

        # Fallback: derive bbox from any B04 GeoTIFF
        tif = glob.glob(os.path.join(safe_dir, "**", "*B04*.jp2"), recursive=True)
        if not tif:
            tif = glob.glob(os.path.join(safe_dir, "**", "*.jp2"), recursive=True)
        if tif:
            try:
                wkt, _ = self.geotiff_footprint(tif[0])
                return wkt
            except Exception:
                pass
        return None

    def _find_main_file(self, safe_dir: str) -> str | None:
        # Prefer 10m TCI (true color image) for visualisation
        for pattern in ["*TCI*10m*.jp2", "*TCI*.jp2", "*B04*10m*.jp2", "*B04*.jp2"]:
            files = glob.glob(os.path.join(safe_dir, "**", pattern), recursive=True)
            if files:
                return files[0]
        return safe_dir

    def _extract_bands(self, root, ns: str) -> list[str]:
        band_els = root.findall(f".//{ns}BAND_NAME") or root.findall(".//BAND_NAME")
        if band_els:
            return [el.text for el in band_els if el.text]
        return ["B02", "B03", "B04", "B08", "B11", "B12"]


# ---------------------------------------------------------------------------
# Sentinel-1 ingestor  (.SAFE directory structure)
# ---------------------------------------------------------------------------
class Sentinel1Ingestor(BaseIngestor):
    SOURCE = "sentinel1"

    def scan(self, root_dir: str) -> list[ImageRecord]:
        records: list[ImageRecord] = []
        safe_dirs = glob.glob(os.path.join(root_dir, "**", "S1*.SAFE"), recursive=True)
        logger.info("Found %d S1 .SAFE directories", len(safe_dirs))

        for safe_dir in safe_dirs:
            try:
                rec = self._parse_s1(safe_dir)
                if rec:
                    records.append(rec)
            except Exception as exc:
                logger.warning("Skipping %s: %s", safe_dir, exc)
        return records

    def _parse_s1(self, safe_dir: str) -> ImageRecord | None:
        manifest = os.path.join(safe_dir, "manifest.safe")
        if not os.path.exists(manifest):
            return None

        tree = ET.parse(manifest)
        root = tree.getroot()

        scene_id = os.path.basename(safe_dir).replace(".SAFE", "")
        acquisition_date = self._parse_date_from_name(scene_id)
        footprint_wkt = self._footprint_from_manifest(root, safe_dir)
        if not footprint_wkt:
            return None

        tiff_files = glob.glob(os.path.join(safe_dir, "measurement", "*.tiff"))
        main_file = tiff_files[0] if tiff_files else safe_dir

        # Determine polarisation from filename: VV, VH, HH, HV
        pols = list({re.search(r"[vh]{2}", os.path.basename(f), re.I).group().upper()
                     for f in tiff_files
                     if re.search(r"[vh]{2}", os.path.basename(f), re.I)})

        return ImageRecord(
            source=self.SOURCE,
            sensor="SAR-C",
            scene_id=scene_id,
            acquisition_date=acquisition_date,
            processing_level="L1",
            resolution_m=10.0,
            bands=pols or ["VV", "VH"],
            footprint_wkt=footprint_wkt,
            file_path=main_file,
            metadata={"safe_dir": safe_dir, "polarisation": pols},
            tags=["sentinel1", "SAR"],
        )

    def _parse_date_from_name(self, name: str) -> datetime:
        # S1A_IW_GRDH_1SDV_20230415T...
        m = re.search(r"(\d{8})T(\d{6})", name)
        if m:
            return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(
                tzinfo=timezone.utc)
        return datetime.now(timezone.utc)

    def _footprint_from_manifest(self, root, safe_dir: str) -> str | None:
        # Look for gml:coordinates or gml:posList in manifest
        for tag in ["coordinates", "posList"]:
            el = root.find(f".//{{{tag}}}")  # simplified; real manifest uses gml NS
            if el is not None and el.text:
                break

        # Alternative: find any GeoTIFF measurement file
        tiffs = glob.glob(os.path.join(safe_dir, "measurement", "*.tiff"))
        if tiffs:
            try:
                wkt, _ = self.geotiff_footprint(tiffs[0])
                return wkt
            except Exception:
                pass
        return None

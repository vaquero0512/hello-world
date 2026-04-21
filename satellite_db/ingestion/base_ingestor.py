"""Base class for all satellite imagery ingestors."""
from __future__ import annotations

import hashlib
import logging
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import psycopg2
import psycopg2.extras

logger = logging.getLogger(__name__)


@dataclass
class ImageRecord:
    """Normalized image record ready to be inserted into the DB."""
    source: str                          # sentinel1 | sentinel2 | perusat1 | drone | other
    file_path: str
    footprint_wkt: str                   # WKT POLYGON in EPSG:4326
    acquisition_date: datetime
    sensor: Optional[str] = None
    scene_id: Optional[str] = None
    processing_level: Optional[str] = None
    resolution_m: Optional[float] = None
    cloud_cover_pct: Optional[float] = None
    bands: list[str] = field(default_factory=list)
    epsg_code: int = 4326
    thumbnail_path: Optional[str] = None
    file_size_mb: Optional[float] = None
    checksum_md5: Optional[str] = None
    metadata: dict = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    project_name: Optional[str] = None
    operator: Optional[str] = None


class BaseIngestor(ABC):
    """Abstract base for imagery ingestors."""

    SOURCE: str = "other"

    def __init__(self, db_conn_str: str, project_name: str | None = None,
                 operator: str | None = None, dry_run: bool = False):
        self.db_conn_str = db_conn_str
        self.project_name = project_name
        self.operator = operator
        self.dry_run = dry_run

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------
    @abstractmethod
    def scan(self, root_dir: str) -> list[ImageRecord]:
        """Scan root_dir and return a list of ImageRecord objects."""

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------
    def ingest(self, root_dir: str) -> dict:
        """Scan directory and insert records into PostGIS."""
        records = self.scan(root_dir)
        stats = {"found": len(records), "inserted": 0, "skipped": 0, "failed": 0}

        if self.dry_run:
            logger.info("[DRY-RUN] Would insert %d records", len(records))
            return stats

        conn = psycopg2.connect(self.db_conn_str)
        try:
            with conn:
                for rec in records:
                    result = self._upsert(conn, rec)
                    stats[result] += 1
            self._write_log(conn, stats)
            conn.commit()
        finally:
            conn.close()

        logger.info("Ingestion complete: %s", stats)
        return stats

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _upsert(self, conn, rec: ImageRecord) -> str:
        sql = """
        INSERT INTO public.satellite_images (
            source, sensor, scene_id, acquisition_date, processing_level,
            resolution_m, cloud_cover_pct, bands, epsg_code,
            footprint, file_path, thumbnail_path, file_size_mb, checksum_md5,
            metadata, tags, project_name, operator
        ) VALUES (
            %(source)s, %(sensor)s, %(scene_id)s, %(acquisition_date)s,
            %(processing_level)s, %(resolution_m)s, %(cloud_cover_pct)s,
            %(bands)s, %(epsg_code)s,
            ST_GeomFromText(%(footprint_wkt)s, 4326),
            %(file_path)s, %(thumbnail_path)s, %(file_size_mb)s, %(checksum_md5)s,
            %(metadata)s, %(tags)s, %(project_name)s, %(operator)s
        )
        ON CONFLICT (scene_id) DO UPDATE SET
            file_path        = EXCLUDED.file_path,
            processing_level = EXCLUDED.processing_level,
            cloud_cover_pct  = EXCLUDED.cloud_cover_pct,
            metadata         = EXCLUDED.metadata,
            updated_at       = NOW()
        """
        try:
            with conn.cursor() as cur:
                cur.execute(sql, {
                    "source": rec.source,
                    "sensor": rec.sensor,
                    "scene_id": rec.scene_id,
                    "acquisition_date": rec.acquisition_date,
                    "processing_level": rec.processing_level,
                    "resolution_m": rec.resolution_m,
                    "cloud_cover_pct": rec.cloud_cover_pct,
                    "bands": rec.bands or [],
                    "epsg_code": rec.epsg_code,
                    "footprint_wkt": rec.footprint_wkt,
                    "file_path": rec.file_path,
                    "thumbnail_path": rec.thumbnail_path,
                    "file_size_mb": rec.file_size_mb,
                    "checksum_md5": rec.checksum_md5,
                    "metadata": psycopg2.extras.Json(rec.metadata),
                    "tags": rec.tags or [],
                    "project_name": rec.project_name or self.project_name,
                    "operator": rec.operator or self.operator,
                })
            return "inserted"
        except psycopg2.errors.UniqueViolation:
            conn.rollback()
            return "skipped"
        except Exception as exc:
            conn.rollback()
            logger.error("Failed to insert %s: %s", rec.file_path, exc)
            return "failed"

    def _write_log(self, conn, stats: dict) -> None:
        sql = """
        INSERT INTO public.ingestion_log
            (source, files_found, files_inserted, files_skipped, files_failed)
        VALUES (%(source)s, %(found)s, %(inserted)s, %(skipped)s, %(failed)s)
        """
        with conn.cursor() as cur:
            cur.execute(sql, {"source": self.SOURCE, **stats})

    # ------------------------------------------------------------------
    # Utility methods available to subclasses
    # ------------------------------------------------------------------
    @staticmethod
    def file_size_mb(path: str) -> float | None:
        try:
            return round(os.path.getsize(path) / (1024 ** 2), 3)
        except OSError:
            return None

    @staticmethod
    def md5(path: str, chunk: int = 1 << 20) -> str | None:
        try:
            h = hashlib.md5()
            with open(path, "rb") as f:
                for block in iter(lambda: f.read(chunk), b""):
                    h.update(block)
            return h.hexdigest()
        except OSError:
            return None

    @staticmethod
    def bbox_to_wkt(min_lon: float, min_lat: float,
                    max_lon: float, max_lat: float) -> str:
        return (
            f"POLYGON(({min_lon} {min_lat}, {max_lon} {min_lat}, "
            f"{max_lon} {max_lat}, {min_lon} {max_lat}, {min_lon} {min_lat}))"
        )

    @staticmethod
    def geotiff_footprint(path: str) -> tuple[str, int]:
        """Return (footprint_wkt_4326, original_epsg) for any GeoTIFF/raster."""
        from osgeo import gdal, osr
        gdal.UseExceptions()
        ds = gdal.Open(path)
        if ds is None:
            raise ValueError(f"Cannot open raster: {path}")
        gt = ds.GetGeoTransform()
        cols, rows = ds.RasterXSize, ds.RasterYSize
        srs = osr.SpatialReference(wkt=ds.GetProjection())
        epsg = int(srs.GetAttrValue("AUTHORITY", 1) or 4326)

        # Corner coordinates in native CRS
        corners_native = [
            (gt[0],                    gt[3]),
            (gt[0] + cols * gt[1],     gt[3]),
            (gt[0] + cols * gt[1],     gt[3] + rows * gt[5]),
            (gt[0],                    gt[3] + rows * gt[5]),
        ]

        # Reproject to EPSG:4326 if needed
        if epsg != 4326:
            wgs84 = osr.SpatialReference()
            wgs84.ImportFromEPSG(4326)
            transform = osr.CoordinateTransformation(srs, wgs84)
            corners_4326 = [transform.TransformPoint(x, y)[:2] for x, y in corners_native]
        else:
            corners_4326 = corners_native

        ring = corners_4326 + [corners_4326[0]]
        coords = ", ".join(f"{lon} {lat}" for lon, lat in ring)
        return f"POLYGON(({coords}))", epsg

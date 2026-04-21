"""PostGIS connection manager for the Satellite Loader plugin."""
from __future__ import annotations

import json
import logging
from typing import Optional

import psycopg2
import psycopg2.extras

logger = logging.getLogger(__name__)


class DBConnection:
    """Thin wrapper around a psycopg2 connection to the satellite_imagery DB."""

    def __init__(self, host: str, port: int, dbname: str,
                 user: str, password: str, sslmode: str = "prefer"):
        self.params = dict(
            host=host, port=port, dbname=dbname,
            user=user, password=password, sslmode=sslmode,
        )
        self._conn: Optional[psycopg2.extensions.connection] = None

    # ------------------------------------------------------------------ #
    # Connection lifecycle
    # ------------------------------------------------------------------ #
    def connect(self) -> bool:
        try:
            self._conn = psycopg2.connect(**self.params)
            self._conn.autocommit = True
            return True
        except psycopg2.Error as e:
            logger.error("DB connect error: %s", e)
            return False

    def disconnect(self) -> None:
        if self._conn and not self._conn.closed:
            self._conn.close()
        self._conn = None

    @property
    def is_connected(self) -> bool:
        return bool(self._conn and not self._conn.closed)

    def test(self) -> tuple[bool, str]:
        """Return (ok, message) suitable for showing in the UI."""
        try:
            conn = psycopg2.connect(connect_timeout=5, **self.params)
            cur = conn.cursor()
            cur.execute("SELECT PostGIS_Version();")
            version = cur.fetchone()[0]
            conn.close()
            return True, f"Conexión exitosa  |  PostGIS {version}"
        except psycopg2.Error as e:
            return False, str(e)

    # ------------------------------------------------------------------ #
    # Query helpers
    # ------------------------------------------------------------------ #
    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        if not self.is_connected:
            self.connect()
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        return [dict(row) for row in cur.fetchall()]

    def get_postgis_uri(self, layer_name: str = "v_footprints_qgis",
                        geometry_column: str = "geom",
                        key_column: str = "id",
                        sql_filter: str = "") -> str:
        """Build a QGIS data-source URI for loading the footprint layer via PostGIS."""
        p = self.params
        uri = (
            f"dbname='{p['dbname']}' host='{p['host']}' port='{p['port']}' "
            f"user='{p['user']}' password='{p['password']}' sslmode='{p['sslmode']}' "
            f"key='{key_column}' srid=4326 type=Polygon "
            f"table=\"public\".\"{layer_name}\" ({geometry_column}) "
        )
        if sql_filter:
            uri += f"sql={sql_filter}"
        return uri

    # ------------------------------------------------------------------ #
    # Catalogue queries
    # ------------------------------------------------------------------ #
    def get_sources(self) -> list[str]:
        rows = self.query(
            "SELECT DISTINCT source::TEXT FROM public.satellite_images ORDER BY 1"
        )
        return [r["source"] for r in rows]

    def get_image_by_id(self, image_id: str) -> dict | None:
        rows = self.query(
            "SELECT id::TEXT, source::TEXT, sensor, scene_id, acquisition_date, "
            "processing_level::TEXT, resolution_m, cloud_cover_pct, bands, "
            "file_path, thumbnail_path, project_name, metadata "
            "FROM public.satellite_images WHERE id = %s",
            (image_id,)
        )
        return rows[0] if rows else None

    def get_summary(self) -> list[dict]:
        return self.query("SELECT * FROM public.v_imagery_summary ORDER BY source")

    def search_images(self, source: str = None, date_from: str = None,
                      date_to: str = None, max_cloud: float = 100,
                      project: str = None, bbox_wkt: str = None) -> list[dict]:
        conditions = ["1=1"]
        params: list = []

        if source and source != "todas":
            conditions.append("source::TEXT = %s")
            params.append(source)
        if date_from:
            conditions.append("acquisition_date >= %s")
            params.append(date_from)
        if date_to:
            conditions.append("acquisition_date <= %s")
            params.append(date_to)
        if max_cloud < 100:
            conditions.append("(cloud_cover_pct IS NULL OR cloud_cover_pct <= %s)")
            params.append(max_cloud)
        if project:
            conditions.append("project_name ILIKE %s")
            params.append(f"%{project}%")
        if bbox_wkt:
            conditions.append("ST_Intersects(footprint, ST_GeomFromText(%s, 4326))")
            params.append(bbox_wkt)

        where = " AND ".join(conditions)
        sql = f"""
            SELECT id::TEXT, source::TEXT, sensor, scene_id,
                   acquisition_date::DATE AS date,
                   cloud_cover_pct, resolution_m,
                   file_path, project_name
            FROM public.satellite_images
            WHERE {where}
            ORDER BY acquisition_date DESC
            LIMIT 2000
        """
        return self.query(sql, tuple(params))

    def connection_string(self) -> str:
        p = self.params
        return (f"postgresql://{p['user']}:{p['password']}"
                f"@{p['host']}:{p['port']}/{p['dbname']}")

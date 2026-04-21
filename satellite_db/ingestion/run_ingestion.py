#!/usr/bin/env python3
"""
run_ingestion.py  –  CLI para ingestar imágenes en la base de datos PostGIS.

Uso:
    python run_ingestion.py --source sentinel2 --dir /data/sentinel2 --db "postgresql://user:pass@host/satellite_imagery"
    python run_ingestion.py --source perusat1  --dir /data/perusat   --project MiProyecto
    python run_ingestion.py --source drone     --dir /data/vuelos     --sensor RGB-UAV --dry-run
    python run_ingestion.py --source all       --dir /data/imagenes
"""
import argparse
import logging
import sys

# Allow running from ingestion/ dir
sys.path.insert(0, __file__.rsplit("/", 1)[0])

from sentinel_ingestor import Sentinel1Ingestor, Sentinel2Ingestor
from perusat_ingestor import PeruSat1Ingestor
from drone_ingestor import DroneIngestor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("run_ingestion")

DEFAULT_DB = "postgresql://postgres:postgres@localhost:5432/satellite_imagery"

INGESTOR_MAP = {
    "sentinel1": Sentinel1Ingestor,
    "sentinel2": Sentinel2Ingestor,
    "perusat1":  PeruSat1Ingestor,
    "drone":     DroneIngestor,
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Ingestar imágenes satelitales / drone en PostGIS",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--source", required=True,
                   choices=list(INGESTOR_MAP) + ["all"],
                   help="Tipo de imagen a ingestar")
    p.add_argument("--dir", required=True,
                   help="Directorio raíz a escanear")
    p.add_argument("--db", default=DEFAULT_DB,
                   help=f"Cadena de conexión PostgreSQL (default: {DEFAULT_DB})")
    p.add_argument("--project", default=None,
                   help="Nombre del proyecto asignado a los registros")
    p.add_argument("--operator", default=None,
                   help="Usuario/operador que realiza la ingesta")
    p.add_argument("--sensor", default="RGB-UAV",
                   help="Nombre del sensor (solo para --source drone)")
    p.add_argument("--altitude", type=float, default=None,
                   help="Altitud de vuelo en metros (solo para --source drone)")
    p.add_argument("--dry-run", action="store_true",
                   help="Simular sin escribir en la base de datos")
    return p


def run(args: argparse.Namespace) -> None:
    sources = list(INGESTOR_MAP) if args.source == "all" else [args.source]
    total_stats: dict[str, int] = {"found": 0, "inserted": 0, "skipped": 0, "failed": 0}

    for src in sources:
        cls = INGESTOR_MAP[src]
        kwargs = dict(
            db_conn_str=args.db,
            project_name=args.project,
            operator=args.operator,
            dry_run=args.dry_run,
        )
        if src == "drone":
            kwargs["sensor"] = args.sensor
            kwargs["flight_altitude_m"] = args.altitude

        ingestor = cls(**kwargs)
        logger.info("=== Ingesting %s from %s ===", src, args.dir)
        stats = ingestor.ingest(args.dir)
        for k, v in stats.items():
            total_stats[k] += v

    logger.info("=== TOTAL: found=%d inserted=%d skipped=%d failed=%d ===",
                total_stats["found"], total_stats["inserted"],
                total_stats["skipped"], total_stats["failed"])

    if total_stats["failed"] > 0:
        sys.exit(1)


if __name__ == "__main__":
    parser = build_parser()
    run(parser.parse_args())

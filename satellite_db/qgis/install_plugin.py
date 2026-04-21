#!/usr/bin/env python3
"""
install_plugin.py  –  Instala el plugin 'satellite_loader' en el perfil activo de QGIS.

Uso:
    python install_plugin.py
    python install_plugin.py --profile MiPerfil

Detecta automáticamente el directorio de plugins QGIS en Linux, Windows y macOS.
"""
import argparse
import os
import platform
import shutil
import sys


def qgis_plugins_dir(profile: str = "default") -> str:
    system = platform.system()
    home = os.path.expanduser("~")

    if system == "Linux":
        base = os.path.join(home, ".local", "share", "QGIS", "QGIS3", "profiles")
    elif system == "Darwin":
        base = os.path.join(home, "Library", "Application Support", "QGIS", "QGIS3", "profiles")
    elif system == "Windows":
        base = os.path.join(os.getenv("APPDATA", ""), "QGIS", "QGIS3", "profiles")
    else:
        raise RuntimeError(f"Sistema operativo no soportado: {system}")

    return os.path.join(base, profile, "python", "plugins")


def install(profile: str = "default", force: bool = False) -> None:
    src_dir = os.path.join(os.path.dirname(__file__), "satellite_loader")
    plugins_dir = qgis_plugins_dir(profile)
    dst_dir = os.path.join(plugins_dir, "satellite_loader")

    print(f"Origen : {src_dir}")
    print(f"Destino: {dst_dir}")

    if not os.path.isdir(src_dir):
        print(f"ERROR: No se encontró el directorio del plugin: {src_dir}", file=sys.stderr)
        sys.exit(1)

    if os.path.exists(dst_dir):
        if force:
            shutil.rmtree(dst_dir)
            print("Plugin anterior eliminado.")
        else:
            print("El plugin ya existe. Use --force para sobrescribir.")
            return

    os.makedirs(plugins_dir, exist_ok=True)
    shutil.copytree(src_dir, dst_dir)
    print("Plugin instalado correctamente.")
    print("Reinicie QGIS y actívelo en: Complementos → Administrar e instalar complementos")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Instalar plugin Satellite Loader en QGIS")
    p.add_argument("--profile", default="default", help="Perfil QGIS (default: 'default')")
    p.add_argument("--force", action="store_true", help="Sobrescribir instalación existente")
    args = p.parse_args()
    install(args.profile, args.force)

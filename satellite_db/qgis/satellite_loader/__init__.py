def classFactory(iface):
    from .satellite_loader import SatelliteLoaderPlugin
    return SatelliteLoaderPlugin(iface)

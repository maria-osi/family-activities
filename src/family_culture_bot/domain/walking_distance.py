from math import asin, cos, isfinite, radians, sin, sqrt

type GeoPoint = tuple[float, float]

# Paseo de 30 minutos. A 5 km/h son 2,5 km por la calle; en línea recta, con los
# rodeos de la trama urbana, quedan unos 2 km.
WALKING_RADIUS_KM = 2.0

# Caja que contiene el municipio de Madrid. Descarta lo que la IA invente fuera.
_MADRID_LATITUDES = (40.30, 40.65)
_MADRID_LONGITUDES = (-3.95, -3.50)
_EARTH_RADIUS_KM = 6371.0


def is_madrid_point(latitude: object, longitude: object) -> bool:
    return (
        type(latitude) in (int, float)
        and type(longitude) in (int, float)
        and isfinite(latitude)
        and isfinite(longitude)
        and _MADRID_LATITUDES[0] <= latitude <= _MADRID_LATITUDES[1]
        and _MADRID_LONGITUDES[0] <= longitude <= _MADRID_LONGITUDES[1]
    )


def find_distance_km(origin: GeoPoint, target: GeoPoint) -> float:
    """Distancia en línea recta entre dos puntos (haversine)."""
    lat1, lon1, lat2, lon2 = map(radians, (*origin, *target))
    half_chord = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_KM * asin(sqrt(half_chord))

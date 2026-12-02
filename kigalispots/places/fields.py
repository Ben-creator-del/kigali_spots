import re
from dataclasses import dataclass

from django.db import models


@dataclass(frozen=True)
class WGS84Point:
    x: float
    y: float
    srid: int = 4326


class WGS84PointField(models.Field):
    description = "WGS84 point stored as text on SQLite and PostGIS geometry on PostgreSQL"

    def db_type(self, connection):
        if connection.vendor == "postgresql":
            return "geometry(Point,4326)"
        return "text"

    def get_internal_type(self):
        return "TextField"

    def get_prep_value(self, value):
        if value is None:
            return None
        if isinstance(value, str):
            match = re.fullmatch(
                r"\s*(?:SRID=4326;)?POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)\s*",
                value,
                re.IGNORECASE,
            )
            if not match:
                raise ValueError("Location must be a WGS84 POINT.")
            x, y = map(float, match.groups())
        elif hasattr(value, "x") and hasattr(value, "y"):
            x, y = float(value.x), float(value.y)
        else:
            x, y = map(float, value)
        if not (-180 <= x <= 180 and -90 <= y <= 90):
            raise ValueError("Location is outside WGS84 coordinate bounds.")
        return f"POINT ({x:.8f} {y:.8f})"

    def get_placeholder(self, value, compiler, connection):
        if connection.vendor == "postgresql":
            return "ST_GeomFromText(%s,4326)"
        return "%s"

    def select_format(self, compiler, sql, params):
        if compiler.connection.vendor == "postgresql":
            return f"ST_AsText({sql})", params
        return sql, params

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        wkt = self.get_prep_value(value)
        match = re.fullmatch(r"POINT \((-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)\)", wkt)
        return WGS84Point(float(match.group(1)), float(match.group(2)))

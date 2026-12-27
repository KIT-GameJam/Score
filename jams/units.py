"""Stored scores are integers in the smallest unit, independent of locale."""

from dataclasses import dataclass

from django.db import models

MAX_SCORE = 2**53 - 1


class Direction(models.TextChoices):
    HIGHER = "higher", "Higher"
    LOWER = "lower", "Lower"


@dataclass(frozen=True)
class Unit:
    label: str
    format: str
    scale: int = 1
    direction: Direction = Direction.HIGHER


UNITS = {
    "points": Unit("Points", "points"),
    "time_ms": Unit("Time", "duration", 1000, Direction.LOWER),
    "survival_ms": Unit("Survival time", "duration", 1000),
    "distance_cm": Unit("Longest distance", "metres", 100),
    "shortest_cm": Unit("Shortest distance", "metres", 100, Direction.LOWER),
    "percentage": Unit("Percentage", "percentage", 100),
    "count": Unit("Count", "integer"),
    "currency": Unit("Currency", "decimal", 100),
}


def unit_choices():
    return [(code, unit.label) for code, unit in UNITS.items()]

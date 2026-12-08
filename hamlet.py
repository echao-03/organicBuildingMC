"""Generate multiple independently-designed houses near a shared origin."""

import argparse
import random

from helperFunc import initPlacement
from mainLogic import generateHouse
from models import Building


MIN_HOUSE_SIZE = 8
MAX_HOUSE_SIZE = 15
MIN_HOUSE_GAP = 6
MAX_HOUSE_GAP = 20
EXTERIOR_WALL_MARGIN = 1


def _footprint_gap(
    origin: tuple[int, int, int],
    width: int,
    length: int,
    other: Building,
) -> float:
    other_left = other.origin[0] - EXTERIOR_WALL_MARGIN
    other_right = other.origin[0] + other.width + EXTERIOR_WALL_MARGIN
    other_front = other.origin[2] - EXTERIOR_WALL_MARGIN
    other_back = other.origin[2] + other.length + EXTERIOR_WALL_MARGIN
    left = origin[0] - EXTERIOR_WALL_MARGIN
    right = origin[0] + width + EXTERIOR_WALL_MARGIN
    front = origin[2] - EXTERIOR_WALL_MARGIN
    back = origin[2] + length + EXTERIOR_WALL_MARGIN
    dx = max(
        other_left - right,
        left - other_right,
        0,
    )
    dz = max(
        other_front - back,
        front - other_back,
        0,
    )
    return (dx**2 + dz**2) ** 0.5


def _next_origin(
    buildings: list[Building],
    anchor: tuple[int, int, int],
    width: int,
    length: int,
) -> tuple[int, int, int]:
    if not buildings:
        return (anchor[0] - width // 2, anchor[1], anchor[2] - length // 2)

    # Obtain total radius of all buildings and max coordinates based on anchor tup
    search_radius = max(
        max(
            abs(building.origin[0] - anchor[0])
            + building.width
            + EXTERIOR_WALL_MARGIN,
            abs(building.origin[2] - anchor[2])
            + building.length
            + EXTERIOR_WALL_MARGIN,
        )
        for building in buildings
    ) + MAX_HOUSE_SIZE + MAX_HOUSE_GAP + 2 * EXTERIOR_WALL_MARGIN

    for radius in range(search_radius + 1):
        # Obtain suitable candidates for next house generation
        candidates = [
            (anchor[0] + dx, anchor[1], anchor[2] + dz)
            for dx in range(-radius, radius + 1)
            for dz in range(-radius, radius + 1)
            if max(abs(dx), abs(dz)) == radius
        ]
        random.shuffle(candidates)
        valid_origins = []
        for origin in candidates:
            gaps = [
                _footprint_gap(origin, width, length, building)
                for building in buildings
            ]
            if (
                all(gap >= MIN_HOUSE_GAP for gap in gaps)
                and min(gaps) <= MAX_HOUSE_GAP
            ):
                valid_origins.append(origin)
        if valid_origins:
            return random.choice(valid_origins)

    raise ValueError(
        "Could not place another house within the expandable cluster search"
    )


def generate_hamlet(
    house_count: int,
    # Anchor represents origin, where the current block the user is pointing at
    anchor: tuple[int, int, int],
    options: argparse.Namespace,
    parser: argparse.ArgumentParser,
) -> list[Building]:
    """Generate houses around anchor, keeping their footprints separated."""
    buildings = []
    for _ in range(house_count):
        # Obtain a random integer between MIN_HOUSE_SIZE and MAX_HOUSE_SIZE for the width and length of the current house gen
        width = random.randint(MIN_HOUSE_SIZE, MAX_HOUSE_SIZE)
        length = random.randint(MIN_HOUSE_SIZE, MAX_HOUSE_SIZE)
        if options.rooms is not None and options.rooms * 4 > width * length:
            parser.error(
                f"--rooms exceeds the space available for 2x2 seeds in a "
                f"{width}x{length} house"
            )

        origin = _next_origin(buildings, anchor, width, length)
        building = Building(origin, width, length, options.height)
        target_rooms = options.rooms
        if target_rooms is None:
            target_rooms = round((width * length) ** (1 / 3))
        placed_rooms = initPlacement(building.floorplan, target_rooms)
        generateHouse(
            options,
            placed_rooms,
            building.floorplan,
            target_rooms,
            building,
            parser,
        )
        buildings.append(building)

    return buildings

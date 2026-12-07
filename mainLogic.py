"""Generate room seeds, then render them in Minecraft or locally."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
import random

from helperFunc import (
    initPlacement,
    growRooms,
    internWallPlacement,
    internDoorPlacement,
    choose_entrance,
    all_reachable,
    add_extra_doors,
    externWallPlacements,
    is_room,
)
from models import Building
from rendering import (
    render_minecraft,
    pretty_print_building,
    pretty_print_floorplan,
)


def _benchmark_metrics(floorplan, external_door):
    room_sizes = {}
    door_count = 0
    for column in floorplan.cells:
        for cell in column:
            if is_room(cell):
                room_sizes[cell] = room_sizes.get(cell, 0) + 1
            elif cell == floorplan.DOOR:
                door_count += 1

    door_count += external_door is not None
    return sum(room_sizes.values()), len(room_sizes), door_count


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("length", type=int)
    parser.add_argument("width", type=int)
    parser.add_argument("--height", type=int, default=4)
    parser.add_argument("--seed", type=int, help="Seed the random generator")
    parser.add_argument("--rooms", type=int, help="Require exactly this many rooms")
    parser.add_argument(
        "--debug", action="store_true", help="Print locally without Minecraft"
    )
    parser.add_argument(
        "--show-growth",
        action="store_true",
        help="Print every exterior-wall glass generation round",
    )
    parser.add_argument(
        "--benchmark-metrics",
        action="store_true",
        help="Print machine-readable floorplan metrics for benchmark aggregation",
    )
    parser.add_argument(
        "--benchmark-quiet", action="store_true", help=argparse.SUPPRESS
    )
    options = parser.parse_args(args)
    if options.show_growth:
        options.debug = True
    if options.length < 2 or options.width < 2 or options.height < 1:
        parser.error("Length and width must be at least 2; height must be positive")
    if options.rooms is not None:
        if options.rooms < 1:
            parser.error("--rooms must be at least 1")
        if options.rooms * 4 > options.length * options.width:
            parser.error("--rooms exceeds the space available for 2x2 seeds")

    if options.debug:
        origin = (0, 0, 0)
    else:
        # Only world-position selection depends on Minecraft here.
        import minescript as ms

        target = ms.player_get_targeted_block(max_distance=50)
        if target is None:
            ms.echo("Look at a nearby ground block first.")
            return
        x, y, z = target.position if hasattr(target, "position") else target[0]
        origin = (x - options.width // 2, y + 2, z - options.length // 2)

    if options.seed is not None:
        random.seed(options.seed)

    target_rooms = options.rooms
    if target_rooms is None:
        target_rooms = round((options.length * options.width) ** (1 / 3))

    for _ in range(20):
        building = Building(origin, options.width, options.length, options.height)
        floorplan = building.floorplan
        placed_rooms = initPlacement(floorplan, target_rooms)
        if options.rooms is not None and placed_rooms != target_rooms:
            continue

        growRooms(
            floorplan, showGrowth=options.debug and not options.benchmark_quiet
        )
        internWallPlacement(floorplan)

        if options.benchmark_quiet:
            with redirect_stdout(StringIO()):
                doors_placed = internDoorPlacement(floorplan, placed_rooms)
        else:
            doors_placed = internDoorPlacement(floorplan, placed_rooms)
        if not doors_placed:
            continue

        entrance = choose_entrance(floorplan)
        if entrance is None or not all_reachable(floorplan, entrance[0]):
            continue

        add_extra_doors(floorplan, entrance[0])
        if options.rooms is not None:
            room_ids = {
                cell for column in floorplan.cells for cell in column if is_room(cell)
            }
            if len(room_ids) != target_rooms:
                continue

        building.external_door = entrance
        externWallPlacements(building)
        break
    else:
        if options.rooms is not None:
            parser.error(
                f"Could not generate a connected floorplan with {target_rooms} rooms "
                "after 20 attempts"
            )
        parser.error("Could not generate a connected floorplan after 20 attempts")

    if options.debug:
        if not options.benchmark_quiet:
            pretty_print_floorplan(building.floorplan)
            print()
            pretty_print_building(building, show_growth=options.show_growth)
    else:
        render_minecraft(building)

    if options.benchmark_metrics:
        room_cells, room_count, door_count = _benchmark_metrics(
            floorplan, building.external_door
        )
        print(
            "BENCHMARK_METRICS "
            f"room_cells={room_cells} rooms={room_count} doors={door_count}"
        )


if __name__ == "__main__":
    main()

"""Generate one house or a hamlet, then render it in Minecraft or locally."""

import argparse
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

def generateHouse(options, placed_rooms, floorplan, target_rooms, building, parser):
    for attempt in range(20):
        if attempt:
            for x in range(floorplan.width):
                for z in range(floorplan.length):
                    floorplan.set_cell(x, z, floorplan.UNASSIGNED)
            placed_rooms = initPlacement(floorplan, target_rooms)

        if options.rooms is not None and placed_rooms != target_rooms:
            continue

        growRooms(floorplan, showGrowth=options.debug)
        internWallPlacement(floorplan)

        if not internDoorPlacement(floorplan, placed_rooms):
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

def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("length", type=int, nargs="?")
    parser.add_argument("width", type=int, nargs="?")
    parser.add_argument("--height", type=int, default=4)
    parser.add_argument("--seed", type=int, help="Seed the random generator")
    parser.add_argument("--rooms", type=int, help="Require exactly this many rooms")
    parser.add_argument(
        "--hamlet", action="store_true", help="Generate multiple nearby houses"
    )
    parser.add_argument(
        "--houses", type=int, help="Number of houses to generate with --hamlet"
    )
    parser.add_argument(
        "--debug", action="store_true", help="Print locally without Minecraft"
    )
    parser.add_argument(
        "--show-growth",
        action="store_true",
        help="Print every exterior-wall glass generation round",
    )
    options = parser.parse_args(args)
    if options.show_growth:
        options.debug = True
    if options.height < 1:
        parser.error("Height must be positive")
    if options.hamlet:
        if options.length is not None or options.width is not None:
            parser.error("Do not provide length or width with --hamlet")
        if options.houses is None:
            parser.error("--hamlet requires --houses")
        if options.houses < 1:
            parser.error("--houses must be at least 1")
    else:
        if options.houses is not None:
            parser.error("--houses requires --hamlet")
        if options.length is None or options.width is None:
            parser.error("Length and width are required unless --hamlet is used")
        if options.length < 2 or options.width < 2:
            parser.error("Length and width must be at least 2")
    if options.rooms is not None:
        if options.rooms < 1:
            parser.error("--rooms must be at least 1")
        if (
            not options.hamlet
            and options.rooms * 4 > options.length * options.width
        ):
            parser.error("--rooms exceeds the space available for 2x2 seeds")

    if options.seed is not None:
        random.seed(options.seed)

    if options.hamlet:
        if options.debug:
            anchor = (0, 0, 0)
        else:
            import minescript as ms

            target = ms.player_get_targeted_block(max_distance=50)
            if target is None:
                ms.echo("Look at a nearby ground block first.")
                return
            x, y, z = target.position if hasattr(target, "position") else target[0]
            anchor = (x, y + 2, z)

        from hamlet import generate_hamlet

        buildings = generate_hamlet(options.houses, anchor, options, parser)
        if options.debug:
            for index, building in enumerate(buildings, start=1):
                print(f"House {index}:")
                pretty_print_floorplan(building.floorplan)
                print()
                pretty_print_building(building, show_growth=options.show_growth)
        else:
            for building in buildings:
                render_minecraft(building)
            ms.echo(f"Generated {len(buildings)} houses.")
        return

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

    target_rooms = options.rooms
    if target_rooms is None:
        target_rooms = round((options.length * options.width) ** (1 / 3))
        
    
    
    building = Building(origin, options.width, options.length, options.height)
    floorplan = building.floorplan
    placed_rooms = initPlacement(floorplan, target_rooms)

    generateHouse(options, placed_rooms, floorplan, target_rooms, building, parser)

    if options.debug:
        pretty_print_floorplan(building.floorplan)
        print()
        pretty_print_building(building, show_growth=options.show_growth)
    else:
        render_minecraft(building)


if __name__ == "__main__":
    main()

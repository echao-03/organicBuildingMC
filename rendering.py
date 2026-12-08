from models import Building, Floorplan, WallColumn


def _door_facing(building: Building, x: int, z: int) -> str:
    """Face across the wall; ambiguous layouts default to north."""

    axis = building.floorplan.door_axes.get((x, z))
    if axis is not None:
        return "east" if axis == (1, 0) else "north"

    def is_wall(nx: int, nz: int) -> bool:
        if (nx, nz) in building.wall_columns:
            return True
        if not (0 <= nx < building.width and 0 <= nz < building.length):
            return False
        return building.floorplan.get_cell(nx, nz) in (
            Floorplan.WALL,
            Floorplan.DOOR,
        )

    along_x = sum(is_wall(nx, z) for nx in (x - 1, x + 1))
    along_z = sum(is_wall(x, nz) for nz in (z - 1, z + 1))
    return "east" if along_z > along_x else "north"

# Obtain door position and determine where it faces
def _external_door_facing(building: Building, x: int, z: int) -> str | None:
    if building.external_door is None:
        return None
    inside, outside = building.external_door

    # If current coordinate is out of building boundary, it is considered "outside"
    # We now have the coordinate for door position and direction it faces
    if (x, z) == outside:
        if outside[0] < inside[0]:
            return "east"
        if outside[0] > inside[0]:
            return "west"
        if outside[1] < inside[1]:
            return "south"
        return "north"
    if (x, z) == inside:
        return _external_door_facing(building, *outside)
    return None


def _external_stair(building: Building) -> tuple[int, int, str] | None:
    if building.external_door is None:
        return None
    _, (door_x, door_z) = building.external_door
    facing = _external_door_facing(building, door_x, door_z)
    if facing is None:
        return None

    facing_offsets = {
        "north": (0, -1),
        "south": (0, 1),
        "east": (1, 0),
        "west": (-1, 0),
    }
    facing_x, facing_z = facing_offsets[facing]
    return door_x - facing_x, door_z - facing_z, facing


def _block_at(building: Building, x: int, y: int, z: int) -> str:


    # Foundation base and height
    if y == -1:
        return "spruce_planks"
    external_facing = _external_door_facing(building, x, z)
    # Check if door facing exists, and height of building is more than 2 blocks
    if external_facing is not None and y < 2:
        if building.height < 2:
            raise ValueError("Doors require a building height of at least 2")
        half = "lower" if y == 0 else "upper"
        return (
            f"oak_door[facing={external_facing},half={half},hinge=left,"
            "open=false,powered=false]"
        )
    in_bounds = 0 <= x < building.width and 0 <= z < building.length
    cell = building.floorplan.get_cell(x, z) if in_bounds else None
    if cell == Floorplan.DOOR and y < 2:
        if building.height < 2:
            raise ValueError("Doors require a building height of at least 2")
        half = "lower" if y == 0 else "upper"
        facing = _door_facing(building, x, z)
        return (
            f"oak_door[facing={facing},half={half},hinge=left,open=false,powered=false]"
        )
    column = building.wall_columns.get((x, z))
    if column is not None:
        if y >= column.height:
            return "air"
        return {WallColumn.WOOD: "oak_wood", WallColumn.GLASS: "glass"}[column.cells[y]]

    # Wall blocks
    if cell in (Floorplan.WALL, Floorplan.DOOR):
        return "oak_planks"
    return "air"


def render_minecraft(building: Building) -> None:
    """Place the foundation and all building layers, including clearing air."""
    import minescript as ms

    if building.height < 2 and any(
        Floorplan.DOOR in column for column in building.floorplan.cells
    ):
        raise ValueError("Doors require a building height of at least 2")
    origin_x, origin_y, origin_z = building.origin
    for y in range(-1, building.height):
        for x in range(-1, building.width + 1):
            for z in range(-1, building.length + 1):
                block = _block_at(building, x, y, z)
                # Finish surrounding blocks before placing either door half.
                if block.startswith("oak_door["):
                    block = "air"
                ms.execute(
                    f"setblock {origin_x + x} {origin_y + y} {origin_z + z} minecraft:{block}"
                )
    for x in range(building.width):
        for z in range(building.length):
            if building.floorplan.get_cell(x, z) == Floorplan.DOOR:
                for y in (0, 1):
                    block = _block_at(building, x, y, z)
                    ms.execute(
                        f"setblock {origin_x + x} {origin_y + y} {origin_z + z} minecraft:{block}"
                    )
    if building.external_door is not None:
        x, z = building.external_door[1]
        for y in (0, 1):
            block = _block_at(building, x, y, z)
            ms.execute(
                f"setblock {origin_x + x} {origin_y + y} {origin_z + z} minecraft:{block}"
            )
        stair = _external_stair(building)
        if stair is not None:
            stair_x, stair_z, facing = stair
            for y in range(building.height):
                ms.execute(
                    f"setblock {origin_x + stair_x} {origin_y + y} "
                    f"{origin_z + stair_z} minecraft:air"
                )
            ms.execute(
                f"setblock {origin_x + stair_x} {origin_y - 1} "
                f"{origin_z + stair_z} minecraft:spruce_stairs"
                f"[facing={facing},half=bottom,shape=straight,waterlogged=false]"
            )


def pretty_print_building(
    building: Building,
    show_growth: bool = False,
) -> None:
    """Print physical layers bottom-to-top, including the exterior walls."""
    symbols = {
        "air": ".",
        "oak_planks": "#", # Wall
        "oak_wood": "#", # External Wall 
        "spruce_planks": "F", # Foundation
        "glass": "G", # Glass
        "oak_door": "D", # Door
    }
    for y in range(-1, building.height):
        label = "Foundation" if y == -1 else f"Layer {y}"
        print(f"{label} (world Y={building.origin[1] + y})")
        for z in range(-1, building.length + 1):
            print(
                " ".join(
                    symbols[_block_at(building, x, y, z).split("[", 1)[0]]
                    for x in range(-1, building.width + 1)
                )
            )
        print()
    print("Legend: . = air, F = foundation, W = wood, G = glass, D = door")
    stair = _external_stair(building)
    if stair is not None:
        x, z, facing = stair
        print(
            f"Exterior spruce stair: local ({x}, -1, {z}), facing {facing}"
        )

    # If true, records each round of growth for each wall
    # Can be used to check how the blocks move for each generation
    if show_growth:
        growth_symbols = {WallColumn.WOOD: "W", WallColumn.GLASS: "G"}
        for wall_name, history in building.wall_generation_history.items():
            for round_number, (cells, changed_cells) in enumerate(history):
                details = (
                    f", changed cells: {changed_cells}"
                    if changed_cells is not None
                    else ""
                )
                print(
                    f"\n{wall_name} wall - glass generation round "
                    f"{round_number}{details}"
                )
                for row in cells:
                    print(" ".join(growth_symbols[cell] for cell in row))
                print("Legend: W = wood, G = glass")


def pretty_print_floorplan(floorplan: Floorplan) -> None:
    """Print the logical layout, including room IDs, walls, and doors."""
    floorplan.pretty_print()

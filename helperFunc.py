from math import floor
import random
from types import CellType
from typing import TYPE_CHECKING
from collections import defaultdict
from typing import DefaultDict

from models.wall import WallColumn

from typing import TypeAlias

# Type alias for readability
CellGrid: TypeAlias = list[list[int]]
GenerationRound: TypeAlias = tuple[CellGrid, int | None]
GenerationHistory: TypeAlias = list[GenerationRound]
ExternalWallResult: TypeAlias = tuple[list[WallColumn], GenerationHistory]

if TYPE_CHECKING:
    from models.building import Building
    from models.floorplan import Floorplan


def hasRoomConflict(floorplan: "Floorplan", roomBlocks: list[tuple[int, int]]) -> bool:
    """Check local (x, z) candidates for occupied cells or adjacent rooms."""
    for x, z in roomBlocks:
        if not (0 <= x < floorplan.width and 0 <= z < floorplan.length):
            return True
        if floorplan.get_cell(x, z) is not floorplan.UNASSIGNED:
            return True

        adjacentBlocks = (
            (x + 1, z),
            (x - 1, z),
            (x, z + 1),
            (x, z - 1),
        )

        # Check for adjoining rooms
        for adjacentX, adjacentZ in adjacentBlocks:
            if 0 <= adjacentX < floorplan.width and 0 <= adjacentZ < floorplan.length:
                value = floorplan.get_cell(adjacentX, adjacentZ)
                if value is not None and value >= 0:
                    return True

    return False


def initPlacement(floorplan: "Floorplan", totalRooms: int) -> int:
    if totalRooms <= 0:
        return 0
    if floorplan.width < 2 or floorplan.length < 2:
        raise ValueError("The foundation must be at least 2x2 blocks")

    placed_rooms = 0
    for _ in range(totalRooms):
        for _ in range(100):
            x = random.randrange(floorplan.width - 1)
            z = random.randrange(floorplan.length - 1)
            blocks = [(x, z), (x + 1, z), (x, z + 1), (x + 1, z + 1)]

            if hasRoomConflict(floorplan, blocks):
                continue

            for room_x, room_z in blocks:
                floorplan.set_cell(room_x, room_z, placed_rooms)
            placed_rooms += 1
            break

    return placed_rooms


def getGrowthCandidates(
    floorplan: "Floorplan",
    roomId: int,
) -> list[tuple[int, int]]:

    candidates = []

    for x in range(floorplan.width):
        for z in range(floorplan.length):
            if floorplan.get_cell(x, z) is not floorplan.UNASSIGNED:
                continue

            adjacentRooms = set()

            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                adjacentX = x + dx
                adjacentZ = z + dz

                if (
                    0 <= adjacentX < floorplan.width
                    and 0 <= adjacentZ < floorplan.length
                ):
                    value = floorplan.get_cell(adjacentX, adjacentZ)

                    if value is not None and value >= 0:
                        adjacentRooms.add(value)

            if adjacentRooms == {roomId}:
                candidates.append((x, z))

    return candidates


def growRooms(floorplan: "Floorplan", showGrowth: bool = False) -> None:
    roomIds = sorted(
        {
            cell
            for column in floorplan.cells
            for cell in column
            if cell is not None and cell >= 0
        }
    )
    rounds = 0

    if showGrowth:
        print("\nRound 0: initial seeds")
        floorplan.pretty_print()

    while True:
        random.shuffle(roomIds)
        grew = False

        for roomId in roomIds:
            candidates = getGrowthCandidates(floorplan, roomId)

            if candidates:
                x, z = random.choice(candidates)
                floorplan.set_cell(x, z, roomId)
                grew = True

        if not grew:
            if showGrowth:
                print(f"\nGrowth finished after {rounds} growth rounds.")
            return

        rounds += 1

        if showGrowth:
            print(f"\nRound {rounds}")
            floorplan.pretty_print()


def internWallPlacement(floorplan: "Floorplan") -> None:
    for x in range(floorplan.width):
        for z in range(floorplan.length):
            cell = floorplan.get_cell(x, z)
            if cell is None:
                floorplan.set_cell(x, z, -1)


def _generate_external_wall(
    height: int,
    span: int,
    # Returns a tuple (list, list), list of newly created walls, and history of wall generations
) -> ExternalWallResult:
    cells = [
        [
            # Change float if you want to change total distribution of glass
            WallColumn.GLASS if random.random() < 0.25 else WallColumn.WOOD
            for _ in range(span)
        ]
        for _ in range(height)
    ]
    history = [([row[:] for row in cells], None)]

    # Main loop for cellular automata of glass blocks (range = # of generations)
    for round_number in range(1, 11):
        next_cells = [[WallColumn.WOOD for _ in range(span)] for _ in range(height)]
        for y in range(height):
            for offset in range(span):
                neighbors = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))
                total = sum(
                    cells[y + dy][offset + dx]
                    for dx, dy in neighbors
                    # Check adjacent neighbor of current block, and if neighbor + current height of block is higher than set building height, then skip
                    if 0 <= y + dy < height and 0 <= offset + dx < span
                )
                next_cells[y][offset] = (
                    WallColumn.GLASS if total in (2, 3) else WallColumn.WOOD
                )
        changed_cells = sum(
            cells[y][offset] != next_cells[y][offset]
            for y in range(height)
            for offset in range(span)
        )
        cells = next_cells
        history.append(([row[:] for row in cells], changed_cells))

    columns = []
    for offset in range(span):
        column = WallColumn(height)
        column.cells = [cells[y][offset] for y in range(height)]
        columns.append(column)
    return columns, history


def externWallPlacements(building: "Building") -> None:
    """Generate four cellular-automata walls around a building footprint."""
    width = building.width
    length = building.length

    building.wall_columns = {
        coordinates: column
        for coordinates, column in building.wall_columns.items()
        if 0 <= coordinates[0] < width and 0 <= coordinates[1] < length
    }

    # obtain arrays of the wall, as well as another array for past wall generations
    north_wall, north_history = _generate_external_wall(building.height + 1, width + 2)
    south_wall, south_history = _generate_external_wall(building.height + 1, width)
    west_wall, west_history = _generate_external_wall(building.height + 1, length + 1)
    east_wall, east_history = _generate_external_wall(building.height + 1, length + 1)
    building.wall_generation_history = {
        "North": north_history,
        "South": south_history,
        "West": west_history,
        "East": east_history,
    }

    for offset, column in enumerate(north_wall):
        building.wall_columns[(offset - 1, -1)] = column
    for offset, column in enumerate(south_wall):
        building.wall_columns[(offset, length)] = column
    for offset, column in enumerate(west_wall):
        building.wall_columns[(-1, offset)] = column
    for offset, column in enumerate(east_wall):
        building.wall_columns[(width, offset)] = column

    if building.external_door is None:
        building.external_door = choose_entrance(building.floorplan)


def is_room(value) -> bool:
    return isinstance(value, int) and value >= 0


def _cell_or_wall(floorplan, x, z):
    if 0 <= x < floorplan.width and 0 <= z < floorplan.length:
        return floorplan.get_cell(x, z)
    return floorplan.WALL


def _put_wall(floorplan, x, z):
    if _cell_or_wall(floorplan, x, z) != floorplan.WALL:
        floorplan.set_cell(x, z, floorplan.WALL)


def choose_entrance(floorplan):
    width, length = floorplan.width, floorplan.length
    pairs = (
        [((x, 0), (x, -1)) for x in range(width)]
        + [((x, length - 1), (x, length)) for x in range(width)]
        + [((0, z), (-1, z)) for z in range(length)]
        + [((width - 1, z), (width, z)) for z in range(length)]
    )
    candidates = [pair for pair in pairs if is_room(floorplan.get_cell(*pair[0]))]
    return random.choice(candidates) if candidates else None


def _door_flanks(x, z, axis):
    dx, dz = axis
    return ((x - dz, z - dx), (x + dz, z + dx))


def _opens_into(floorplan, position, axis):
    cell = _cell_or_wall(floorplan, *position)
    return is_room(cell) or (
        cell == floorplan.DOOR and floorplan.door_axes.get(position) == axis
    )


def _has_door_passage(floorplan, x, z):
    recorded = floorplan.door_axes.get((x, z))
    axes = (recorded,) if recorded is not None else ((1, 0), (0, 1))
    for axis in axes:
        dx, dz = axis
        ends = ((x - dx, z - dz), (x + dx, z + dz))
        if all(
            _cell_or_wall(floorplan, *side) == floorplan.WALL
            for side in _door_flanks(x, z, axis)
        ) and all(_opens_into(floorplan, end, axis) for end in ends):
            return True
    return False


def all_reachable(floorplan, start):
    walkable = set()
    for x, column in enumerate(floorplan.cells):
        for z, cell in enumerate(column):
            if cell == floorplan.DOOR and not _has_door_passage(floorplan, x, z):
                return False
            if is_room(cell) or cell == floorplan.DOOR:
                walkable.add((x, z))

    if start not in walkable:
        return False

    seen = {start}
    pending = [start]
    while pending:
        x, z = pending.pop()
        for neighbor in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)):
            if neighbor in walkable and neighbor not in seen:
                seen.add(neighbor)
                pending.append(neighbor)
    return seen == walkable


def get_door_candidates(floorplan: "Floorplan"):
    candidates = []

    for x in range(floorplan.width):
        for z in range(floorplan.length):
            if floorplan.get_cell(x, z) != floorplan.WALL:
                continue

            left = _cell_or_wall(floorplan, x - 1, z)
            right = _cell_or_wall(floorplan, x + 1, z)
            side_walls = (
                _cell_or_wall(floorplan, x, z - 1),
                _cell_or_wall(floorplan, x, z + 1),
            )

            if (
                isinstance(left, int)
                and left >= 0
                and isinstance(right, int)
                and right >= 0
                and left != right
                and any(value == floorplan.WALL for value in side_walls)
            ):
                candidates.append(((x, z), left, right))

            # Door dividing rooms up/down.
            above = _cell_or_wall(floorplan, x, z - 1)
            below = _cell_or_wall(floorplan, x, z + 1)
            side_walls = (
                _cell_or_wall(floorplan, x - 1, z),
                _cell_or_wall(floorplan, x + 1, z),
            )

            if (
                isinstance(above, int)
                and above >= 0
                and isinstance(below, int)
                and below >= 0
                and above != below
                and any(value == floorplan.WALL for value in side_walls)
            ):
                candidates.append(((x, z), above, below))

            # # Door dividing rooms diagonally: northwest/southeast.
            # northwest = floorplan.get_cell(x - 1, z - 1)
            # southeast = floorplan.get_cell(x + 1, z + 1)

            # if is_room(northwest) and is_room(southeast) and northwest != southeast:
            #     candidates.append(((x, z), northwest, southeast))

            # # Door dividing rooms diagonally: northeast/southwest.
            # northeast = floorplan.get_cell(x + 1, z - 1)
            # southwest = floorplan.get_cell(x - 1, z + 1)

            # if is_room(northeast) and is_room(southwest) and northeast != southwest:
            #     candidates.append(((x, z), northeast, southwest))

    return candidates


def group_door_candidates(floorplan: "Floorplan"):
    grouped: DefaultDict[tuple[int, int], list[tuple[tuple[int, int], int, int]]] = (
        defaultdict(list)
    )

    for candidate in get_door_candidates(floorplan):
        coordinates, room_a, room_b = candidate
        room_pair = tuple(sorted((room_a, room_b)))

        grouped[room_pair].append(candidate)

    return grouped


def internDoorPlacement(floorplan: "Floorplan", totalRooms: int) -> bool:
    # If the total house only has one room, no need for internal doors
    if totalRooms <= 1:
        return True

    grouped_candidates = group_door_candidates(floorplan)
    if not grouped_candidates:
        return False

    # Start with one door per room pair.
    for room_pair, placements in grouped_candidates.items():
        print("room_pair:", room_pair, "placements:", placements)
        candidate = random.choice(placements)
        (x, z), _, _ = candidate
        floorplan.set_door(x, z, _candidate_axis(floorplan, candidate))

    # Final check of all doors and add walls if necessary
    for x in range(floorplan.width):
        for z in range(floorplan.length):
            if floorplan.get_cell(x, z) == floorplan.DOOR:
                left = _cell_or_wall(floorplan, x - 1, z)
                right = _cell_or_wall(floorplan, x + 1, z)
                above = _cell_or_wall(floorplan, x, z - 1)
                below = _cell_or_wall(floorplan, x, z + 1)

                # If left and right are rooms, check above and below for walls and doors
                if (
                    isinstance(left, int)
                    and left >= 0
                    and isinstance(right, int)
                    and right >= 0
                ):
                    if isinstance(above, int) and (
                        above == floorplan.WALL or above == floorplan.DOOR
                    ):
                        _put_wall(floorplan, x, z + 1)

                    if isinstance(below, int) and (
                        below == floorplan.WALL or below == floorplan.DOOR
                    ):
                        _put_wall(floorplan, x, z - 1)
                # If above and below are rooms, check left and right for walls and doors
                if (
                    isinstance(above, int)
                    and above >= 0
                    and isinstance(below, int)
                    and below >= 0
                ):
                    if isinstance(left, int) and (
                        left == floorplan.WALL or left == floorplan.DOOR
                    ):
                        _put_wall(floorplan, x + 1, z)

                    if isinstance(right, int) and (
                        right == floorplan.WALL or right == floorplan.DOOR
                    ):
                        _put_wall(floorplan, x - 1, z)

    return True


def _candidate_axis(floorplan, candidate):
    (x, z), room_a, room_b = candidate
    if (
        _cell_or_wall(floorplan, x - 1, z) == room_a
        and _cell_or_wall(floorplan, x + 1, z) == room_b
    ):
        return (1, 0)
    return (0, 1)


def _door_pair_candidates(floorplan):
    for x in range(floorplan.width):
        for z in range(floorplan.length):
            if floorplan.get_cell(x, z) != floorplan.WALL:
                continue
            for dx, dz in ((1, 0), (0, 1)):
                next_cell = (x + dx, z + dz)
                before = _cell_or_wall(floorplan, x - dx, z - dz)
                after = _cell_or_wall(floorplan, x + 2 * dx, z + 2 * dz)
                if (
                    _cell_or_wall(floorplan, *next_cell) == floorplan.WALL
                    and is_room(before)
                    and is_room(after)
                    and before != after
                ):
                    yield ((x, z), next_cell), (dx, dz)


def _try_door_opening(floorplan, door_cells, axis, entrance_cell):
    saved_flanks = []
    for x, z in door_cells:
        if floorplan.get_cell(x, z) != floorplan.WALL:
            return False
        frame = [
            (fx, fz, _cell_or_wall(floorplan, fx, fz))
            for fx, fz in _door_flanks(x, z, axis)
        ]
        if not any(cell == floorplan.WALL for _, _, cell in frame):
            return False
        if any(cell == floorplan.DOOR for _, _, cell in frame):
            return False
        saved_flanks.extend(entry for entry in frame if entry[2] != floorplan.WALL)

    for x, z in door_cells:
        floorplan.set_door(x, z, axis)
    for fx, fz, _ in saved_flanks:
        floorplan.set_cell(fx, fz, floorplan.WALL)

    if (
        is_room(floorplan.get_cell(*entrance_cell))
        and all_reachable(floorplan, entrance_cell)
    ):
        return True

    for x, z in door_cells:
        floorplan.set_cell(x, z, floorplan.WALL)
    for fx, fz, value in saved_flanks:
        floorplan.set_cell(fx, fz, value)
    return False


def add_extra_doors(floorplan, entrance_cell):
    """Add single doors and aligned door pairs to a connected floorplan."""
    while True:
        candidates = [
            ((candidate[0],), _candidate_axis(floorplan, candidate))
            for candidate in get_door_candidates(floorplan)
        ]
        candidates.extend(_door_pair_candidates(floorplan))
        random.shuffle(candidates)
        for door_cells, axis in candidates:
            if _try_door_opening(floorplan, door_cells, axis, entrance_cell):
                break
        else:
            return

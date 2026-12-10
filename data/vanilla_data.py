from typing import TypedDict


class Placement(TypedDict):
    map_tile: tuple[int, int]


class Layout(TypedDict):
    """A dungeon's supertiles arranged on a grid."""

    tiles: dict[tuple[int, int], Placement]
    tile_size: int
    map_dims: tuple[int, int]
    x_offset: float
    y_offset: float


vanilla_layout_optimized: dict[str, Layout] = {
    "Hyrule_Castle": {
        "tiles": {
            # Lobbies
            (0, 6): {"map_tile": (-2, -1)},  # LS
            (1, 6): {"map_tile": (-2, 0)},  # LS
            (2, 6): {"map_tile": (-2, 1)},  # LS
            (2, 1): {"map_tile": (-1, -1)},  # LS
            (1, 1): {"map_tile": (-1, 0)},  # LS
            (2, 8): {"map_tile": (0, -1)},
            (1, 8): {"map_tile": (0, 0)},
            (2, 7): {"map_tile": (0, 1)},  #
            (2, 5): {"map_tile": (1, -1)},  # 3
            (1, 0): {"map_tile": (1, 0)},  # 3
            (1, 7): {"map_tile": (1, 1)},
            (1, 2): {"map_tile": (2, -1)},
            (2, 3): {"map_tile": (2, 0)},
            (0, 8): {"map_tile": (3, -1)},
            (1, 5): {"map_tile": (3, 0)},  # 2S
        },
        "tile_size": 332,
        "map_dims": (3, 6),
        "x_offset": 2,
        "y_offset": 1,
    },
    "Eastern_Palace": {
        "tiles": {
            (9, 12): {"map_tile": (-1, -1)},
            (8, 12): {"map_tile": (-1, 0)},
            (9, 10): {"map_tile": (0, -1)},
            (9, 11): {"map_tile": (0, 0)},
            (10, 10): {"map_tile": (0, 1)},
            (8, 10): {"map_tile": (1, -1)},
            (8, 11): {"map_tile": (1, 0)},
            (9, 9): {"map_tile": (2, -1)},
            (10, 11): {"map_tile": (2, 0)},
        },
        "tile_size": 332,
        "map_dims": (3, 6),
        "x_offset": 2,
        "y_offset": 1,
    },
    "Desert_Palace": {
        "tiles": {
            (3, 8): {"map_tile": (-1, -1)},
            (4, 8): {"map_tile": (-1, 0)},
            (5, 8): {"map_tile": (-1, 1)},
            (3, 6): {"map_tile": (0, -1)},
            (3, 3): {"map_tile": (0, 0)},
            (4, 7): {"map_tile": (1, -1)},
            (5, 7): {"map_tile": (1, 0)},
            (3, 7): {"map_tile": (1, 1)},
            (3, 5): {"map_tile": (2, -1)},
            (3, 4): {"map_tile": (2, 0)},
        },
        "tile_size": 332,
        "map_dims": (3, 6),
        "x_offset": 2,
        "y_offset": 1,
    },
    "Tower_of_Hera": {
        "tiles": {
            (7, 7): {"map_tile": (-1, -1)},
            (7, 0): {"map_tile": (-1, 0)},
            (7, 1): {"map_tile": (0, -1)},
            (7, 2): {"map_tile": (0, 0)},
            (1, 3): {"map_tile": (1, -1)},
            (7, 8): {"map_tile": (1, 0)},
        },
        "map_dims": (2, 4),
        "tile_size": 498,
        "x_offset": 1.5,
        "y_offset": 1,
    },
    "Castle_Tower": {
        "tiles": {
            (0, 14): {"map_tile": (-1, -1)},
            (0, 2): {"map_tile": (-1, 0)},
            (0, 11): {"map_tile": (0, -1)},
            (0, 13): {"map_tile": (1, -1)},
            (0, 12): {"map_tile": (1, 0)},
        },
        "map_dims": (2, 4),
        "tile_size": 498,
        "x_offset": 1.5,
        "y_offset": 1,
    },
    "Palace_of_Darkness": {
        "tiles": {
            (10, 4): {"map_tile": (-1, -1)},
            (10, 5): {"map_tile": (-1, 0)},
            (10, 2): {"map_tile": (0, -1)},
            (10, 3): {"map_tile": (0, 0)},
            (10, 0): {"map_tile": (0, 1)},
            (10, 1): {"map_tile": (1, -1)},
            (11, 2): {"map_tile": (1, 0)},
            (9, 0): {"map_tile": (1, 1)},
            (9, 1): {"map_tile": (2, -1)},
            (10, 6): {"map_tile": (2, 0)},
            (11, 0): {"map_tile": (2, 1)},
        },
        "tile_size": 332,
        "map_dims": (3, 6),
        "x_offset": 2,
        "y_offset": 1,
    },
    "Swamp_Palace": {
        "tiles": {
            (8, 2): {"map_tile": (-2, -1)},
            (6, 0): {"map_tile": (-2, 0)},
            (4, 5): {"map_tile": (-1, -1)},
            (4, 3): {"map_tile": (-1, 0)},
            (6, 3): {"map_tile": (0, -1)},
            (6, 2): {"map_tile": (0, 0)},
            (6, 7): {"map_tile": (0, 1)},
            (5, 3): {"map_tile": (1, -1)},
            (8, 3): {"map_tile": (1, 0)},
            (7, 3): {"map_tile": (1, 1)},
            (6, 6): {"map_tile": (2, -1)},
            (6, 1): {"map_tile": (2, 0)},
            (6, 4): {"map_tile": (2, 1)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 2.5,
        "y_offset": 1,
    },
    "Skull_Woods": {
        "tiles": {
            (9, 5): {"map_tile": (-1, -1)},
            (7, 5): {"map_tile": (-1, 0)},
            (6, 5): {"map_tile": (-1, 1)},
            (8, 5): {"map_tile": (0, -1)},
            (7, 6): {"map_tile": (0, 0)},
            (8, 6): {"map_tile": (0, 1)},
            (9, 3): {"map_tile": (1, -1)},
            (9, 2): {"map_tile": (1, 0)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 2.5,
        "y_offset": 1,
    },
    "Thieves_Town": {
        "tiles": {
            (12, 10): {"map_tile": (-1, -1)},
            (11, 11): {"map_tile": (0, -1)},
            (11, 12): {"map_tile": (0, 0)},
            (11, 13): {"map_tile": (0, 1)},
            (12, 11): {"map_tile": (1, -1)},
            (12, 12): {"map_tile": (1, 0)},
            (12, 13): {"map_tile": (1, 1)},
            (5, 4): {"map_tile": (2, -1)},
            (4, 4): {"map_tile": (2, 0)},
            (5, 6): {"map_tile": (2, 1)},
            (11, 10): {"map_tile": (3, -1)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 1.5,
        "y_offset": 1,
    },
    "Ice_Palace": {
        "tiles": {
            (14, 0): {"map_tile": (-2, -1)},
            (14, 12): {"map_tile": (-2, 0)},
            (14, 13): {"map_tile": (-2, 1)},
            (14, 1): {"map_tile": (-1, -1)},
            (14, 3): {"map_tile": (-1, 0)},
            (15, 1): {"map_tile": (-1, 1)},
            (14, 5): {"map_tile": (0, -1)},
            (14, 7): {"map_tile": (0, 0)},
            (14, 9): {"map_tile": (0, 1)},
            (15, 3): {"map_tile": (1, -1)},
            (14, 11): {"map_tile": (1, 0)},
            (15, 5): {"map_tile": (1, 1)},
            (14, 10): {"map_tile": (2, -1)},
            (15, 9): {"map_tile": (2, 0)},
            (14, 2): {"map_tile": (2, 1)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 2.5,
        "y_offset": 1,
    },
    "Misery_Mire": {
        "tiles": {
            (8, 9): {"map_tile": (-2, -1)},
            (0, 9): {"map_tile": (-2, 0)},
            (2, 12): {"map_tile": (-1, -1)},
            (2, 11): {"map_tile": (-1, 0)},
            (7, 9): {"map_tile": (0, -1)},
            (1, 13): {"map_tile": (0, 0)},
            (1, 12): {"map_tile": (0, 1)},
            (3, 11): {"map_tile": (1, -1)},
            (3, 12): {"map_tile": (1, 0)},
            (2, 10): {"map_tile": (1, 1)},
            (1, 10): {"map_tile": (2, -1)},
            (1, 11): {"map_tile": (2, 0)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 2.5,
        "y_offset": 1,
    },
    "Turtle_Rock": {
        "tiles": {
            (6, 13): {"map_tile": (-2, -1)},
            (3, 2): {"map_tile": (-2, 0)},
            (4, 2): {"map_tile": (-2, 1)},
            (5, 13): {"map_tile": (-1, -1)},
            (4, 10): {"map_tile": (-1, 0)},
            (4, 1): {"map_tile": (0, -1)},
            (6, 12): {"map_tile": (0, 0)},
            (5, 1): {"map_tile": (0, 1)},
            (5, 12): {"map_tile": (1, -1)},
            (4, 0): {"map_tile": (1, 0)},
            (6, 11): {"map_tile": (1, 1)},
            (7, 11): {"map_tile": (2, -1)},
            (3, 1): {"map_tile": (2, 0)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 2.5,
        "y_offset": 1,
    },
    "Ganons_Tower": {
        "tiles": {
            (12, 0): {"map_tile": (-3, -1)},
            (13, 0): {"map_tile": (-3, 0)},
            (12, 8): {"map_tile": (-2, -1)},
            (12, 1): {"map_tile": (-2, 0)},
            (12, 9): {"map_tile": (-2, 1)},
            (11, 7): {"map_tile": (-1, -1)},
            (11, 8): {"map_tile": (-1, 0)},
            (11, 9): {"map_tile": (-1, 1)},
            (13, 7): {"map_tile": (0, -1)},
            (13, 8): {"map_tile": (0, 0)},
            (13, 9): {"map_tile": (0, 1)},
            (13, 3): {"map_tile": (1, -1)},
            (6, 9): {"map_tile": (1, 0)},
            (12, 7): {"map_tile": (1, 1)},
            (13, 4): {"map_tile": (2, -1)},
            (6, 10): {"map_tile": (2, 0)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 3,
        "y_offset": 1,
    },
    "Lobbyable_Tiles": {
        "tiles": {
            (0, 5): {"map_tile": (-2, -1)},
            (1, 4): {"map_tile": (-2, 0)},
            (2, 2): {"map_tile": (-2, 1)},
            (2, 0): {"map_tile": (-1, -1)},
            (11, 3): {"map_tile": (-1, 0)},
            (11, 1): {"map_tile": (-1, 1)},
            (3, 10): {"map_tile": (0, -1)},
            (5, 11): {"map_tile": (0, 0)},
            (11, 5): {"map_tile": (0, 1)},
            (13, 5): {"map_tile": (1, -1)},
            (5, 9): {"map_tile": (1, 0)},
        },
        "map_dims": (3, 6),
        "tile_size": 332,
        "x_offset": 3,
        "y_offset": 1,
    },
}

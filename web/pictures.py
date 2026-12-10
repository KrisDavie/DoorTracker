"""Where the page's pictures are. build.py writes them there, and page.py tells page.js to load them."""


def icon_path(name: str) -> str:
    """An icon that can be put on a door. Two items have a slash in their names."""
    return f"icons/{name.replace('/', ' of ')}.png"


def item_path(picture: str) -> str:
    """A picture in the items panel, by its name in gui/Doors/items.py."""
    return f"items/{picture}.png"


def boss_path(name: str) -> str:
    return f"bosses/{name}.png"


def enemy_path(kind: str) -> str:
    return f"enemies/{kind}.png"


def room_path(tile: tuple[int, int], trimmed: bool = False) -> str:
    """A supertile's picture. trimmed: with its dead rooms painted over, for View -> Trim Rooms."""
    x, y = tile
    return f"rooms/{x}_{y}{'_trimmed' if trimmed else ''}.webp"

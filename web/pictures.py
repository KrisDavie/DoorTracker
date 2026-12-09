"""Where the page's pictures of icons and items are. build.py writes them there, and page.py tells page.js to load them."""


def icon_path(name: str) -> str:
    """An icon that can be put on a door. Two items have a slash in their names."""
    return f"icons/{name.replace('/', ' of ')}.png"


def item_path(picture: str) -> str:
    """A picture in the items panel, by its name in gui/Doors/items.py."""
    return f"items/{picture}.png"

"""Build the web page into web/dist: the Python it runs, zipped, and the pictures, cut up.

uv run web/build.py            build
uv run web/build.py --serve    build, then serve it on http://localhost:8000
"""

import compileall
import functools
import http.server
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from py_compile import PycInvalidationMode

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
DIST = WEB / "dist"
PORT = 8000
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw  # noqa: E402

# What page.py imports, so that sys.modules then has every file the page needs
import gui.Doors.choices  # noqa: E402, F401
import gui.Doors.hover  # noqa: E402, F401
import gui.Doors.mouse  # noqa: E402, F401
import gui.Doors.tracker  # noqa: E402, F401
from data.doors_sprite_data import CHICKEN, ITEM_SHEET_PATH, POT_PATH, all_icons  # noqa: E402
from data.room_bounds import room_bounds  # noqa: E402
from gui.Doors import bosses, items, kill_rooms  # noqa: E402
from gui.Doors.rooms import SUPERTILES  # noqa: E402
from pictures import icon_path, item_path  # noqa: E402


def build_python() -> None:
    imported = {Path(module.__file__).resolve() for module in list(sys.modules.values()) if getattr(module, "__file__", None)}
    files = {file for file in imported if file.suffix == ".py" and file.is_relative_to(ROOT) and not file.is_relative_to(ROOT / ".venv")}
    files -= {WEB / "build.py", WEB / "pictures.py"}
    files |= set((ROOT / "ALttPDoorRandomizer/source/enemizer").glob("*.yaml"))
    with tempfile.TemporaryDirectory() as folder:
        for file in files:
            copy = Path(folder) / file.relative_to(ROOT)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, copy)
        for name in ("page.py", "preload.py", "grpc_web.py", "pictures.py"):
            shutil.copy(WEB / name, folder)
        # The web group in pyproject.toml, at the versions in uv.lock
        packages = subprocess.run(["uv", "export", "--quiet", "--color", "never", "--only-group", "web"], cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout
        subprocess.run(["uv", "pip", "install", "--quiet", "--target", folder, "--requirements", "-"], input=packages, check=True)
        # Their compiled parts are for this computer, not the browser. They do without
        for file in [*Path(folder).rglob("*.pyd"), *Path(folder).rglob("*.so")]:
            file.unlink()
        # Compiled here, not in the browser. Python checks each against a hash of its source
        compileall.compile_dir(folder, quiet=1, stripdir=folder, invalidation_mode=PycInvalidationMode.CHECKED_HASH)
        shutil.make_archive(str(DIST / "python"), "zip", folder)


def item_picture(name: str) -> Image.Image:
    with Image.open(items.picture_file(name)) as picture:
        return picture.convert("RGBA")


def build_item_pictures() -> None:
    (DIST / "items").mkdir()
    slots = [*items.SLOTS, *items.DONE]
    names = {items.PICTURE_NAMES.get(item, item) for slot in slots for item in slot.items}
    names |= {name for slot in slots for name in (slot.start, slot.empty) if name}
    for name in names | {items.SMALL_KEY_PICTURE, items.BIG_KEY_PICTURE, items.HEART_PICTURE}:
        item_picture(name).save(DIST / item_path(name))
    shutil.copy(ROOT / "data/attic/LICENSE", DIST / "items" / "attic-LICENSE.txt")
    # As an icon on a door: at half size, the size the game draws it, on black
    for item in (*items.ITEMS, CHICKEN):
        whole = item_picture(items.PICTURE_NAMES.get(item, item))
        half = whole.resize((whole.width // 2, whole.height // 2), Image.Resampling.NEAREST)
        icon = Image.new("RGBA", (16, 16), "black")
        icon.alpha_composite(half, ((16 - half.width) // 2, (16 - half.height) // 2))
        icon.save(DIST / icon_path(item))


def build_pictures() -> None:
    (DIST / "rooms").mkdir()
    with Image.open(ROOT / "data/maps/egmap.png") as whole:
        for x, y in SUPERTILES:
            room = whole.crop((x * 512, y * 512, (x + 1) * 512, (y + 1) * 512)).convert("RGB")
            room.save(DIST / "rooms" / f"{x}_{y}.webp", lossless=True)
            # With its dead rooms painted over, for View -> Trim Rooms
            bounds = room_bounds.get((x, y), {})
            if bounds.get("dead"):
                for left, top, right, bottom in bounds["dead"]:
                    ImageDraw.Draw(room).rectangle((left - 2, top - 2, right + 1, bottom + 1), fill=tuple(bounds["background"]))
                room.save(DIST / "rooms" / f"{x}_{y}_trimmed.webp", lossless=True)
    (DIST / "icons").mkdir()
    with Image.open(ITEM_SHEET_PATH) as sheet:
        for name, (row, column) in all_icons.items():
            sheet.crop((column * 16, row * 16, column * 16 + 16, row * 16 + 16)).save(DIST / icon_path(name))
    build_item_pictures()  # some are in place of the sheet's, as in the desktop window
    shutil.copy(POT_PATH, DIST / icon_path("Pot"))
    (DIST / "bosses").mkdir()
    with Image.open(bosses.SHEET_PATH) as sheet:
        for place, name in enumerate(bosses.BOSSES):
            sheet.crop((place * bosses.ICON, 0, (place + 1) * bosses.ICON, bosses.ICON)).save(DIST / "bosses" / f"{name}.png")
    shutil.copytree(kill_rooms.PICTURES, DIST / "enemies")


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir()
    build_python()
    build_pictures()
    for name in ("page.css", "menus.js", "items.js", "page.js"):
        shutil.copy(WEB / name, DIST / name)
    html = (WEB / "index.html").read_text(encoding="utf-8")
    (DIST / "index.html").write_text(html.replace("{{pyodide}}", PYPROJECT["tool"]["doortracker"]["pyodide"]), encoding="utf-8")
    shutil.copy(ROOT / "data/JankerTracker.ico", DIST / "favicon.ico")
    print(f"{DIST}: {sum(file.stat().st_size for file in DIST.rglob('*') if file.is_file()) / 1e6:.1f} MB", flush=True)
    if "--serve" in sys.argv:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=DIST)
        print(f"http://localhost:{PORT}", flush=True)
        http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()


if __name__ == "__main__":
    main()

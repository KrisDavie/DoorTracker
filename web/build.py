"""Build the web page into web/dist: the Python it runs, zipped, and the pictures, cut up.

uv run web/build.py            build
uv run web/build.py --serve    build, then serve it on http://localhost:8000
"""

import functools
import http.server
import shutil
import sys
import zipfile
from pathlib import Path

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
DIST = WEB / "dist"
PORT = 8000
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw  # noqa: E402

# What page.py imports, so that sys.modules then has every file the page needs
import gui.Doors.tracker  # noqa: E402, F401
from data.doors_sprite_data import ITEM_SHEET_PATH, POT_PATH, all_icons  # noqa: E402
from data.room_bounds import room_bounds  # noqa: E402
from gui.Doors import bosses, kill_rooms  # noqa: E402
from gui.Doors.rooms import SUPERTILES  # noqa: E402


def build_python() -> None:
    imported = {Path(module.__file__).resolve() for module in list(sys.modules.values()) if getattr(module, "__file__", None)}
    files = {file for file in imported if file.suffix == ".py" and file.is_relative_to(ROOT) and not file.is_relative_to(ROOT / ".venv")}
    files.discard(WEB / "build.py")
    files |= set((ROOT / "ALttPDoorRandomizer/source/enemizer").glob("*.yaml"))
    with zipfile.ZipFile(DIST / "python.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
        for file in sorted(files):
            bundle.write(file, file.relative_to(ROOT))
        for name in ("page.py", "grpc_web.py"):
            bundle.write(WEB / name, name)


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
            sheet.crop((column * 16, row * 16, column * 16 + 16, row * 16 + 16)).save(DIST / "icons" / f"{name}.png")
    shutil.copy(POT_PATH, DIST / "icons" / "Pot.png")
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
    for name in ("index.html", "page.css", "menus.js", "page.js"):
        shutil.copy(WEB / name, DIST / name)
    print(f"{DIST}: {sum(file.stat().st_size for file in DIST.rglob('*') if file.is_file()) / 1e6:.1f} MB", flush=True)
    if "--serve" in sys.argv:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=DIST)
        print(f"http://localhost:{PORT}", flush=True)
        http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()


if __name__ == "__main__":
    main()

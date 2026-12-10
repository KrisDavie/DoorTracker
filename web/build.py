"""Build the web page into web/dist: the Python it runs, zipped, and the pictures, cut up.

uv run web/build.py            build
uv run web/build.py --serve    build, then serve it on http://localhost:8000
"""

import compileall
import functools
import hashlib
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

from PIL import Image  # noqa: E402

# What page.py imports, so that sys.modules then has every file the page needs
import gui.Doors.choices  # noqa: E402, F401
import gui.Doors.hover  # noqa: E402, F401
import gui.Doors.mouse  # noqa: E402, F401
import gui.Doors.tracker  # noqa: E402, F401
import gui.Doors.view  # noqa: E402, F401
from data.doors_sprite_data import CHICKEN, all_icons  # noqa: E402
from gui.Doors import bosses, items, kill_rooms, pictures  # noqa: E402
from gui.Doors.rooms import SUPERTILES  # noqa: E402
from pictures import boss_path, icon_path, item_path, room_path  # noqa: E402


def build_python() -> None:
    imported = {Path(module.__file__).resolve() for module in list(sys.modules.values()) if getattr(module, "__file__", None)}
    files = {file for file in imported if file.suffix == ".py" and file.is_relative_to(ROOT) and not file.is_relative_to(ROOT / ".venv")}
    # pictures.py is copied below. gui/Doors/pictures.py cuts the pictures, here
    files -= {WEB / "build.py", WEB / "pictures.py", ROOT / "gui/Doors/pictures.py"}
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


def build_pictures() -> None:
    """What gui/Doors/pictures.py cuts, as the files web/pictures.py says."""
    (DIST / "rooms").mkdir()
    with Image.open(ROOT / "data/maps/egmap.png") as whole:
        for tile in SUPERTILES:
            pictures.room(whole, tile).save(DIST / room_path(tile), lossless=True)
            if pictures.has_dead_rooms(tile):
                pictures.room(whole, tile, trimmed=True).save(DIST / room_path(tile, trimmed=True), lossless=True)
    (DIST / "icons").mkdir()
    for name in {*all_icons, *items.ITEMS, CHICKEN}:
        icon = pictures.icon(name)
        if icon is not None:
            icon.save(DIST / icon_path(name))
    pictures.pot().save(DIST / icon_path("Pot"))
    (DIST / "items").mkdir()
    slots = [*items.SLOTS, *items.DONE]
    names = {items.PICTURE_NAMES.get(item, item) for slot in slots for item in slot.items}
    names |= {name for slot in slots for name in (slot.start, slot.empty) if name}
    for name in names | {items.SMALL_KEY_PICTURE, items.BIG_KEY_PICTURE, items.HEART_PICTURE}:
        pictures.item(name).save(DIST / item_path(name))
    shutil.copy(ROOT / "data/attic/LICENSE", DIST / "items" / "attic-LICENSE.txt")
    (DIST / "bosses").mkdir()
    for name in bosses.BOSSES:
        pictures.boss(name).save(DIST / boss_path(name))
    shutil.copytree(kill_rooms.PICTURES, DIST / "enemies")


def build_id() -> str:
    """A hash of what has been built. GitHub Pages lets a browser keep each file for 10 minutes: index.html asks for the
    files it loads with this, so that it does not get another build's that the browser kept. build.txt has it too, for
    page.js to find out whether index.html is itself another build's."""
    digest = hashlib.sha256()
    for file in sorted(DIST.rglob("*")):
        if file.is_file():
            digest.update(file.relative_to(DIST).as_posix().encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()[:12]


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir()
    build_python()
    build_pictures()
    for name in ("page.css", "menus.js", "items.js", "page.js"):
        shutil.copy(WEB / name, DIST / name)
    build = build_id()
    html = (WEB / "index.html").read_text(encoding="utf-8")
    html = html.replace("{{pyodide}}", PYPROJECT["tool"]["doortracker"]["pyodide"]).replace("{{build}}", build)
    (DIST / "index.html").write_text(html, encoding="utf-8")
    (DIST / "build.txt").write_text(build, encoding="utf-8")
    shutil.copy(ROOT / "data/JankerTracker.ico", DIST / "favicon.ico")
    print(f"{DIST}: {sum(file.stat().st_size for file in DIST.rglob('*') if file.is_file()) / 1e6:.1f} MB", flush=True)
    if "--serve" in sys.argv:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=DIST)
        print(f"http://localhost:{PORT}", flush=True)
        http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()


if __name__ == "__main__":
    main()

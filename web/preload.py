"""Imports the modules page.py needs that do not use JavaScript. page.js saves Python's memory after this import and
restores it on the next visit: see pythonMemory in page.js.

The memory cannot be saved once it references a JavaScript object, so nothing here may import js at module level.
"""

import grpc_web

grpc_web.install()

import gui.Doors.choices  # noqa: E402, F401
import gui.Doors.hover  # noqa: E402, F401
import gui.Doors.mouse  # noqa: E402, F401
import gui.Doors.tracker  # noqa: E402, F401
from ALttPDoorRandomizer.source.enemizer.DamageTables import DamageTable  # noqa: E402

DamageTable()  # slow the first time. The randomizer caches the result, so the saved memory includes it

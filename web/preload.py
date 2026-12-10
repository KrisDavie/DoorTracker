"""Imports what page.py is going to, up to what the browser can keep for the next visit: see pythonMemory in page.js.

Python's memory cannot be saved once it refers to anything of JavaScript's, so nothing here may import js at the top.
"""

import grpc_web

grpc_web.install()

import gui.Doors.choices  # noqa: E402, F401
import gui.Doors.hover  # noqa: E402, F401
import gui.Doors.mouse  # noqa: E402, F401
import gui.Doors.tracker  # noqa: E402, F401
from ALttPDoorRandomizer.source.enemizer.DamageTables import DamageTable  # noqa: E402

DamageTable()  # slow to read the first time, and the randomizer then keeps what it read

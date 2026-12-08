// Draws the map and handles the mouse. What is on the map, and what a click does to it, is decided in Python: page.py.

const canvas = $("map"), context = canvas.getContext("2d");
let ui; // page.py's Page
let tracker; // its Tracker
let dungeon; // the DungeonMap shown
let contents; // what page.py's contents() gives
let settings = {}; // a copy of the tracker's
let scene = { rooms: [], icons: [], links: [] };
let positions = { rooms: [], player: null, pushes: [] };
const cameras = {}; // by dungeon: {x, y, zoom}, the point at the middle of the view. Changed by moveCamera
let shown = null; // dungeon's name
let sceneStale = false, positionsStale = false, frameAsked = false;
let optionsToSet = {}; // changed in the panels since the last frame
let playerRoom = null; // title of the room the player was last drawn in
let frameTimes = [], drawMs = 0;
let press = null; // what the mouse button went down on

// ---------------------------------------------------------------- called by page.py

globalThis.page = {
  mapChanged() { sceneStale = true; redraw(); },
  mapReplaced(name, savedCamera) {
    const camera = JSON.parse(savedCamera);
    if (camera) cameras[name] = { x: camera[0], y: camera[1], zoom: camera[2] };
    else delete cameras[name]; // fitted when it is next drawn
    if (name === shown) page.mapChanged();
  },
  roomsMoved() { positionsStale = true; redraw(); },
  ask(title, text, answers, isWarning) { return askQuestion(title, text, JSON.parse(answers), { isHtml: isWarning, isWarning }); },
  warn(title, text) { askQuestion(title, text, ["OK"]); },
  highlightDungeon(name) { for (const tab of $("tabs").children) tab.classList.toggle("player", tab.dataset.name === name); },
  selectDungeon(name) { showDungeon(name); },
  showAutosave(on) { $("autosave").ariaChecked = String(on); },
  showOption(name, value, enabled) {
    settings[name] = JSON.parse(value);
    if (controls[name]) {
      controls[name].show(settings[name]);
      controls[name].input.disabled = !enabled;
    }
    optionShown();
  },
  showTracking(on, colour, status) {
    controls.tracking.show(on);
    controls.device.input.disabled = !on || !controls.device.input.options[0].value;
    controls.refresh_devices.input.disabled = !on;
    $("light").style.background = colour;
    $("status").textContent = status;
  },
  showDevices(uris, current) {
    const devices = JSON.parse(uris), list = controls.device.input;
    list.replaceChildren(...(devices.length ? devices.map((uri) => new Option(uri, uri)) : [new Option("No Devices", "")]));
    list.value = devices.length ? current : "";
    list.disabled = !devices.length;
  },
};

function optionShown() {
  $("fps").hidden = !settings.show_fps;
  positionsStale = sceneStale = true;
  redraw();
}

// ---------------------------------------------------------------- drawing

const pictures = new Map();
function picture(url) {
  if (!pictures.has(url)) {
    const image = new Image();
    image.onload = redraw;
    image.src = url.split("/").map(encodeURIComponent).join("/");
    pictures.set(url, image);
  }
  const image = pictures.get(url);
  return image.complete && image.naturalWidth ? image : null;
}

function redraw() {
  if (!frameAsked) {
    frameAsked = true;
    requestAnimationFrame(frame);
  }
}

function refresh() {
  if (sceneStale) {
    scene = JSON.parse(ui.scene());
    sceneStale = false;
    positionsStale = true;
  }
  if (positionsStale) {
    positions = JSON.parse(ui.positions());
    positionsStale = false;
  }
}

function frame() {
  frameAsked = false;
  if (!shown) return;
  // A slider moves several times a frame, and the map is laid out again for each value set
  const changes = Object.entries(optionsToSet);
  optionsToSet = {};
  for (const [name, value] of changes) tracker.set_option(name, value);
  if (settings.simulate) {
    dungeon.model.settle(3);
    positionsStale = true;
  }
  refresh();
  if (!cameras[shown]) fit();
  followPlayer();
  const began = performance.now();
  draw();
  drawMs = performance.now() - began;
  frameTimes.push(began);
  if (settings.simulate) redraw();
}

setInterval(() => {
  frameTimes = frameTimes.filter((time) => time > performance.now() - 1000);
  if (settings.show_fps) $("fps").textContent = `${frameTimes.length} fps  ${drawMs.toFixed(1)} ms`;
}, 250);

function moveCamera(x, y, zoom) {
  cameras[shown] = { x, y, zoom };
  dungeon.move_camera(x, y, zoom); // kept with the map
  redraw();
}

function fit() {
  const [left, top, right, bottom] = JSON.parse(ui.bounds());
  const zoom = Math.min(canvas.clientWidth / (right - left + 120), canvas.clientHeight / (bottom - top + 120), 3);
  moveCamera((left + right) / 2, (top + bottom) / 2, Math.max(zoom, 0.1));
}

// Centres the room the player has just gone into, if it is not all in view
function followPlayer() {
  const number = positions.player?.[2], room = number === undefined ? null : `${shown} ${scene.rooms[number].title}`;
  if (room === playerRoom) return;
  playerRoom = room;
  if (!settings.follow_player || room === null) return;
  const camera = cameras[shown], [x, y] = positions.rooms[number], margin = scene.thumb / 2 + 20;
  if (Math.abs(x - camera.x) > canvas.clientWidth / 2 / camera.zoom - margin || Math.abs(y - camera.y) > canvas.clientHeight / 2 / camera.zoom - margin) {
    moveCamera(x, y, camera.zoom);
  }
}

function linkPath(link) {
  const [ax, ay] = positions.rooms[link.a].map((value, i) => value + link.from[i]);
  const [bx, by] = positions.rooms[link.b].map((value, i) => value + link.to[i]);
  const distance = Math.hypot(bx - ax, by - ay);
  const reach = Math.max(Math.min(60, distance / 2.2), link.a === link.b ? 30 : 0);
  const out = (x, y, facing) => facing && [x + facing[0] * reach, y + facing[1] * reach];
  let first = out(ax, ay, link.facingA), second = out(bx, by, link.facingB);
  if (first && second && link.bowed && distance > 1) {
    let px = -(by - ay) / distance, py = (bx - ax) / distance;
    if (py < 0 || (py === 0 && px < 0)) { px = -px; py = -py; }
    const bow = distance * 0.3;
    first = [first[0] + px * bow, first[1] + py * bow];
    second = [second[0] + px * bow, second[1] + py * bow];
  }
  const path = new Path2D();
  path.moveTo(ax, ay);
  if (first && second) path.bezierCurveTo(...first, ...second, bx, by);
  else if (first || second) path.quadraticCurveTo(...(first || second), bx, by);
  else path.lineTo(bx, by);
  // The arrow's tip, and the point its line comes from
  const tip = link.arrow === "a" ? { x: ax, y: ay, from: first || second || [bx, by] } : { x: bx, y: by, from: second || first || [ax, ay] };
  return { path, tip };
}

function drawText(value, x, y, size, colour, align = "left", edge = 0) {
  context.font = `bold ${size}px system-ui, sans-serif`;
  context.textAlign = align;
  context.textBaseline = "middle";
  if (edge) {
    context.lineWidth = edge;
    context.strokeStyle = "black";
    context.strokeText(value, x, y);
  }
  context.fillStyle = colour;
  context.fillText(value, x, y);
}

const hatch = (() => {
  const tile = element("canvas", { width: 8, height: 8 }), lines = tile.getContext("2d");
  lines.strokeStyle = "#ffffff6e";
  lines.beginPath();
  for (const x of [-8, 0, 8]) {
    lines.moveTo(x, 8);
    lines.lineTo(x + 8, 0);
  }
  lines.stroke();
  return context.createPattern(tile, "repeat");
})();

// What pushes blocks apart: see ReachItem in gui/qt/graph_page.py
function drawPushes(zoom) {
  context.lineWidth = 1 / zoom;
  for (const { circle, boxes, reach, contact, fixed } of positions.pushes) {
    const fill = fixed ? hatch : "#ffffff1c";
    if (circle) {
      const [x, y, radius] = circle;
      for (const [size, dash, colour] of [[radius + reach / 2, 4, "#ffffffc8"], [radius, 1.5, "#ffffff6e"]]) {
        context.beginPath();
        context.arc(x, y, size, 0, 2 * Math.PI);
        if (size !== radius) {
          context.fillStyle = fill;
          context.fill();
        }
        context.setLineDash([dash / zoom, dash / zoom]);
        context.strokeStyle = colour;
        context.stroke();
      }
      context.setLineDash([]);
    }
    const grown = boxes.map(([left, top, right, bottom]) => [left - contact / 2, top - contact / 2, right - left + contact, bottom - top + contact, contact / 2]);
    if (!circle) {
      const whole = new Path2D();
      for (const box of grown) whole.roundRect(...box);
      context.fillStyle = fill;
      context.fill(whole);
    }
    // The outline of them all together: each one's, but for what is inside another
    context.strokeStyle = "#ffc85ae6";
    grown.forEach((box, at) => {
      context.save();
      grown.forEach((other, place) => {
        if (place === at) return;
        const outside = new Path2D();
        outside.rect(-1e6, -1e6, 2e6, 2e6);
        outside.roundRect(...other);
        context.clip(outside, "evenodd");
      });
      context.beginPath();
      context.roundRect(...box);
      context.stroke();
      context.restore();
    });
  }
}

function drawRooms(readable) {
  const half = scene.thumb / 2, scale = 512 / scene.thumb;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number];
    const image = room.compact || room.hidden ? null : picture(`rooms/${room.picture}.webp`);
    const outline = new Path2D();
    for (const [left, top, right, bottom] of room.pieces) {
      const wide = right - left, tall = bottom - top;
      if (image) context.drawImage(image, (left + half) * scale, (top + half) * scale, wide * scale, tall * scale, cx + left, cy + top, wide, tall);
      else {
        context.fillStyle = room.compact ? room.pale : room.hidden ? "#000" : "#444";
        context.fillRect(cx + left, cy + top, wide, tall);
      }
      outline.rect(cx + left, cy + top, wide, tall);
    }
    const hasPlayer = positions.player && positions.player[2] === number;
    context.lineWidth = hasPlayer ? 4 : 2;
    context.strokeStyle = hasPlayer ? "#e60000" : room.colour;
    context.stroke(outline);
    if (room.hidden) drawText("?", cx, cy, 40, "#555", "center");
    if (room.pinned) drawText("📌", cx + room.pieces[0][2] - 7, cy + room.pieces[0][1] + 8, 11, "white", "center");
  });
  if (!readable || !settings.labels) return;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number], [left, top] = room.pieces[0];
    if (room.compact) return drawText(room.title, cx, cy, 9, "#111", "center");
    context.font = "bold 11px system-ui, sans-serif";
    context.globalAlpha = 0.6;
    context.fillStyle = room.colour;
    context.fillRect(cx + left, cy + top, context.measureText(room.title).width + 7, 15);
    drawText(room.title, cx + left + 3, cy + top + 8, 11, "white");
    context.globalAlpha = 1;
  });
}

function drawLinks() {
  for (const link of scene.links) {
    const { path, tip } = linkPath(link);
    link.path = path;
    context.lineWidth = link.interior ? 1.5 : 3;
    context.strokeStyle = link.colour;
    context.setLineDash(link.dashed ? [7, 5] : []);
    context.stroke(path);
    if (link.arrow) {
      const angle = Math.atan2(tip.y - tip.from[1], tip.x - tip.from[0]);
      context.beginPath();
      context.moveTo(tip.x, tip.y);
      for (const side of [-0.4, 0.4]) context.lineTo(tip.x - 16 * Math.cos(angle + side), tip.y - 16 * Math.sin(angle + side));
      context.fillStyle = link.colour;
      context.fill();
    }
  }
  context.setLineDash([]);
}

function drawSquare(x, y, size, fill, edge, width) {
  context.fillStyle = fill;
  context.strokeStyle = edge;
  context.lineWidth = width;
  context.fillRect(x - size / 2, y - size / 2, size, size);
  context.strokeRect(x - size / 2, y - size / 2, size, size);
}

// A boss, or one of a kill room's enemies
function drawPlate(plate, x, y) {
  drawSquare(x, y, plate.size, plate.fill, plate.edge, 1);
  const image = plate.picture ? picture(plate.picture) : plate.boss && picture("icons/Skull.png");
  if (image) {
    const scale = (plate.size - 1.5) / Math.max(image.naturalWidth, image.naturalHeight);
    const wide = image.naturalWidth * scale, tall = image.naturalHeight * scale;
    context.drawImage(image, x - wide / 2, y - tall / 2, wide, tall);
  }
  // Not known
  if (plate.picture === null && plate.boss) drawText("?", x + plate.size / 2 - 3, y - plate.size / 2 + 3.5, 7, "white", "center", 1.5);
  else if (plate.picture === null) drawText("?", x, y + 0.5, 7, "#111", "center");
}

function drawDoorsAndChecks() {
  context.imageSmoothingEnabled = false;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number];
    for (const check of room.checks) drawSquare(cx + check.x, cy + check.y, scene.checkSize, check.fill, check.edge, 1.5);
    for (const plate of room.plates) drawPlate(plate, cx + plate.x, cy + plate.y);
    for (const door of room.doors) {
      context.beginPath();
      context.arc(cx + door.x, cy + door.y, door.radius, 0, 2 * Math.PI);
      context.fillStyle = door.fill;
      context.strokeStyle = door.edge;
      context.lineWidth = door.outline;
      context.fill();
      context.stroke();
    }
  });
}

function drawIcons(readable) {
  for (const icon of scene.icons) {
    const [cx, cy] = positions.rooms[icon.room], x = cx + icon.x, y = cy + icon.y;
    if (icon.lobby) {
      context.setLineDash([6, 4]);
      context.lineWidth = 2.5;
      context.strokeStyle = "#111";
      context.beginPath();
      context.moveTo(cx + icon.from[0], cy + icon.from[1]);
      context.lineTo(x, y);
      context.stroke();
      context.setLineDash([]);
    }
    context.fillStyle = icon.assumed ? "black" : "white";
    context.fillRect(x - 10, y - 10, 20, 20);
    // Reachable is a question mark, which the sheet of icons does not have
    const image = icon.assumed || icon.picture === "Reachable" ? null : picture(`icons/${icon.picture}.png`);
    if (image) context.drawImage(image, x - 8, y - 8, 16, 16);
    else drawText("?", x, y, 15, icon.assumed ? "white" : "#111", "center");
    if (icon.lobby && readable) drawText(icon.lobby.replaceAll("_", " "), x, y + (icon.below ? 19 : -19), 10, "white", "center", 3);
  }
  const size = scene.countSize;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number];
    for (const count of room.counts) {
      const image = picture(count.picture);
      if (image) context.drawImage(image, cx + count.x, cy + count.y, size, size);
      drawText(count.count, cx + count.x + size + 1, cy + count.y + size / 2, size, "white", "left", 1.2);
    }
  });
  context.imageSmoothingEnabled = true;
}

function drawPlayer() {
  if (!positions.player) return;
  const [x, y] = positions.player;
  context.lineWidth = 3;
  context.strokeStyle = "#e60000";
  context.beginPath();
  context.moveTo(x - 6, y - 6);
  context.lineTo(x + 6, y + 6);
  context.moveTo(x + 6, y - 6);
  context.lineTo(x - 6, y + 6);
  context.stroke();
}

function draw() {
  const ratio = devicePixelRatio, width = canvas.clientWidth, height = canvas.clientHeight;
  const { x, y, zoom } = cameras[shown];
  if (canvas.width !== Math.round(width * ratio) || canvas.height !== Math.round(height * ratio)) {
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
  }
  context.setTransform(1, 0, 0, 1, 0, 0);
  context.fillStyle = scene.background;
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.setTransform(zoom * ratio, 0, 0, zoom * ratio, (width / 2 - x * zoom) * ratio, (height / 2 - y * zoom) * ratio);
  context.lineJoin = "round";
  const readable = zoom * 11 >= 5;
  drawPushes(zoom);
  drawRooms(readable);
  drawLinks();
  drawDoorsAndChecks();
  drawIcons(readable);
  drawPlayer();
}

// ---------------------------------------------------------------- mouse

function worldPoint(event) {
  const { x, y, zoom } = cameras[shown];
  return [(event.offsetX - canvas.clientWidth / 2) / zoom + x, (event.offsetY - canvas.clientHeight / 2) / zoom + y];
}

function hitAt(event) {
  refresh();
  const [x, y] = worldPoint(event);
  for (const icon of scene.icons) {
    const [cx, cy] = positions.rooms[icon.room];
    if (icon.entranceOnly && Math.abs(cx + icon.x - x) < 11 && Math.abs(cy + icon.y - y) < 11) return { icon: icon.door, room: icon.room, name: icon.door };
  }
  for (let number = scene.rooms.length - 1; number >= 0; number--) {
    const [cx, cy] = positions.rooms[number], { doors, checks, plates } = scene.rooms[number];
    const within = (size) => (thing) => Math.abs(cx + thing.x - x) < size / 2 && Math.abs(cy + thing.y - y) < size / 2;
    const door = doors.find((door) => Math.hypot(cx + door.x - x, cy + door.y - y) < 8);
    if (door) return { door: door.name, room: number, name: door.name };
    const plate = plates.find((plate) => within(plate.size)(plate));
    if (plate) return { plate, room: number, name: plate.name };
    const check = checks.find(within(scene.checkSize));
    if (check) return { check: check.name, room: number, name: check.name };
  }
  // The paths are in map units, so the point is tested with no transform
  context.save();
  context.setTransform(1, 0, 0, 1, 0, 0);
  context.lineWidth = 9;
  const link = scene.links.findIndex((link) => link.tracked && link.path && context.isPointInStroke(link.path, x, y));
  context.restore();
  if (link >= 0) return { link, name: scene.links[link].name };
  for (let number = scene.rooms.length - 1; number >= 0; number--) {
    const [cx, cy] = positions.rooms[number], { pieces, title } = scene.rooms[number];
    if (pieces.some(([left, top, right, bottom]) => x > cx + left && x < cx + right && y > cy + top && y < cy + bottom)) return { room: number, name: title };
  }
  return { name: "" };
}

const ready = () => cameras[shown];

function clickPlate({ boss, enemy }, undo) {
  // undefined is None in Python: no pick
  if (boss) {
    if (undo) return ui.set_boss(...boss, undefined);
    pickPicture("Boss", contents.bosses.map((name) => ({ value: name, title: name, picture: `bosses/${name}.png` })), 72, (name) => ui.set_boss(...boss, name));
  } else if (ui.can_pick_enemies()) {
    if (undo) return dungeon.set_enemy(...enemy, undefined);
    const kinds = contents.enemies.map((kind) => ({ value: kind, title: kind, picture: `enemies/${kind}.png` }));
    const other = { value: contents.notAnEnemy, title: contents.notAnEnemy };
    pickPicture("Enemy", [...kinds, other], 48, (kind) => dungeon.set_enemy(...enemy, kind));
  }
}

canvas.onpointerdown = (event) => {
  if (!ready()) return;
  if (event.button === 1) event.preventDefault(); // no autoscroll
  canvas.setPointerCapture(event.pointerId);
  press = { hit: hitAt(event), button: event.button, at: [event.clientX, event.clientY], moved: false };
};
canvas.onpointermove = (event) => {
  if (!ready()) return;
  if (!press) {
    $("hover").textContent = hitAt(event).name;
    return;
  }
  const dx = event.clientX - press.at[0], dy = event.clientY - press.at[1], camera = cameras[shown];
  if (press.button !== 0 || (!press.moved && Math.hypot(dx, dy) < 4)) return;
  press.moved = true;
  press.at = [event.clientX, event.clientY];
  if (press.hit.room !== undefined) ui.drag(press.hit.room, dx / camera.zoom, dy / camera.zoom);
  else moveCamera(camera.x - dx / camera.zoom, camera.y - dy / camera.zoom, camera.zoom);
};
canvas.onpointerup = (event) => {
  if (!press) return;
  const { hit, button, moved } = press;
  press = null;
  if (moved) dungeon.drop();
  else if (hit.link !== undefined) {
    if (button === 1) {
      const error = ui.toggle_join(hit.link);
      if (error) $("hover").textContent = error;
    }
    if (button === 2) ui.remove_link(hit.link);
  } else if (button === 0 && event.ctrlKey) {
    if (hit.room !== undefined) ui.toggle_pinned(hit.room);
  } else if (button === 0 || button === 2) {
    // A click sets something, and a right click takes it back
    const undo = button === 2;
    if (hit.icon) dungeon.set_entrance_used(hit.icon, !undo);
    else if (hit.plate) clickPlate(hit.plate, undo);
    else if (hit.check) tracker.set_collected(hit.check, !undo);
    else if (hit.door && !undo) dungeon.click_door(hit.door);
    else if (!hit.name && !undo) dungeon.cancel_link();
  }
};
canvas.oncontextmenu = (event) => event.preventDefault();
canvas.onwheel = (event) => {
  event.preventDefault();
  if (!ready()) return;
  // The point under the mouse stays there
  const camera = cameras[shown], [x, y] = worldPoint(event);
  const zoom = Math.min(Math.max(camera.zoom * Math.exp(-event.deltaY / 600), 0.1), 8), scale = camera.zoom / zoom;
  moveCamera(x + (camera.x - x) * scale, y + (camera.y - y) * scale, zoom);
};
canvas.ondblclick = (event) => {
  if (!ready() || hitAt(event).name) return;
  const [x, y] = worldPoint(event);
  const rooms = JSON.parse(ui.rooms_to_add()).map(({ tile, title }) => ({ value: tile, title, picture: `rooms/${tile.join("_")}.webp` }));
  pickPicture("Add supertile", rooms, 100, (tile) => ui.add_tile(...tile, x, y), false);
};
new ResizeObserver(redraw).observe(canvas);

// ---------------------------------------------------------------- menus

function showDungeon(name) {
  shown = name;
  dungeon = tracker.maps.get(name);
  tracker.show(name);
  for (const tab of $("tabs").children) tab.classList.toggle("on", tab.dataset.name === name);
  page.mapChanged();
}

function openFile() {
  if (tracker) $("file").click();
}
$("file").onchange = async (event) => {
  const [file] = event.target.files;
  if (file) await tracker.open_text(await file.text(), file.name);
  event.target.value = ""; // so the same file can be picked again
};
function saveFile() {
  if (!tracker) return;
  const link = element("a", { href: URL.createObjectURL(new Blob([tracker.tracker_file()])), download: "tracker.yaml" });
  link.click();
  URL.revokeObjectURL(link.href);
}

$("new").onclick = () => tracker?.new_map();
$("open").onclick = openFile;
$("save").onclick = saveFile;
$("autosave").onclick = () => tracker?.set_autosave($("autosave").ariaChecked !== "true");
addEventListener("keydown", (event) => {
  if (document.querySelector("dialog[open]")) return;
  // A browser keeps Ctrl+N for itself
  const shortcut = event.ctrlKey && !event.shiftKey && !event.altKey && { o: openFile, s: saveFile }[event.key.toLowerCase()];
  if (shortcut) {
    event.preventDefault();
    shortcut();
  } else if (event.key === "Escape") dungeon?.cancel_link();
});
addEventListener("pagehide", () => tracker?.save_now());

const actions = {
  fit,
  relayout: () => dungeon.relayout(),
  tracking: (on) => (on ? tracker.start_tracking() : tracker.stop_tracking()),
  reconnect: () => tracker.start_tracking(),
  device: (uri) => tracker.start_tracking.callKwargs({ device: uri }),
  refresh_devices: () => { tracker.devices_wanted = true; },
  reveal_all: () => tracker.reveal_all(),
};

async function start() {
  const began = performance.now();
  const python = await loadPyodide();
  await python.loadPackage(["pyyaml", "pillow", "micropip"], { messageCallback() {} });
  await python.pyimport("micropip").install("protobuf");
  python.unpackArchive(await (await fetch("python.zip")).arrayBuffer(), "zip");
  ui = python.pyimport("page").Page();
  tracker = ui.tracker;
  contents = JSON.parse(ui.contents());
  settings = contents.settings;
  buildPanels(contents.panels, settings, (name, value) => { optionsToSet[name] = value; redraw(); }, actions);
  $("help").append(...Object.entries(contents.about).map(([title, html]) => {
    const item = element("button", { textContent: title, onclick: () => askQuestion(title, html, ["OK"], { isHtml: true }) });
    item.setAttribute("role", "menuitem");
    return item;
  }));
  $("tabs").append(...contents.dungeons.map((name) => {
    const tab = element("button", { textContent: name.replaceAll("_", " "), onclick: () => showDungeon(name) });
    tab.dataset.name = name;
    return tab;
  }));
  showDungeon(contents.dungeons.includes(settings.tab) ? settings.tab : contents.dungeons[0]);
  ui.start();
  optionShown();
  console.log(`Started in ${Math.round(performance.now() - began)} ms`);
}

start().catch((error) => {
  console.error(error);
  $("status").textContent = `Failed to start: ${error.message.trim().split("\n").at(-1)}`;
});

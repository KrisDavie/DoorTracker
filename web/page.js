// Draws the map and handles mouse input. page.py supplies what to draw, and handles the clicks.

const canvas = $("map"), context = canvas.getContext("2d");
let ui; // page.py's Page
let tracker; // ui.tracker
let dungeon; // the DungeonMap shown
let contents; // the result of page.py's contents()
let settings = {}; // a copy of tracker.settings
let scene = { rooms: [], icons: [], links: [] };
let positions = { rooms: [], player: null, pushes: [], links: [] };
const cameras = {}; // dungeon name -> {x, y, zoom}. (x, y) is the centre of the view, in world coordinates
let shown = null; // name of the dungeon shown
let sceneStale = false, positionsStale = false, heldStale = true, hoverStale = false, frameAsked = false;
let optionsToSet = {}; // settings changed in the panels since the last frame
let frameTimes = [], drawMs = 0;
let mouse = null; // [x, y] of the mouse in CSS pixels from the canvas's top left corner. null when it is not over the canvas
let hover = { text: "" }; // the result of hitAt(mouse)
let focusedRoom = null; // index of the room last hovered: see updateHover. Links that do not touch it are faded
// The button held down on the canvas, or null: {pointer, button, at, moved}. pointer is its pointerId. at is the
// [clientX, clientY] the next drag step is measured from. moved is true once the press has become a drag
let press = null;
let menuAt = [0, 0]; // clientX and clientY of the last pointerup. showMenu opens the context menu there

// ---------------------------------------------------------------- called by page.py

globalThis.page = {
  mapChanged() { sceneStale = true; redraw(); },
  mapReplaced(name, savedCamera) {
    const camera = JSON.parse(savedCamera);
    if (camera) cameras[name] = { x: camera[0], y: camera[1], zoom: camera[2] };
    else delete cameras[name]; // frame() fits a map that has no camera
    if (name === shown) page.mapChanged();
  },
  roomsMoved() { positionsStale = true; redraw(); },
  cameraMoved(name, x, y, zoom) {
    cameras[name] = { x, y, zoom };
    if (name === shown) redraw();
  },
  heldChanged() { heldStale = true; page.mapChanged(); },
  ask(title, text, answers, isWarning) { return askQuestion(title, text, JSON.parse(answers), { isHtml: isWarning, isWarning }); },
  warn(title, text) { askQuestion(title, text, ["OK"]); },
  // The pickers and the menu return a promise of the value picked, or of null if nothing was picked
  pickBoss() { return pickPicture("Boss", [{ groups: [inRows(contents.bosses, 5)] }], 72); },
  pickEnemy() { return pickPicture("Enemy", [{ groups: [inRows(contents.enemies, 10)] }], 48); },
  pickIcon(waysIn) { return pickPicture("Annotate door", [{ groups: [contents.icons, JSON.parse(waysIn)] }], 40); },
  async pickTile(name, unavailableTiles) {
    const unavailable = new Set(JSON.parse(unavailableTiles).map(String));
    const pages = contents.tilePages.map(({ title, groups }) => ({
      title,
      groups: groups.map((group) => group.map((choice) => ({ ...choice, taken: unavailable.has(String(choice.value)) }))),
    }));
    const first = Math.max(0, contents.tilePages.findIndex((page) => page.dungeon === name));
    const tile = await pickPicture("Add supertile", pages, 100, { first, pixels: false });
    return tile && JSON.stringify(tile);
  },
  showMenu(entries) { return showContextMenu(...menuAt, JSON.parse(entries)); },
  highlightDungeon(name) { for (const tab of $("tabs").children) tab.classList.toggle("player", tab.dataset.name === name); },
  selectDungeon(name) { showDungeon(name); },
  showAutosave(on) { $("autosave").ariaChecked = String(on); },
  showOption(name, value, enabled) {
    settings[name] = JSON.parse(value);
    if (controls[name]) {
      controls[name].show(settings[name]);
      controls[name].input.disabled = !enabled;
    }
    optionShown(name);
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

// Applies a setting change on the page. If the setting also changes the map, the tracker calls mapChanged or roomsMoved
function optionShown(name) {
  $("fps").hidden = !settings.show_fps;
  showItemsOpen(settings.show_items);
  if (name === "show_checks") sceneStale = true;
  else if (name === "show_repulsion") positionsStale = true;
  else if (name === "mode") heldStale = true; // the mode decides which slots are shown
  redraw();
}

// Runs work with the wait cursor shown. Used for layouts, which can block the page for a few seconds
function showWaitCursor(work) {
  document.documentElement.classList.add("waiting");
  // Delayed, so that the browser draws the cursor before work blocks it
  setTimeout(() => {
    try {
      work();
    } finally {
      document.documentElement.classList.remove("waiting");
    }
  }, 50);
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
    positionsStale = hoverStale = true;
    // hover and focusedRoom hold indexes into the old scene, so reset them. frame() computes them again
    hover = { text: "" };
    focusedRoom = null;
  }
  if (positionsStale) {
    positions = JSON.parse(ui.positions());
    positionsStale = false;
    for (const [number, link] of scene.links.entries()) Object.assign(link, linkPath(positions.links[number]));
  }
}

function frame() {
  frameAsked = false;
  if (!shown) return;
  // A slider can fire several times per frame, and each set_option lays the map out again. Only apply the last value
  const changes = Object.entries(optionsToSet);
  optionsToSet = {};
  for (const [name, value] of changes) tracker.set_option(name, value);
  if (settings.simulate) {
    dungeon.model.settle(3);
    positionsStale = true;
  }
  refresh();
  if (heldStale) {
    heldStale = false;
    showHeld(JSON.parse(ui.held()));
  }
  if (!cameras[shown]) fit();
  if (hoverStale && !press) updateHover();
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
  dungeon.move_camera(x, y, zoom); // the DungeonMap saves the camera with the map
  redraw();
}

function fit() {
  moveCamera(...JSON.parse(ui.fit(canvas.clientWidth, canvas.clientHeight)));
}

// Builds a Path2D from a drawing.py Curve
function linkPath({ start, controls, end, arrow }) {
  const path = new Path2D();
  path.moveTo(...start);
  if (controls.length === 2) path.bezierCurveTo(...controls[0], ...controls[1], ...end);
  else if (controls.length === 1) path.quadraticCurveTo(...controls[0], ...end);
  else path.lineTo(...end);
  return { path, arrow };
}

// Truncates text to fit width, measured in the context's current font
function shorten(value, width) {
  if (context.measureText(value).width <= width) return value;
  while (value && context.measureText(`${value}…`).width > width) value = value.slice(0, -1);
  return `${value}…`;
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

// Draws the repulsion shapes: see ReachItem in gui/qt/graph_page.py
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
    // Stroke the outline of the boxes' union: each box's outline, clipped to exclude the other boxes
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

// A pushpin on a white disc, 20 across: see _paint_pin in gui/qt/graph_page.py
function drawPin(left, top) {
  const disc = (x, y, radius, fill, edge) => {
    context.beginPath();
    context.arc(left + x, top + y, radius, 0, 2 * Math.PI);
    context.fillStyle = fill;
    context.fill();
    if (!edge) return;
    context.lineWidth = 1;
    context.strokeStyle = edge;
    context.stroke();
  };
  disc(10, 10, 10, "#ffffffeb", "#222");
  context.lineWidth = 1.6;
  context.lineCap = "round";
  context.beginPath();
  context.moveTo(left + 9.2, top + 10.8);
  context.lineTo(left + 4, top + 16);
  context.stroke();
  context.lineCap = "butt";
  disc(12, 8, 4.8, "#e53935", "#7a1512");
  disc(11.8, 6.2, 1.4, "#ff8a80");
}

function drawRooms(readable) {
  // scale converts world units to pixels of a room's picture, which is scene.supertile pixels wide and drawn scene.thumb wide
  const half = scene.thumb / 2, scale = scene.supertile / scene.thumb;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number];
    const image = room.compact || room.hidden ? null : picture(room.picture);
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
    if (room.keptExpanded) {
      context.lineWidth = 6;
      context.strokeStyle = "#18c418";
      context.stroke(outline);
    }
    context.lineWidth = hasPlayer ? 4 : 2;
    context.strokeStyle = hasPlayer ? "#e60000" : room.colour;
    context.stroke(outline);
    if (room.hidden) drawText("?", cx, cy, 40, "#555", "center");
    if (room.pinned) drawPin(cx + room.pieces[0][2] - 23, cy + room.pieces[0][1] + 3);
  });
  if (!readable || !settings.labels) return;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number], [left, top, right] = room.pieces[0];
    context.font = "bold 11px system-ui, sans-serif";
    if (room.compact) return drawText(shorten(room.title, right - left - 6), cx, cy, 11, "#111", "center");
    context.globalAlpha = 0.6;
    context.fillStyle = room.colour;
    context.fillRect(cx + left, cy + top, context.measureText(room.title).width + 7, 15);
    drawText(room.title, cx + left + 3, cy + top + 8, 11, "white");
    context.globalAlpha = 1;
  });
}

function drawLinks() {
  const isStrong = (link) => focusedRoom !== null && !link.interior && (link.a === focusedRoom || link.b === focusedRoom);
  // The links that touch the focused room are drawn last, so that they are on top of the others
  for (const link of [...scene.links.filter((link) => !isStrong(link)), ...scene.links.filter(isStrong)]) {
    const { path, arrow } = link, strong = isStrong(link);
    const colour = focusedRoom === null || link.interior || strong ? link.colour : scene.fadedLink;
    context.lineWidth = link.interior ? 1.5 : strong ? 4 : 3;
    context.strokeStyle = colour;
    context.setLineDash(link.dashed ? [7, 5] : []);
    context.stroke(path);
    if (arrow) {
      const [[x, y], [fromX, fromY]] = arrow, angle = Math.atan2(y - fromY, x - fromX);
      context.beginPath();
      context.moveTo(x, y);
      for (const side of [-0.4, 0.4]) context.lineTo(x - 16 * Math.cos(angle + side), y - 16 * Math.sin(angle + side));
      context.fillStyle = colour;
      context.fill();
    }
  }
  context.setLineDash([]);
}

// A dashed line from the first door of a link in progress to the mouse
function drawLinking() {
  if (!scene.linking || !mouse) return;
  const [cx, cy] = positions.rooms[scene.linking.room], [dx, dy] = scene.linking.from;
  context.lineWidth = 2;
  context.strokeStyle = scene.linkingColour;
  context.setLineDash([8, 4]);
  context.beginPath();
  context.moveTo(cx + dx, cy + dy);
  context.lineTo(...worldPoint(mouse));
  context.stroke();
  context.setLineDash([]);
}

function drawSquare(x, y, size, fill, edge, width) {
  context.fillStyle = fill;
  context.strokeStyle = edge;
  context.lineWidth = width;
  context.fillRect(x - size / 2, y - size / 2, size, size);
  context.strokeRect(x - size / 2, y - size / 2, size, size);
}

// Draws the plate of a boss or of a kill room enemy, centred on (x, y)
function drawPlate(plate, x, y) {
  drawSquare(x, y, plate.size, plate.fill, plate.edge, 1);
  const image = plate.picture && picture(plate.picture);
  if (image) {
    const scale = (plate.size - 1.5) / Math.max(image.naturalWidth, image.naturalHeight);
    const wide = image.naturalWidth * scale, tall = image.naturalHeight * scale;
    context.drawImage(image, x - wide / 2, y - tall / 2, wide, tall);
  }
  // "?" for an unset boss goes on the skull's corner. For an unset enemy it is drawn instead of a picture
  if (plate.unpicked) drawText("?", x + plate.size / 2 - 3, y - plate.size / 2 + 3.5, 7, "white", "center", 1.5);
  else if (plate.picture === null) drawText("?", x, y + 0.5, 7, "#111", "center");
}

function drawDoorsAndChecks() {
  context.imageSmoothingEnabled = false;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number];
    for (const check of room.checks) {
      drawSquare(cx + check.x, cy + check.y, scene.checkSize, check.fill, check.edge, 1.5);
      const image = check.picture && picture(check.picture);
      if (image) {
        const tall = check.pictureHeight, wide = tall * image.naturalWidth / image.naturalHeight;
        context.globalAlpha = check.pictureOpacity;
        context.drawImage(image, cx + check.x - wide / 2, cy + check.y - tall / 2, wide, tall);
        context.globalAlpha = 1;
      }
    }
    for (const plate of room.plates) drawPlate(plate, cx + plate.x, cy + plate.y);
    for (const door of room.doors) {
      const underMouse = door.name === hover.door;
      context.beginPath();
      context.arc(cx + door.x, cy + door.y, underMouse ? scene.doorRadius + 2 : door.radius, 0, 2 * Math.PI);
      context.fillStyle = door.fill;
      context.strokeStyle = door.edge;
      context.lineWidth = underMouse ? 2.5 : door.outline;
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
    drawSquare(x, y, icon.lobby ? 20 : 18, icon.assumed ? "black" : "white", icon.lobby ? "#111" : "white", icon.lobby ? 2 : 1);
    const image = icon.assumed || !icon.picture ? null : picture(icon.picture);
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

const playerHeads = {};
// encoded: 16x16 RGBA pixels, in base64
function playerHead(encoded) {
  if (!playerHeads[encoded]) {
    const pixels = Uint8ClampedArray.from(atob(encoded), (byte) => byte.charCodeAt(0));
    playerHeads[encoded] = element("canvas", { width: 16, height: 16 });
    playerHeads[encoded].getContext("2d").putImageData(new ImageData(pixels, 16), 0, 0);
  }
  return playerHeads[encoded];
}

// Draws the player's head sprite, or a cross if the scene has none
function drawPlayer() {
  if (!positions.player) return;
  const [x, y] = positions.player;
  if (scene.playerHead) {
    context.imageSmoothingEnabled = false;
    context.drawImage(playerHead(scene.playerHead), x - 8, y - 8, 16, 16);
    context.imageSmoothingEnabled = true;
    return;
  }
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
  drawLinking();
}

// ---------------------------------------------------------------- mouse

// Converts a point in CSS pixels from the canvas's top left corner to world coordinates
function worldPoint([left, top]) {
  const { x, y, zoom } = cameras[shown];
  return [(left - canvas.clientWidth / 2) / zoom + x, (top - canvas.clientHeight / 2) / zoom + y];
}

// The topmost thing at a canvas point: {text, room, and at most one of icon, door, plate, check and link}.
// icon and plate are objects from the scene. door and check are names. room and link are indexes into scene.rooms and
// scene.links. A hit on a count has tip, the text of its tooltip, and none of the five
function hitAt(point) {
  const [x, y] = worldPoint(point), { zoom } = cameras[shown];
  const icon = scene.icons.findLast((icon) => {
    const [cx, cy] = positions.rooms[icon.room];
    return Math.abs(cx + icon.x - x) < 11 && Math.abs(cy + icon.y - y) < 11;
  });
  if (icon) return { icon, room: icon.room, text: icon.text };

  // Doors and checks have a minimum hit radius in screen pixels, so they can be clicked when zoomed out
  let nearest = Infinity, doorHit = null;
  scene.rooms.forEach(({ doors }, number) => {
    const [cx, cy] = positions.rooms[number];
    for (const door of doors) {
      const distance = Math.hypot(cx + door.x - x, cy + door.y - y);
      if (distance < nearest && distance <= Math.max(door.radius, 6 / zoom) + 1) {
        nearest = distance;
        doorHit = { door: door.name, room: number, text: door.text };
      }
    }
  });
  if (doorHit) return doorHit;
  for (let number = scene.rooms.length - 1; number >= 0; number--) {
    const [cx, cy] = positions.rooms[number], { checks, plates, counts } = scene.rooms[number];
    const within = (thing, reach) => Math.abs(cx + thing.x - x) <= reach && Math.abs(cy + thing.y - y) <= reach;
    const plate = plates.find((plate) => within(plate, plate.size / 2));
    if (plate) return { plate, room: number, text: plate.text };
    const check = checks.find((check) => within(check, Math.max(scene.checkSize / 2, 5 / zoom)));
    if (check) return { check: check.name, room: number, text: check.text };
    const count = counts.find(({ x: left, y: top }) => x >= cx + left && x <= cx + left + scene.countSize * 3 && y >= cy + top && y <= cy + top + scene.countSize);
    if (count) return { room: number, text: count.text, tip: count.text };
  }

  const roomNumber = scene.rooms.findLastIndex(({ pieces }, number) => {
    const [cx, cy] = positions.rooms[number];
    return pieces.some(([left, top, right, bottom]) => x >= cx + left && x <= cx + right && y >= cy + top && y <= cy + bottom);
  });
  const room = roomNumber < 0 ? undefined : roomNumber;
  // The paths and the point are both in world coordinates, so test with the identity transform
  context.save();
  context.setTransform(1, 0, 0, 1, 0, 0);
  context.setLineDash([]);
  context.lineWidth = 9;
  const link = scene.links.findLastIndex((link) => context.isPointInStroke(link.path, x, y));
  context.restore();
  if (link >= 0) return { link, room, text: scene.links[link].text };
  return room === undefined ? { text: "" } : { room, text: scene.rooms[room].text };
}

// Serialises a hitAt result for page.py's Page._hit
const found = (hit) => JSON.stringify({
  icon: hit.icon?.door, door: hit.door, link: hit.link, boss: hit.plate?.boss, enemy: hit.plate?.enemy, check: hit.check, room: hit.room,
});

function updateHover() {
  hoverStale = false;
  hover = mouse ? hitAt(mouse) : { text: "" };
  // Hovering a link keeps the current focus, so the focus does not change as the mouse follows the link across rooms
  if (hover.link === undefined) focusedRoom = hover.room ?? null;
  $("hover").textContent = scene.linking ? `${scene.linking.text}   ${hover.text}` : hover.text;
  canvas.title = hover.tip ?? "";
}

function mouseMoved(point) {
  mouse = point;
  refresh();
  const before = [hover.door, focusedRoom];
  updateHover();
  if (scene.linking || before[0] !== hover.door || before[1] !== focusedRoom) redraw();
}

const ready = () => cameras[shown];

// gui/Doors/mouse.py decides what a click does. It is passed the hit computed at pointerdown, not at pointerup

canvas.onpointerdown = (event) => {
  if (!ready() || press) return;
  if (event.button === 1) event.preventDefault(); // prevent middle-click autoscroll
  mouseMoved([event.offsetX, event.offsetY]);
  if (event.button === 0 && event.ctrlKey) return ui.ctrl_click(found(hover));
  canvas.setPointerCapture(event.pointerId);
  ui.press(found(hover));
  press = { pointer: event.pointerId, button: event.button, at: [event.clientX, event.clientY], moved: false };
};
// Only the pointer that started the press is tracked, so a second finger is ignored. A mouse's buttons share one pointer
const pressedBy = (event) => press?.pointer === event.pointerId;
canvas.onpointermove = (event) => {
  if (!ready()) return;
  if (!press) return mouseMoved([event.offsetX, event.offsetY]);
  if (!pressedBy(event)) return;
  mouse = [event.offsetX, event.offsetY];
  const dx = event.clientX - press.at[0], dy = event.clientY - press.at[1], camera = cameras[shown];
  if (press.button !== 0 || (!press.moved && Math.hypot(dx, dy) < 4)) return;
  press.moved = true;
  press.at = [event.clientX, event.clientY];
  if (!ui.drag(dx / camera.zoom, dy / camera.zoom)) moveCamera(camera.x - dx / camera.zoom, camera.y - dy / camera.zoom, camera.zoom);
};
// With two buttons down, pointerup only fires when the last one is released. That ends the press, whichever button it is
canvas.onpointerup = async (event) => {
  if (!pressedBy(event)) return;
  const clicked = !press.moved && event.button === press.button ? event.button : null;
  press = null;
  menuAt = [event.clientX, event.clientY];
  const picked = await ui.release(clicked, ...worldPoint([event.offsetX, event.offsetY]));
  if (picked === "Fit to window") fit();
  else if (picked === "Re-layout") relayout();
};
canvas.onpointercancel = async (event) => {
  if (!pressedBy(event)) return;
  press = null;
  await ui.release(null, 0, 0);
};
canvas.onpointerleave = () => { if (ready() && !press) mouseMoved(null); };
canvas.onwheel = (event) => {
  event.preventDefault();
  if (!ready()) return;
  // Zoom about the point under the mouse
  const camera = cameras[shown], [x, y] = worldPoint([event.offsetX, event.offsetY]);
  const [least, most] = contents.zoom;
  const zoom = Math.min(Math.max(camera.zoom * Math.exp(-event.deltaY / 600), least), most), scale = camera.zoom / zoom;
  moveCamera(x + (camera.x - x) * scale, y + (camera.y - y) * scale, zoom);
};
canvas.ondblclick = async (event) => {
  if (!ready()) return;
  mouseMoved([event.offsetX, event.offsetY]);
  await ui.double_click(found(hover), ...worldPoint(mouse));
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
  event.target.value = ""; // reset, so that picking the same file again fires onchange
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
  // No Ctrl+N: browsers reserve it
  const shortcut = event.ctrlKey && !event.shiftKey && !event.altKey && { o: openFile, s: saveFile }[event.key.toLowerCase()];
  if (shortcut) {
    event.preventDefault();
    shortcut();
  } else if (event.key === "Escape") dungeon?.cancel_link();
});
addEventListener("pagehide", () => tracker?.save_now());

function relayout() {
  const map = dungeon;
  showWaitCursor(() => map.relayout());
}

function setOption(name, value) {
  if (contents.slowOptions.includes(name)) return showWaitCursor(() => tracker.set_option(name, value));
  optionsToSet[name] = value;
  redraw();
}

const actions = {
  fit,
  relayout,
  tracking: (on) => tracker.set_tracking(on),
  device: (uri) => tracker.pick_device(uri),
};
// The Tracking panel's buttons call Tracker.press
const trackingButtons = () => Object.fromEntries(contents.trackingButtons.map((name) => [name, () => tracker.press(name)]));

function unpack(python, zip) {
  python.FS.writeFile("/tmp/python.zip", new Uint8Array(zip));
  python.runPython("import shutil; shutil.unpack_archive('/tmp/python.zip', '/home/pyodide')");
}

// Returns a snapshot of Python's memory, taken after importing preload.py. Making one takes most of the startup time, so
// it is cached in Cache Storage for the next visit. It is made again when the hash of python.zip, Pyodide's URL (which
// contains its version) or the user agent changes. Returns null if Cache Storage is unavailable: making a snapshot on
// every visit would be slower than starting without one.
async function pythonMemory(zip) {
  let cache, madeFrom;
  try {
    cache = await caches.open("DoorTracker");
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", zip)).join(".");
    madeFrom = `${hash} ${$("pyodide").src} ${navigator.userAgent}`;
    const kept = await cache.match("python-memory");
    if (kept?.headers.get("Made-From") === madeFrom) {
      const memory = new Uint8Array(await kept.arrayBuffer());
      // Pyodide does not validate a snapshot, and can hang on a truncated one
      if (memory.length === Number(kept.headers.get("Size"))) return memory;
    }
  } catch (error) {
    console.warn(error);
    return null;
  }
  const python = await loadPyodide({ _makeSnapshot: true });
  unpack(python, zip);
  python.runPython("import preload");
  const memory = python.makeMemorySnapshot();
  cache.put("python-memory", new Response(memory, { headers: { "Made-From": madeFrom, Size: memory.length } })).catch(console.warn);
  return memory;
}

// Loads Pyodide from a snapshot. Pyodide 314 does not grow the WebAssembly memory to fit the snapshot, so a snapshot
// larger than the initial memory fails to load. createPyodideModule grows the memory first to work around that
async function loadMemory(memory) {
  async function createPyodideModule(options) {
    const { default: create } = await import($("pyodide").src.replace("pyodide.js", "pyodide.asm.mjs"));
    const module = await create(options);
    module._malloc(memory.length); // grows the memory. Never freed: the snapshot overwrites the whole heap
    return module;
  }
  return loadPyodide({ _loadSnapshot: memory, createPyodideModule });
}

// Starts Python and returns the imported page module
async function importPage() {
  const zip = await (await fetch(`python.zip?${build}`)).arrayBuffer();
  try {
    const memory = await pythonMemory(zip);
    if (memory) {
      // A new Pyodide is loaded even if the snapshot was just made: the instance that made it cannot run the page
      const python = await loadMemory(memory);
      unpack(python, zip); // the snapshot does not include the file system
      return python.pyimport("page");
    }
  } catch (error) {
    console.warn("Starting without the saved memory:", error);
    await globalThis.caches?.delete("DoorTracker").catch(console.warn);
  }
  const python = await loadPyodide();
  unpack(python, zip);
  python.pyimport("preload");
  return python.pyimport("page");
}

// This page's build ID: see build.py. Empty in an index.html from before build IDs existed, which outOfDate reloads
const build = document.querySelector("meta[name=build]")?.content ?? "";

// Whether a newer build has been deployed. The browser can serve a cached index.html for 10 minutes after a deploy, while
// the files it has not cached come from the new build. The caller reloads to get the new index.html. Returns true at most
// once per build, so a page that is still old after the reload starts anyway
async function outOfDate() {
  try {
    const latest = (await (await fetch("build.txt", { cache: "no-store" })).text()).trim();
    if (latest === build || sessionStorage.getItem("reloaded for") === latest) return false;
    sessionStorage.setItem("reloaded for", latest);
    return true;
  } catch (error) {
    console.warn(error);
    return false;
  }
}

async function start() {
  const began = performance.now();
  const imported = importPage();
  if (await outOfDate()) {
    imported.catch(() => {}); // abandoned: the page is about to reload
    return location.reload();
  }
  ui = (await imported).Page();
  tracker = ui.tracker;
  contents = JSON.parse(ui.contents());
  settings = contents.settings;
  buildPanels(contents.panels, settings, setOption, { ...actions, ...trackingButtons() });
  buildItems(contents.items, {
    clickSlot: (number, step) => ui.click_slot(number, step),
    clickHearts: (step) => tracker.click_hearts(step),
    clickSmallKeys: (name, step) => tracker.click_small_keys(name, step),
    clickBigKey: (name, step) => tracker.click_big_key(name, step),
    toggle: () => tracker.set_option("show_items", !settings.show_items),
  });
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

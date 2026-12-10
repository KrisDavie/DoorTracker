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
let sceneStale = false, positionsStale = false, heldStale = true, hoverStale = false, frameAsked = false;
let optionsToSet = {}; // changed in the panels since the last frame
let playerRoom = null; // title of the room the player was last drawn in
let frameTimes = [], drawMs = 0;
let mouse = null; // where the mouse is over the map, from the canvas's top left corner
let hover = { text: "" }; // what it is over: see hitAt
let focusedRoom = null; // number of the room it is over. Links that do not touch it are faded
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
  heldChanged() { heldStale = true; page.mapChanged(); },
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
  showItemsOpen(settings.show_items);
  positionsStale = sceneStale = heldStale = true; // which items there are goes by the seed's mode
  redraw();
}

// Laying out a big map can take a few seconds, and the page does nothing else meanwhile
function showWaitCursor(work) {
  document.documentElement.classList.add("waiting");
  // Later, so that the cursor is drawn first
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
    // These have the last scene's numbers
    hover = { text: "" };
    focusedRoom = null;
  }
  if (positionsStale) {
    positions = JSON.parse(ui.positions());
    positionsStale = false;
    for (const link of scene.links) Object.assign(link, linkPath(link));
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
  if (heldStale) {
    heldStale = false;
    showHeld(JSON.parse(ui.held()));
  }
  if (!cameras[shown]) fit();
  followPlayer();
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

// The text, or as much of it as fits. In the context's font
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
  // The strong ones last, over the others
  for (const link of [...scene.links.filter((link) => !isStrong(link)), ...scene.links.filter(isStrong)]) {
    const { path, tip } = link, strong = isStrong(link);
    const colour = focusedRoom === null || link.interior || strong ? link.colour : scene.fadedLink;
    context.lineWidth = link.interior ? 1.5 : strong ? 4 : 3;
    context.strokeStyle = colour;
    context.setLineDash(link.dashed ? [7, 5] : []);
    context.stroke(path);
    if (link.arrow) {
      const angle = Math.atan2(tip.y - tip.from[1], tip.x - tip.from[0]);
      context.beginPath();
      context.moveTo(tip.x, tip.y);
      for (const side of [-0.4, 0.4]) context.lineTo(tip.x - 16 * Math.cos(angle + side), tip.y - 16 * Math.sin(angle + side));
      context.fillStyle = colour;
      context.fill();
    }
  }
  context.setLineDash([]);
}

// From the first door of a link being made to the mouse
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
// encoded: 16 by 16 pixels of red, green, blue and alpha, in base 64
function playerHead(encoded) {
  if (!playerHeads[encoded]) {
    const pixels = Uint8ClampedArray.from(atob(encoded), (byte) => byte.charCodeAt(0));
    playerHeads[encoded] = element("canvas", { width: 16, height: 16 });
    playerHeads[encoded].getContext("2d").putImageData(new ImageData(pixels, 16), 0, 0);
  }
  return playerHeads[encoded];
}

// The player's head, or a cross until it has been read from the game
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

// The place on the map at a point of the canvas
function worldPoint([left, top]) {
  const { x, y, zoom } = cameras[shown];
  return [(left - canvas.clientWidth / 2) / zoom + x, (top - canvas.clientHeight / 2) / zoom + y];
}

// What is at a point of the canvas: its text, the number of the room it is on if it is on one, and one of icon, door,
// plate, check or link if it is one of those. link is a number; for one the player did not make it is null
function hitAt(point) {
  const [x, y] = worldPoint(point), { zoom } = cameras[shown];
  const icon = scene.icons.findLast((icon) => {
    const [cx, cy] = positions.rooms[icon.room];
    return Math.abs(cx + icon.x - x) < 11 && Math.abs(cy + icon.y - y) < 11;
  });
  if (icon) return { icon, room: icon.room, text: icon.text };

  // Doors and checks can be hit from a few pixels away, however far out the view is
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
  // The paths are in map units, so the point is tested with no transform
  context.save();
  context.setTransform(1, 0, 0, 1, 0, 0);
  context.setLineDash([]);
  context.lineWidth = 9;
  const link = scene.links.findLastIndex((link) => context.isPointInStroke(link.path, x, y));
  context.restore();
  if (link >= 0) return { link: scene.links[link].tracked ? link : null, room, text: scene.links[link].text };
  return room === undefined ? { text: "" } : { room, text: scene.rooms[room].text };
}

const isBackground = (hit) => hit.room === undefined && hit.link === undefined;
// The door that a click on this is a click on. An annotation covers its door
const doorOf = ({ door, icon }) => door ?? (icon && !icon.lobby ? icon.door : undefined);

function updateHover() {
  hoverStale = false;
  hover = mouse ? hitAt(mouse) : { text: "" };
  // A link leaves the focus where it was, so that it does not change on the way along one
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

// The pickers and menus act on the map they were opened on. Auto-tracking can show another while one is open

function pickBoss(map, tile) {
  const bosses = contents.bosses.map((name) => ({ value: name, title: name, picture: `bosses/${name}.png` }));
  pickPicture("Boss", [{ groups: [inRows(bosses, 5)] }], 72, (name) => map.set_boss(ui.tile(...tile), name));
}

function pickEnemy(map, enemy) {
  const kinds = contents.enemies.map((kind) => ({ value: kind, title: kind, picture: `enemies/${kind}.png` }));
  const other = { value: contents.notAnEnemy, title: contents.notAnEnemy, text: contents.notAnEnemy };
  pickPicture("Enemy", [{ groups: [inRows([...kinds, other], 10)] }], 48, (kind) => map.set_enemy(...enemy, kind));
}

function pickIcon(map, door) {
  pickPicture("Annotate door", [{ groups: [contents.icons, JSON.parse(ui.ways_in())] }], 40, (icon) => map.annotate(door, icon));
}

function pickTile(map, x, y) {
  const unavailable = new Set(JSON.parse(ui.unavailable_tiles()).map(String));
  const pages = contents.tilePages.map(({ title, groups }) => ({
    title,
    groups: groups.map((group) => group.map((choice) => ({ ...choice, taken: unavailable.has(String(choice.value)) }))),
  }));
  const first = Math.max(0, contents.tilePages.findIndex((page) => page.dungeon === shown));
  pickPicture("Add supertile", pages, 100, (tile) => map.add_tile(ui.tile(...tile), x, y), { first, pixels: false });
}

function leftClick({ hit, map }) {
  if (hit.icon?.entranceOnly) map.set_entrance_used(hit.icon.door, true);
  else if (doorOf(hit)) map.click_door(doorOf(hit));
  else if (hit.check) tracker.set_collected(hit.check, true);
  else if (hit.plate?.boss) pickBoss(map, hit.plate.boss);
  else if (hit.plate && settings.enemy_shuffle) pickEnemy(map, hit.plate.enemy);
  else if (isBackground(hit)) map.cancel_link();
}

function middleClick({ hit, map, node }) {
  if (node && !hit.icon && !hit.door && hit.link === undefined) map.toggle_expanded(node);
}

function rightClick({ hit, map, room, node, link }, event) {
  // undefined is None in Python: no pick
  if (hit.icon?.entranceOnly) map.set_entrance_used(hit.icon.door, false);
  else if (hit.icon) map.remove_annotation(hit.icon.door);
  else if (hit.door) pickIcon(map, hit.door);
  else if (hit.check) tracker.set_collected(hit.check, false);
  else if (hit.plate?.boss) map.set_boss(ui.tile(...hit.plate.boss), undefined);
  else if (hit.plate) {
    if (settings.enemy_shuffle) map.set_enemy(...hit.plate.enemy, undefined);
  } else if (link) map.remove_link(link);
  else if (node) {
    showContextMenu(event.clientX, event.clientY, [
      [room.pinned ? "Unpin" : "Pin in place", () => map.toggle_pinned(node)],
      ...(room.removable ? [["Remove supertile…", () => map.ask_to_remove(node.tile)]] : []),
    ]);
  } else if (isBackground(hit)) {
    const [x, y] = worldPoint([event.offsetX, event.offsetY]);
    showContextMenu(event.clientX, event.clientY, [
      ["Fit to window", fit],
      ["Re-layout", relayout],
      ["Unpin all", () => map.unpin_all()],
      ["Add supertile here…", () => pickTile(map, x, y)],
    ]);
  }
}

canvas.onpointerdown = (event) => {
  if (!ready() || press) return;
  if (event.button === 1) event.preventDefault(); // no autoscroll
  canvas.setPointerCapture(event.pointerId);
  mouseMoved([event.offsetX, event.offsetY]);
  press = {
    hit: hover,
    map: dungeon,
    // Not by their numbers, which can be others' by the time the button is let go
    room: scene.rooms[hover.room],
    node: hover.room === undefined ? null : ui.node(hover.room),
    link: hover.link === undefined || hover.link === null ? null : ui.link(hover.link),
    button: event.button,
    at: [event.clientX, event.clientY],
    moved: false,
  };
};
canvas.onpointermove = (event) => {
  if (!ready()) return;
  if (!press) return mouseMoved([event.offsetX, event.offsetY]);
  mouse = [event.offsetX, event.offsetY];
  const dx = event.clientX - press.at[0], dy = event.clientY - press.at[1], camera = cameras[shown];
  if (press.button !== 0 || (!press.moved && Math.hypot(dx, dy) < 4)) return;
  press.moved = true;
  press.at = [event.clientX, event.clientY];
  if (press.node) press.map.drag(press.node, dx / camera.zoom, dy / camera.zoom);
  else moveCamera(camera.x - dx / camera.zoom, camera.y - dy / camera.zoom, camera.zoom);
};
canvas.onpointerup = (event) => {
  if (!press || event.button !== press.button) return;
  const ended = press;
  press = null;
  if (ended.moved) ended.map.drop();
  else if (ended.button === 1) middleClick(ended);
  else if (ended.button === 2) rightClick(ended, event);
  else if (ended.button === 0 && event.ctrlKey) {
    if (ended.node) ended.map.toggle_pinned(ended.node);
  } else if (ended.button === 0) leftClick(ended);
};
canvas.onpointercancel = () => {
  press?.map.drop();
  press = null;
};
canvas.onpointerleave = () => { if (ready() && !press) mouseMoved(null); };
canvas.onwheel = (event) => {
  event.preventDefault();
  if (!ready()) return;
  // The point under the mouse stays there
  const camera = cameras[shown], [x, y] = worldPoint([event.offsetX, event.offsetY]);
  const zoom = Math.min(Math.max(camera.zoom * Math.exp(-event.deltaY / 600), 0.1), 8), scale = camera.zoom / zoom;
  moveCamera(x + (camera.x - x) * scale, y + (camera.y - y) * scale, zoom);
};
canvas.ondblclick = (event) => {
  if (!ready()) return;
  mouseMoved([event.offsetX, event.offsetY]);
  const door = doorOf(hover);
  if (door) {
    const place = dungeon.place_beyond(door);
    if (!place) return;
    dungeon.cancel_link();
    pickTile(dungeon, ...place);
  } else if (isBackground(hover)) pickTile(dungeon, ...worldPoint(mouse));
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
  reconnect: () => tracker.set_tracking(true),
  device: (uri) => tracker.pick_device(uri),
  refresh_devices: () => { tracker.devices_wanted = true; },
  reveal_all: () => tracker.reveal_all(),
};

function unpack(python, zip) {
  python.FS.writeFile("/tmp/python.zip", new Uint8Array(zip));
  python.runPython("import shutil; shutil.unpack_archive('/tmp/python.zip', '/home/pyodide')");
}

// Python's memory once it has imported preload.py. Making it is most of the time it takes to start, so the browser keeps
// it for the next visit, with what it was made from: a hash of python.zip, Pyodide's address, which has its version in it,
// and the browser's version. When any of them has changed it is made again.
async function pythonMemory(zip) {
  let cache, madeFrom;
  try {
    cache = await caches.open("DoorTracker");
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", zip)).join(".");
    madeFrom = `${hash} ${$("pyodide").src} ${navigator.userAgent}`;
    const kept = await cache.match("python-memory");
    if (kept?.headers.get("Made-From") === madeFrom) {
      const memory = new Uint8Array(await kept.arrayBuffer());
      // Pyodide loads one that is cut short without a check, and can then wait for ever
      if (memory.length === Number(kept.headers.get("Size"))) return memory;
    }
  } catch (error) {
    cache = null; // the browser does not let the page keep anything
    console.warn(error);
  }
  const python = await loadPyodide({ _makeSnapshot: true });
  unpack(python, zip);
  python.runPython("import preload");
  const memory = python.makeMemorySnapshot();
  cache?.put("python-memory", new Response(memory, { headers: { "Made-From": madeFrom, Size: memory.length } })).catch(console.warn);
  return memory;
}

// Pyodide, with this as its memory. Pyodide 314 does not make room for it: it fails on more than a Pyodide starts with
async function loadMemory(memory) {
  async function createPyodideModule(options) {
    const { default: create } = await import($("pyodide").src.replace("pyodide.js", "pyodide.asm.mjs"));
    const module = await create(options);
    module._malloc(memory.length); // never freed: the memory takes the place of everything there is
    return module;
  }
  return loadPyodide({ _loadSnapshot: memory, createPyodideModule });
}

// page.py, imported
async function importPage() {
  const zip = await (await fetch("python.zip")).arrayBuffer();
  try {
    // Also when the memory has just been made: the Python it was made in has no use of the page
    const python = await loadMemory(await pythonMemory(zip));
    unpack(python, zip); // the files are not part of the memory
    return python.pyimport("page");
  } catch (error) {
    console.warn("Starting without the saved memory:", error);
    await globalThis.caches?.delete("DoorTracker").catch(console.warn);
    const python = await loadPyodide();
    unpack(python, zip);
    python.pyimport("preload");
    return python.pyimport("page");
  }
}

async function start() {
  const began = performance.now();
  ui = (await importPage()).Page();
  tracker = ui.tracker;
  contents = JSON.parse(ui.contents());
  settings = contents.settings;
  buildPanels(contents.panels, settings, setOption, actions);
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

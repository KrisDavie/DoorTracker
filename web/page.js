// Draws the map and handles the mouse. What is on the map, and what a click does to it, is decided in Python: page.py.

const $ = (id) => document.getElementById(id);
const canvas = $("map"), context = canvas.getContext("2d");
let tracker; // page.py's Page
let scene = { rooms: [], icons: [], links: [], background: "#23262c", thumb: 128, checkSize: 9 };
let positions = { rooms: [], player: null };
const cameras = {}; // by dungeon: {x, y, zoom}, the point at the middle of the view
let shown = null; // dungeon
let sceneStale = false, positionsStale = false, frameAsked = false;
let simulating = false;
let press = null; // what the mouse button went down on
let lastQuestion = Promise.resolve();

// ---------------------------------------------------------------- called by page.py

globalThis.page = {
  mapChanged() { sceneStale = true; redraw(); },
  mapReplaced(dungeon) { delete cameras[dungeon]; if (dungeon === shown) page.mapChanged(); },
  playerMoved() { positionsStale = true; redraw(); },
  setStatus(text) { $("status").textContent = text; },
  warn(title, text) { page.ask(title, text, '["OK"]'); },
  highlightDungeon(name) { for (const tab of $("tabs").children) tab.classList.toggle("player", tab.dataset.name === name); },
  selectDungeon(name) { showDungeon(name); },
  trackingEnded() { $("tracking").classList.remove("on"); },
  // Each question waits for the one before it to be answered
  ask(title, text, answers) {
    lastQuestion = lastQuestion.then(() => new Promise((resolve) => {
      const dialog = $("question"), choices = JSON.parse(answers);
      dialog.querySelector("h3").textContent = title;
      dialog.querySelector("p").textContent = text;
      const finish = (answer) => { dialog.close(); resolve(answer); };
      dialog.querySelector("div").replaceChildren(...choices.map((answer) => {
        const button = document.createElement("button");
        button.textContent = answer;
        button.onclick = () => finish(answer);
        return button;
      }));
      // Escape picks the last answer
      dialog.oncancel = (event) => { event.preventDefault(); finish(choices.at(-1)); };
      dialog.showModal();
    }));
    return lastQuestion;
  },
};

// ---------------------------------------------------------------- drawing

const pictures = new Map();
function picture(url) {
  if (!pictures.has(url)) {
    const image = new Image();
    image.onload = redraw;
    image.src = url;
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
    scene = JSON.parse(tracker.scene());
    sceneStale = false;
    positionsStale = true;
  }
  if (positionsStale) {
    positions = JSON.parse(tracker.positions());
    positionsStale = false;
  }
}

function frame() {
  frameAsked = false;
  if (!tracker || !shown) return;
  if (simulating) {
    tracker.settle(3);
    positionsStale = true;
  }
  refresh();
  if (!cameras[shown]) fit();
  draw();
  if (simulating) redraw();
}

function fit() {
  const [left, top, right, bottom] = JSON.parse(tracker.bounds());
  const zoom = Math.min(canvas.clientWidth / (right - left + 120), canvas.clientHeight / (bottom - top + 120), 3);
  cameras[shown] = { x: (left + right) / 2, y: (top + bottom) / 2, zoom: Math.max(zoom, 0.1) };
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

function drawText(value, x, y, size, colour, align = "left") {
  context.font = `bold ${size}px system-ui, sans-serif`;
  context.textAlign = align;
  context.textBaseline = "middle";
  context.fillStyle = colour;
  context.fillText(value, x, y);
}

function drawRooms(readable) {
  const half = scene.thumb / 2, scale = 512 / scene.thumb;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number];
    const image = room.compact || room.hidden ? null : picture(`rooms/${room.tile.join("_")}.webp`);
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
  });
  if (!readable) return;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number], [left, top] = room.pieces[0];
    const title = (room.pinned ? "📌 " : "") + room.title;
    if (room.compact) return drawText(title, cx, cy, 9, "#111", "center");
    context.font = "bold 11px system-ui, sans-serif";
    context.globalAlpha = 0.6;
    context.fillStyle = room.colour;
    context.fillRect(cx + left, cy + top, context.measureText(title).width + 7, 15);
    drawText(title, cx + left + 3, cy + top + 8, 11, "white");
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

function drawDoorsAndChecks() {
  const size = scene.checkSize;
  scene.rooms.forEach((room, number) => {
    const [cx, cy] = positions.rooms[number];
    for (const check of room.checks) {
      context.fillStyle = check.fill;
      context.strokeStyle = check.edge;
      context.lineWidth = 1.5;
      context.fillRect(cx + check.x - size / 2, cy + check.y - size / 2, size, size);
      context.strokeRect(cx + check.x - size / 2, cy + check.y - size / 2, size, size);
    }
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
  context.imageSmoothingEnabled = false;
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
    const image = icon.assumed || icon.picture === "Reachable" ? null : picture(`icons/${encodeURIComponent(icon.picture)}.png`);
    if (image) context.drawImage(image, x - 8, y - 8, 16, 16);
    else drawText("?", x, y, 15, icon.assumed ? "white" : "#111", "center");
    if (icon.lobby && readable) {
      const label = icon.lobby.replaceAll("_", " "), labelY = y + (icon.below ? 19 : -19);
      context.font = "bold 10px system-ui, sans-serif";
      context.textAlign = "center";
      context.textBaseline = "middle";
      context.lineWidth = 3;
      context.strokeStyle = "#000a";
      context.strokeText(label, x, labelY);
      drawText(label, x, labelY, 10, "white", "center");
    }
  }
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
  const readable = zoom * 11 >= 5;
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
  for (let number = scene.rooms.length - 1; number >= 0; number--) {
    const [cx, cy] = positions.rooms[number], { doors, checks } = scene.rooms[number];
    const door = doors.find((door) => Math.hypot(cx + door.x - x, cy + door.y - y) < 8);
    if (door) return { door: door.name, room: number, name: door.name };
    const check = checks.find((check) => Math.abs(cx + check.x - x) < 5 && Math.abs(cy + check.y - y) < 5);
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

const ready = () => tracker && cameras[shown];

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
  if (press.hit.room !== undefined) {
    tracker.drag(press.hit.room, dx / camera.zoom, dy / camera.zoom);
    positionsStale = true;
  } else {
    camera.x -= dx / camera.zoom;
    camera.y -= dy / camera.zoom;
  }
  redraw();
};
canvas.onpointerup = (event) => {
  if (!press) return;
  const { hit, button, moved } = press;
  press = null;
  if (moved) {
    if (hit.room !== undefined) tracker.drop();
  } else if (hit.link !== undefined) {
    if (button === 1) tracker.toggle_join(hit.link);
    if (button === 2) tracker.remove_link(hit.link);
  } else if (button === 0) {
    if (event.ctrlKey && hit.room !== undefined) tracker.toggle_pinned(hit.room);
    else if (hit.door) tracker.click_door(hit.door);
    else if (hit.check) tracker.click_check(hit.check);
  }
};
canvas.oncontextmenu = (event) => event.preventDefault();
canvas.onwheel = (event) => {
  event.preventDefault();
  if (!ready()) return;
  const camera = cameras[shown], before = worldPoint(event);
  camera.zoom = Math.min(Math.max(camera.zoom * Math.exp(-event.deltaY / 600), 0.1), 8);
  const after = worldPoint(event);
  camera.x += before[0] - after[0];
  camera.y += before[1] - after[1];
  redraw();
};
canvas.ondblclick = (event) => {
  if (!ready() || hitAt(event).name) return;
  const [x, y] = worldPoint(event), picker = $("picker");
  picker.querySelector("div").replaceChildren(...JSON.parse(tracker.rooms_to_add()).map(({ tile, title }) => {
    const image = new Image();
    image.loading = "lazy";
    image.src = `rooms/${tile.join("_")}.webp`;
    image.title = image.alt = title;
    image.onclick = () => { picker.close(); tracker.add_room(...tile, x, y); };
    return image;
  }));
  picker.showModal();
};
$("picker").querySelector("button").onclick = () => $("picker").close();
addEventListener("keydown", (event) => {
  if (event.key === "Escape" && tracker && !document.querySelector("dialog[open]")) tracker.cancel_link();
});
new ResizeObserver(redraw).observe(canvas);

// ---------------------------------------------------------------- buttons

function showDungeon(name) {
  shown = name;
  tracker.show(name);
  for (const tab of $("tabs").children) tab.classList.toggle("on", tab.dataset.name === name);
  page.mapChanged();
}

$("new").onclick = () => tracker?.new_map();
$("open").onclick = () => tracker && $("file").click();
$("file").onchange = async (event) => {
  const [file] = event.target.files;
  if (file) await tracker.open_text(await file.text());
  event.target.value = ""; // so the same file can be picked again
};
$("save").onclick = () => {
  if (!tracker) return;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([tracker.tracker_file()]));
  link.download = "tracker.yaml";
  link.click();
  URL.revokeObjectURL(link.href);
};
$("fit").onclick = () => { if (tracker) { fit(); redraw(); } };
$("relayout").onclick = () => tracker?.relayout();
$("simulate").onclick = () => {
  simulating = !simulating;
  $("simulate").classList.toggle("on", simulating);
  redraw();
};
$("tracking").onclick = () => tracker && $("tracking").classList.toggle("on", tracker.toggle_tracking());
addEventListener("pagehide", () => tracker?.save_now());

async function start() {
  const began = performance.now();
  const python = await loadPyodide();
  await python.loadPackage(["pyyaml", "pillow", "micropip"], { messageCallback() {} });
  await python.pyimport("micropip").install("protobuf");
  python.unpackArchive(await (await fetch("python.zip")).arrayBuffer(), "zip");
  tracker = python.pyimport("page").Page();
  const dungeons = JSON.parse(tracker.dungeons());
  for (const name of dungeons) {
    const tab = document.createElement("button");
    tab.textContent = name.replaceAll("_", " ");
    tab.dataset.name = name;
    tab.onclick = () => showDungeon(name);
    $("tabs").append(tab);
  }
  showDungeon(dungeons[0]);
  tracker.start();
  page.setStatus("Auto-tracking disabled");
  globalThis.tracker = tracker; // for the console
  console.log(`Started in ${Math.round(performance.now() - began)} ms`);
}

start().catch((error) => {
  console.error(error);
  page.setStatus(`Failed to start: ${error.message.trim().split("\n").at(-1)}`);
});

// The items panel, over the bottom right corner of the map. Its contents come from gui/Doors/items.py, as on the desktop.

const itemCells = { slots: [], hearts: null, smallKeys: {}, bigKeys: {} };
const shownSlots = []; // the JSON of each slot as last shown

function buildItems({ places, heartsPlace, dungeons }, { clickSlot, clickHearts, clickSmallKeys, clickBigKey, toggle }) {
  // The click handlers take a step as their last argument: 1 for a click, -1 for a right click
  const cell = (clicked, properties = {}) => element("button", { onclick: () => clicked(1), oncontextmenu: () => clicked(-1), ...properties });
  const inGrid = (made, [row, column]) => {
    made.className = "cell";
    made.style.gridArea = `${row + 1} / ${column + 1}`;
    return made;
  };
  itemCells.slots = places.map((place, number) => inGrid(cell((step) => clickSlot(number, step)), place));
  itemCells.hearts = inGrid(cell(clickHearts), heartsPlace);
  itemCells.hearts.append(element("img", { src: "items/Heart%20Container.png", alt: "" }), element("span", { className: "hearts" }));
  const keys = Object.entries(dungeons).map(([dungeon, short]) => {
    const title = dungeon.replaceAll("_", " ");
    itemCells.smallKeys[dungeon] = cell((step) => clickSmallKeys(dungeon, step), { title });
    itemCells.bigKeys[dungeon] = cell((step) => clickBigKey(dungeon, step), { title });
    itemCells.bigKeys[dungeon].append(element("img", { src: "items/Big%20Key.png", alt: `${title} big key` }));
    return element("div", {}, element("span", { textContent: short, title }), itemCells.smallKeys[dungeon], itemCells.bigKeys[dungeon]);
  });
  $("items-body").append(
    element("div", { className: "item-grid" }, ...itemCells.slots, itemCells.hearts),
    element("div", { className: "keys" }, ...keys),
  );
  $("items-tab").onclick = toggle;
  $("items").hidden = false;
}

function showItemsOpen(isOpen) {
  $("items-body").hidden = !isOpen;
  $("items-tab").ariaExpanded = String(isOpen);
}

// held: the result of page.py's held()
function showHeld(held) {
  const picture = (path) => element("img", { src: encodeURI(path), alt: "" });
  held.slots.forEach((slot, number) => {
    // Skip unchanged slots: replacing the img elements would load the pictures again
    if (JSON.stringify(slot) === shownSlots[number]) return;
    shownSlots[number] = JSON.stringify(slot);
    const { pictures, lit, count, tip, hidden } = slot, cell = itemCells.slots[number];
    cell.replaceChildren(...pictures.map(picture), ...(count ? [element("span", { className: "count", textContent: count })] : []));
    cell.classList.toggle("two", pictures.length === 2);
    cell.classList.toggle("unlit", !lit);
    cell.title = cell.ariaLabel = tip;
    cell.hidden = hidden;
  });
  itemCells.hearts.lastChild.textContent = held.hearts;
  itemCells.hearts.title = `${held.hearts} hearts`;
  for (const [dungeon, count] of Object.entries(held.smallKeys)) {
    itemCells.smallKeys[dungeon].textContent = count;
    itemCells.smallKeys[dungeon].classList.toggle("none", !count);
  }
  for (const [dungeon, isHeld] of Object.entries(held.bigKeys)) itemCells.bigKeys[dungeon].classList.toggle("unlit", !isHeld);
}

// The menu bar, the map's context menu, the Seed, View and Tracking panels, and the dialogs. The panels' contents come
// from gui/Doors/options.py, as on the desktop.

const $ = (id) => document.getElementById(id);

function element(tag, properties = {}, ...children) {
  const made = Object.assign(document.createElement(tag), properties);
  made.append(...children);
  return made;
}

// ---------------------------------------------------------------- menu bar

const menus = [...document.querySelectorAll(".menu")];
const openMenu = () => menus.find((menu) => menu.firstElementChild.ariaExpanded === "true");

// Moves the focus to the next or previous item of a menu, wrapping at the ends
function moveFocus(menu, step) {
  const entries = [...menu.querySelectorAll("button")], at = entries.indexOf(document.activeElement);
  entries.at(at < 0 ? (step > 0 ? 0 : -1) : (at + step) % entries.length).focus();
}

function showMenu(shownMenu) {
  for (const menu of menus) menu.firstElementChild.ariaExpanded = String(menu === shownMenu);
}

for (const menu of menus) {
  const [title, items] = menu.children;
  title.onclick = () => showMenu(openMenu() === menu ? null : menu);
  // While a menu is open, hovering another menu's title opens that menu
  title.onpointerenter = () => { if (openMenu()) showMenu(menu); };
  items.onclick = () => showMenu(null);
  menu.onkeydown = (event) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key], turn = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (step) {
      showMenu(menu);
      moveFocus(items, step);
    } else if (turn) {
      const next = menus.at((menus.indexOf(menu) + turn) % menus.length);
      if (openMenu()) showMenu(next);
      next.firstElementChild.focus();
    } else if (event.key === "Escape") {
      showMenu(null);
      title.focus();
    } else return;
    event.preventDefault();
    event.stopPropagation();
  };
}
addEventListener("pointerdown", (event) => { if (!event.target.closest(".menu")) showMenu(null); });

// ---------------------------------------------------------------- context menu

const contextMenu = $("context-menu");
let menuClosed = () => {}; // resolves showContextMenu's promise

// Shows a context menu at (x, y) in the window. Returns a promise of the label picked, or null
function showContextMenu(x, y, labels) {
  closeContextMenu(null);
  contextMenu.replaceChildren(...labels.map((label) => {
    const item = element("button", { textContent: label, onclick: () => closeContextMenu(label) });
    item.setAttribute("role", "menuitem");
    return item;
  }));
  contextMenu.hidden = false;
  contextMenu.style.left = `${Math.max(0, Math.min(x, innerWidth - contextMenu.offsetWidth))}px`;
  contextMenu.style.top = `${Math.max(0, Math.min(y, innerHeight - contextMenu.offsetHeight))}px`;
  contextMenu.tabIndex = -1;
  contextMenu.focus();
  return new Promise((resolve) => { menuClosed = resolve; });
}

function closeContextMenu(picked) {
  contextMenu.hidden = true;
  menuClosed(picked);
  menuClosed = () => {};
}

contextMenu.onkeydown = (event) => {
  const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
  if (step) moveFocus(contextMenu, step);
  else if (event.key === "Escape") closeContextMenu(null);
  else return;
  event.preventDefault();
  event.stopPropagation();
};
addEventListener("pointerdown", (event) => { if (!contextMenu.contains(event.target)) closeContextMenu(null); });
addEventListener("blur", () => closeContextMenu(null));
// Suppress the browser's context menu everywhere except on links. Doing it only on the canvas is not enough: a right
// click on the map can open a dialog or the context menu, and the contextmenu event then targets that element
addEventListener("contextmenu", (event) => { if (!event.target.closest("a")) event.preventDefault(); });

// ---------------------------------------------------------------- panels

// name -> {input, show}. input is the control's element, which page.js disables. show(value) displays a value in it.
// The entries for a Dropdown and for a refresh button have no show
const controls = {};

function buildPanels(panels, settings, changed, actions) {
  // changed(name, value): called when the user changes a setting's control.
  // actions: name -> handler. A button's handler takes no argument. A TickBox's takes its checked state, and a
  // Dropdown's takes its value
  const button = (name, label, properties) => element("button", { textContent: label, onclick: () => actions[name](), ...properties });
  const buildRow = (row) => {
    if (row.kind === "Buttons") return [element("div", { className: "row wide" }, ...row.buttons.map(([name, label]) => button(name, label)))];
    if (row.kind === "TickBox") {
      const input = element("input", { type: "checkbox", onchange: () => actions[row.name](input.checked) });
      controls[row.name] = { input, show: (value) => { input.checked = value; } };
      return [element("label", { className: "wide" }, input, row.label)];
    }
    if (row.kind === "Dropdown") {
      const input = element("select", { id: row.name, onchange: () => actions[row.name](input.value) });
      controls[row.name] = { input };
      const across = element("div", { className: "row" }, input);
      if (row.refresh) {
        const refresh = button(row.refresh, "↻", { title: "Refresh", ariaLabel: "Refresh", className: "refresh" });
        controls[row.refresh] = { input: refresh };
        across.append(refresh);
      }
      return [element("label", { textContent: row.label, htmlFor: row.name }), across];
    }
    const id = `option-${row.name}`;
    let input, show;
    if (row.choices.length) {
      input = element("select", { id, onchange: () => changed(row.name, input.value) }, ...row.choices.map(([value, label]) => new Option(label, value)));
      show = (value) => { input.value = value; };
    } else if (row.slider) {
      const [min, max, steps] = row.slider;
      input = element("input", { id, type: "range", min, max, oninput: () => changed(row.name, input.valueAsNumber / steps) });
      show = (value) => { input.value = Math.round(value * steps); };
    } else {
      input = element("input", { id, type: "checkbox", onchange: () => changed(row.name, input.checked) });
      show = (value) => { input.checked = value; };
    }
    controls[row.name] = { input, show };
    show(settings[row.name]);
    if (input.type === "checkbox") return [element("label", { className: "wide", title: row.tip }, input, row.label)];
    input.title = row.tip;
    return [element("label", { textContent: row.label, htmlFor: id, title: row.tip }), input];
  };
  for (const [name, columns] of Object.entries(panels)) {
    const body = element("div", { className: "panel", hidden: true }, ...columns.map((sections) =>
      element("div", { className: "column" }, ...sections.flatMap(([heading, rows]) => [
        ...(heading ? [element("div", { className: "heading wide", textContent: heading })] : []),
        ...rows.flatMap(buildRow),
      ]))));
    const tab = element("button", { ariaExpanded: "false" }, name);
    if (name === "Tracking") tab.append(element("span", { id: "light" }));
    tab.onclick = () => {
      // Opening a panel closes the others
      const opening = body.hidden;
      for (const other of document.querySelectorAll(".panel")) other.hidden = true;
      for (const other of $("panel-tabs").children) other.ariaExpanded = "false";
      body.hidden = !opening;
      tab.ariaExpanded = String(opening);
    };
    $("panel-tabs").append(tab);
    $("panels").append(body);
  }
}

// ---------------------------------------------------------------- dialogs

let lastQuestion = Promise.resolve();

// Shows a message dialog. Returns a promise of the answer picked. Questions are queued and shown one at a time.
// isWarning: the last answer gets the focus, instead of the first
function askQuestion(title, text, answers, { isHtml = false, isWarning = false } = {}) {
  lastQuestion = lastQuestion.then(() => new Promise((resolve) => {
    const dialog = $("question"), body = dialog.querySelector(".text");
    dialog.querySelector("h3").textContent = title;
    body.classList.toggle("plain", !isHtml);
    body[isHtml ? "innerHTML" : "textContent"] = text;
    for (const link of body.querySelectorAll("a")) Object.assign(link, { target: "_blank", rel: "noopener" });
    const finish = (answer) => { dialog.close(); resolve(answer); };
    dialog.querySelector(".answers").replaceChildren(...answers.map((answer) => element("button", { textContent: answer, onclick: () => finish(answer) })));
    // Escape picks the last answer
    dialog.oncancel = (event) => { event.preventDefault(); finish(answers.at(-1)); };
    dialog.showModal();
    dialog.querySelector(`.answers button:${isWarning ? "last" : "first"}-child`).focus();
  }));
  return lastQuestion;
}

// Gives each choice a row and column, with `across` choices per row
const inRows = (choices, across) => choices.map((choice, place) => ({ ...choice, row: Math.floor(place / across), column: place % across }));

// Shows a picture picker. Returns a promise of the clicked choice's value, or null if the picker is closed.
// pages: [{title, groups}]. With more than one page, each gets a tab. first: index of the page shown first
// groups: lists of choices, each list in its own grid. A choice is {value, title, row, column, picture or text, taken}
// size: side of a choice's button, in CSS pixels. pixels: false to scale the pictures smoothly instead of as pixel art
function pickPicture(title, pages, size, { first = 0, pixels = true } = {}) {
  const dialog = $("picker"), tabs = dialog.querySelector(".picker-tabs");
  let picked = null;
  const buildChoice = ({ value, title, row, column, picture, text, taken }) => {
    const button = element("button", { title, disabled: Boolean(taken), onclick: () => { picked = value; dialog.close(); } });
    button.style.gridArea = `${row + 1} / ${column + 1}`;
    if (picture) button.append(element("img", { loading: "lazy", src: encodeURI(picture), alt: title, className: pixels ? "pixels" : "" }));
    else button.textContent = text;
    return button;
  };
  const showPage = (number) => {
    dialog.querySelector(".choices").replaceChildren(
      ...pages[number].groups.filter((group) => group.length).map((group) => element("div", { className: "group" }, ...group.map(buildChoice))));
    [...tabs.children].forEach((tab, place) => tab.classList.toggle("on", place === number));
  };
  dialog.querySelector("h3").textContent = title;
  dialog.style.setProperty("--choice-size", `${size}px`);
  tabs.replaceChildren(...(pages.length > 1 ? pages.map((page, number) => element("button", { textContent: page.title, onclick: () => showPage(number) })) : []));
  showPage(first);
  dialog.querySelector(".answers button").onclick = () => dialog.close();
  dialog.showModal();
  return new Promise((resolve) => { dialog.onclose = () => resolve(picked); });
}

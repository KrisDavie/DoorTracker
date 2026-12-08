// The menu bar, the Seed, View and Tracking panels, and the dialogs. What is in the panels comes from
// gui/Doors/options.py, which the desktop window builds its own from.

const $ = (id) => document.getElementById(id);

function element(tag, properties = {}, ...children) {
  const made = Object.assign(document.createElement(tag), properties);
  made.append(...children);
  return made;
}

// ---------------------------------------------------------------- menu bar

const menus = [...document.querySelectorAll(".menu")];
const openMenu = () => menus.find((menu) => menu.firstElementChild.ariaExpanded === "true");

function showMenu(shownMenu) {
  for (const menu of menus) menu.firstElementChild.ariaExpanded = String(menu === shownMenu);
}

for (const menu of menus) {
  const [title, items] = menu.children;
  title.onclick = () => showMenu(openMenu() === menu ? null : menu);
  // With one menu open, moving to another's title opens that one
  title.onpointerenter = () => { if (openMenu()) showMenu(menu); };
  items.onclick = () => showMenu(null);
  menu.onkeydown = (event) => {
    const entries = [...items.children], at = entries.indexOf(document.activeElement);
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key], turn = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (step) {
      showMenu(menu);
      entries.at(at < 0 ? (step > 0 ? 0 : -1) : (at + step) % entries.length).focus();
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

// ---------------------------------------------------------------- panels

const controls = {}; // by name: each has show(value), and the input to disable

function buildPanels(panels, settings, changed, actions) {
  // changed(name, value): a control was used to change its setting. actions: what each button does, by name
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
      // One panel is open at a time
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

// Shows a message and returns the answer picked. Each question waits for the one before it to be answered.
// isWarning: Enter picks the last answer, not the first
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

// Shows pictures to pick from. choices: [{value, title, picture}], where one with no picture shows its title
function pickPicture(title, choices, size, picked, pixels = true) {
  const dialog = $("picker");
  dialog.querySelector("h3").textContent = title;
  dialog.querySelector(".choices").replaceChildren(...choices.map((choice) => {
    const button = element("button", { title: choice.title, onclick: () => { dialog.close(); picked(choice.value); } });
    button.style.width = button.style.height = `${size}px`;
    if (choice.picture) button.append(element("img", { loading: "lazy", src: choice.picture, alt: choice.title, className: pixels ? "pixels" : "" }));
    else button.textContent = choice.title;
    return button;
  }));
  dialog.querySelector(".answers button").onclick = () => dialog.close();
  dialog.showModal();
}

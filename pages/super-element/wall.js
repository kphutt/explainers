// Take a panel out of the wall and watch it sway beside the whole one. Every number comes from the table
// on the page, which is the thesis's Table 5.6. Without this script the page still shows that table.
(function () {
  "use strict";
  var STOREYS = 12, PANEL_WIDE = 12, PANEL_HIGH = 10; // feet, from section 5.3.1 of the thesis
  var LARGER = 25;    // the sway is drawn this many times larger than life
  var SECONDS = 5;    // how long the walls keep moving
  var table = document.getElementById("wall-numbers");
  var stage = document.getElementById("wall-stage");
  if (!table || !stage) return;

  var whole = { time: Number(table.dataset.time), top: Number(table.dataset.top) };
  var choices = [];
  table.querySelectorAll("tbody tr").forEach(function (row) {
    var floor = Number(row.dataset.floor);
    var n = [].map.call(row.querySelectorAll("td"), function (td) { return Number(td.textContent); });
    choices.push({ floor: floor, column: 1, where: "Middle", time: n[0], top: n[1] });
    choices.push({ floor: floor, column: 2, where: "Outside", time: n[2], top: n[3] });
  });

  var still = window.matchMedia("(prefers-reduced-motion: reduce)");
  var out = null, frame = 0;

  function make(tag, className, parent, text) {
    var el = document.createElement(tag);
    if (className) el.className = className;
    if (text) el.textContent = text;
    if (parent) parent.appendChild(el);
    return el;
  }
  // A screen reader says the whole line whenever it changes.
  function readAloud(el) {
    el.setAttribute("aria-live", "polite");
    el.setAttribute("aria-atomic", "true");
  }
  function more(ratio) { return Math.round((ratio - 1) * 100); }

  // One wall: a column of storeys, ground first in the arrays and top first on screen.
  function buildWall(name) {
    var box = make("div", "w-box", walls), rows = [];
    var frameEl = make("div", "w-frame", box);
    for (var s = STOREYS - 1; s >= 0; s--) {
      var row = make("div", "w-row", frameEl);
      for (var c = 0; c < 3; c++) make("div", "w-cell", row);
      rows[s] = row;
    }
    make("div", "w-ground", box);
    make("p", "w-name", box, name);
    return { box: box, rows: rows };
  }

  var ask = make("p", "w-ask", stage, "Which panel matters most? Tap a marked one to pull it out.");
  readAloud(ask);
  var walls = make("div", "w-walls", stage);
  walls.setAttribute("role", "group");
  walls.setAttribute("aria-label", "The wall");
  var left = buildWall("Whole wall"), right = buildWall("Your wall");
  var said = make("p", "w-said", stage);
  readAloud(said);
  var note = make("p", "w-note", stage);

  choices.forEach(function (choice) {
    var button = make("button", "", null, "?");
    button.type = "button";
    button.className = "w-cell w-pick";
    button.addEventListener("click", function () { pull(out === choice ? null : choice); });
    var row = right.rows[choice.floor];
    row.replaceChild(button, row.children[choice.column]);
    choice.button = button;
  });

  // How far a wall leans at a height, as a share of the top's lean: none at the ground, most at the top.
  function bend(storey) { return Math.pow(storey / STOREYS, 1.6); }

  function lean(wall, feet) {
    var unit = scale();
    wall.rows.forEach(function (row, s) {
      var low = bend(s) * feet * LARGER * unit, high = bend(s + 1) * feet * LARGER * unit;
      var angle = -Math.atan((high - low) / (PANEL_HIGH * unit));
      row.style.transform = "translateX(" + ((low + high) / 2).toFixed(2) + "px) skewX(" + angle.toFixed(4) + "rad)";
    });
  }

  // Pixels to a foot, so that both walls fit side by side at their farthest lean.
  function scale() {
    var worst = Math.max.apply(null, choices.map(function (c) { return c.top; }));
    var feet = 6 * PANEL_WIDE + 2 * whole.top * LARGER * (1 + worst) + 4;
    return Math.min(3.4, stage.clientWidth / feet);
  }
  function fit() {
    stage.style.setProperty("--foot", scale().toFixed(3) + "px");
    if (!frame) rest();
  }

  // Where the walls stand when nothing moves: upright, or at their farthest lean for a reader who asked
  // for less motion, who would otherwise see no difference.
  function rest() {
    var show = still.matches && out;
    lean(left, show ? whole.top : 0);
    lean(right, show ? whole.top * out.top : 0);
  }

  function sway() {
    cancelAnimationFrame(frame);
    frame = 0;
    if (still.matches || !out) { rest(); return; }
    var start = null, mine = out;
    function step(now) {
      if (start === null) start = now;
      var t = (now - start) / 1000;
      if (t >= SECONDS) { frame = 0; rest(); return; }
      var fade = t < 1 ? 1 : 1 - (t - 1) / (SECONDS - 1);
      lean(left, whole.top * fade * Math.sin(2 * Math.PI * t / whole.time));
      lean(right, whole.top * mine.top * fade * Math.sin(2 * Math.PI * t / (whole.time * mine.time)));
      frame = requestAnimationFrame(step);
    }
    frame = requestAnimationFrame(step);
  }

  function floors(choice) { return "floors " + choice.floor + " to " + (choice.floor + 1); }

  function verdict(choice) {
    var far = more(choice.top), slow = more(choice.time);
    return (far ? "The top moves " + far + "% farther" : "The top moves no farther") + ", and each sway takes " +
      (slow ? slow + "% longer." : "no longer.");
  }

  function pull(choice) {
    out = choice;
    if (choice) choice.tried = true;
    choices.forEach(function (c) {
      var gone = c === out;
      c.button.classList.toggle("is-out", gone);
      c.button.classList.toggle("is-tried", !!c.tried);
      c.button.textContent = c.tried ? "+" + more(c.top) + "%" : "?";
      c.button.setAttribute("aria-pressed", String(gone));
      c.button.setAttribute("aria-label", "Take out the " + c.where.toLowerCase() + " panel, " + floors(c) +
        (c.tried ? " (+" + more(c.top) + "%)" : ""));
    });
    said.textContent = "";
    if (!out) {
      make("strong", "", said, "The wall is whole.");
      said.append(" The top of this 120-foot wall moves about " + Math.round(whole.top * 12 * 10) / 10 +
        " inches, and one sway takes " + whole.time.toFixed(2) + " seconds.");
    } else {
      make("strong", "", said, out.where + " panel out, " + floors(out) + ".");
      said.append(" " + verdict(out));
    }
    if (choices.every(function (c) { return c.tried; })) {
      var worst = choices.reduce(function (a, b) { return b.top > a.top ? b : a; });
      var answer = "All six tried. The " + worst.where.toLowerCase() + " panel at " + floors(worst) + " matters most.";
      if (ask.textContent !== answer) ask.textContent = answer; // so a screen reader says it once
    }
    sway();
  }

  function explain() {
    note.textContent = (still.matches ? "Both walls stand still, and lean their farthest once a panel is out" : "Both walls move at real speed") +
      ", with the sway drawn " + LARGER + " times larger than life. How far they go and how long a sway takes are the " +
      "thesis’s numbers. The shape of the lean" + (still.matches ? " is" : " and the way the shaking fades are") + " a sketch.";
  }

  still.addEventListener("change", function () { explain(); sway(); });
  window.addEventListener("resize", fit);
  explain();
  fit();
  pull(null);
})();

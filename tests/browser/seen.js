// What a person can see on the page. Read by harness.py and run inside the page (and inside each frame).
//
// A text counts as seen when it is drawn: it is not display:none, not visibility:hidden, not inside a closed
// <details> (its summary is seen), not aria-hidden, not at opacity 0, not cut away (a 1 px box, clip, clip-path,
// overflow hidden), not zero-sized, not parked off the page, and not behind a box that is open over the page.
// Text that can be reached by scrolling (the page, or a part that scrolls) is seen; "on" says whether it is on
// the screen as the page stands, without scrolling. Lines are compared without spaces and without case, as
// tests/test_demo_script_react.py compares them.
//
// Nothing here knows a page: no class name, no id. It should not need to change when the pages are rebuilt.

const NOT_DRAWN = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "TEMPLATE", "HEAD", "TITLE", "DATALIST"]);
// inside a picture (svg), only its text is drawn: not its title, its description or its definitions
const SVG_NOT_DRAWN = new Set(["title", "desc", "defs", "metadata", "style", "script", "clipPath", "mask", "marker", "pattern", "symbol", "linearGradient", "radialGradient", "filter"]);
const TYPED = new Set(["text", "search", "email", "url", "tel", "number", "date", "month", "week", "time", "datetime-local", ""]);
const PRESSED = new Set(["button", "submit", "reset"]);
const squash = (text) => text.replace(/\s+/g, "").toLowerCase();
const plain = (text) => text.replace(/\s+/g, " ").trim();
const area = (r) => Math.max(0, r[2] - r[0]) * Math.max(0, r[3] - r[1]);
const cut = (r, c) => [Math.max(r[0], c[0]), Math.max(r[1], c[1]), Math.min(r[2], c[2]), Math.min(r[3], c[3])];
const EVERYWHERE = [-Infinity, -Infinity, Infinity, Infinity];

function label(el) {
  let said = el.tagName.toLowerCase();
  const classes = (el.getAttribute("class") || "").trim().split(/\s+/).filter(Boolean).slice(0, 2);
  if (el.id) said += "#" + el.id;
  if (classes.length) said += "." + classes.join(".");
  return said;
}

// The box that is open over the page, when one is: the page under it is dimmed and cannot be used.
function openBox() {
  try {
    const modal = document.querySelector("dialog:modal");
    if (modal) return modal;
  } catch (error) {
    /* a browser without :modal */
  }
  for (const el of document.querySelectorAll('[aria-modal="true"]')) if (el.getClientRects().length) return el;
  return null;
}
const BOX = openBox();
const boxName = BOX ? plain(BOX.getAttribute("aria-label") || (BOX.querySelector("h1, h2, h3") || {}).textContent || "a box") : "";

function summaryOf(details) {
  for (const child of details.children) if (child.tagName === "SUMMARY") return child;
  return null;
}

// Why this element is not drawn, by itself: "" when it is.
function own(el) {
  if (NOT_DRAWN.has(el.tagName)) return "not drawn (" + el.tagName.toLowerCase() + ")";
  const style = getComputedStyle(el);
  if (style.display === "none") return "display:none on " + label(el);
  if (el.getAttribute("aria-hidden") === "true") return "aria-hidden on " + label(el);
  const parent = el.parentElement;
  if (parent && parent.tagName === "DETAILS" && !parent.open && el !== summaryOf(parent)) {
    return "inside the closed fold “" + plain((summaryOf(parent) || {}).textContent || "") + "”";
  }
  if (parseFloat(style.opacity) <= 0.01) return "opacity 0 on " + label(el);
  if (style.contentVisibility === "hidden") return "content-visibility:hidden on " + label(el);
  return "";
}

const whys = new Map();
function why(el) {
  if (!el || el === document.documentElement) return "";
  if (whys.has(el)) return whys.get(el);
  const said = why(el.parentElement) || own(el);
  whys.set(el, said);
  return said;
}

// What cuts the drawing of this element: "hard" is what nothing can bring back (overflow hidden, clip), "soft" also
// counts the parts that scroll (what is outside can be scrolled to). gone: cut away whole. fixed: it does not
// move with the page.
const clipped = new Map();
function clips(el) {
  if (clipped.has(el)) return clipped.get(el);
  let hard = EVERYWHERE, soft = EVERYWHERE, by = "", gone = "", fixed = false, free = false;
  for (let at = el; at && at !== document.body && at !== document.documentElement; at = at.parentElement) {
    const style = getComputedStyle(at);
    // a box placed with position:absolute is not cut by an ancestor that is not placed itself
    if (free && style.position === "static" && style.transform === "none") continue;
    free = false;
    const path = (style.clipPath || "").match(/^inset\(([\d.]+)%/);
    if (path && parseFloat(path[1]) >= 50) {
      gone = "cut away by clip-path on " + label(at);
      break;
    }
    if (style.position !== "static" && /^rect\(([01]px[, ]*){4}\)$/.test(style.clip || "")) {
      gone = "cut away by clip on " + label(at);
      break;
    }
    const x = style.overflowX, y = style.overflowY;
    if (x !== "visible" || y !== "visible") {
      const r = at.getBoundingClientRect();
      const left = r.left + at.clientLeft, top = r.top + at.clientTop;
      const inside = [x === "visible" ? -Infinity : left, y === "visible" ? -Infinity : top, x === "visible" ? Infinity : left + at.clientWidth, y === "visible" ? Infinity : top + at.clientHeight];
      soft = cut(soft, inside);
      const firm = [x === "hidden" || x === "clip" ? inside[0] : -Infinity, y === "hidden" || y === "clip" ? inside[1] : -Infinity, x === "hidden" || x === "clip" ? inside[2] : Infinity, y === "hidden" || y === "clip" ? inside[3] : Infinity];
      if (firm.some((value) => Number.isFinite(value))) {
        hard = cut(hard, firm);
        by = by || label(at);
      }
    }
    if (style.position === "fixed") {
      fixed = true;
      break;
    }
    if (at === BOX) break;
    if (style.position === "absolute") free = true;
  }
  const found = { hard, soft, by, gone, fixed };
  clipped.set(el, found);
  return found;
}

const view = () => [0, 0, window.innerWidth, window.innerHeight];
// how wide the page is, and whether it scrolls sideways at all (overflow hidden on the page or its body stops it)
const WIDE = Math.max(document.documentElement.scrollWidth, window.innerWidth);
const SIDEWAYS = !["hidden", "clip"].includes(getComputedStyle(document.documentElement).overflowX) && !(document.body && ["hidden", "clip"].includes(getComputedStyle(document.body).overflowX));

// Why a drawn piece (its rectangles, inside this element) cannot be seen, or "".
function unseen(el, rects) {
  const said = why(el);
  if (said) return said;
  if (getComputedStyle(el).visibility !== "visible") return "visibility:hidden on " + label(el);
  if (BOX && !BOX.contains(el)) return "behind the open box “" + boxName + "”";
  const drawn = rects.filter((r) => area(r) > 0.25);
  if (!drawn.length) return "zero size in " + label(el);
  const c = clips(el);
  if (c.gone) return c.gone;
  if (!drawn.some((r) => area(cut(r, c.hard)) > 1)) return "cut away by " + c.by + " (overflow hidden)";
  if (c.fixed && !drawn.some((r) => area(cut(r, view())) > 1)) return "parked off the screen in " + label(el) + " (it does not scroll)";
  if (drawn.every((r) => r[3] + window.scrollY <= 0 || r[2] + window.scrollX <= 0)) return "placed above or left of the page, where nothing scrolls to";
  if (!c.fixed && drawn.every((r) => r[0] + window.scrollX >= WIDE - 1)) return "pushed off the right edge of the page";
  if (!c.fixed && !SIDEWAYS && drawn.every((r) => r[0] + window.scrollX >= window.innerWidth - 1)) return "off the right edge, and the page does not scroll sideways";
  return "";
}

const rectsOf = (list) => Array.from(list, (r) => [r.left, r.top, r.right, r.bottom]);

// Every piece of text in the page, in the order of the page: text, and what a box or a list shows.
function pieces() {
  const found = [];
  const walk = (node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      if (!node.nodeValue.trim()) return;
      const range = document.createRange();
      range.selectNodeContents(node);
      const el = node.parentElement;
      found.push({ node, el, raw: node.nodeValue, hid: el ? unseen(el, rectsOf(range.getClientRects())) : "no element" });
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    const tag = node.tagName;
    if (NOT_DRAWN.has(tag) || (node instanceof SVGElement && SVG_NOT_DRAWN.has(tag))) return;
    if (tag === "SELECT") {
      const chosen = node.selectedOptions && node.selectedOptions[0];
      if (chosen && chosen.textContent.trim()) found.push({ el: node, raw: chosen.textContent, hid: unseen(node, rectsOf(node.getClientRects())) });
      return;
    }
    if (tag === "TEXTAREA" || (tag === "INPUT" && (TYPED.has(node.type) || PRESSED.has(node.type)))) {
      const shown = node.value || (PRESSED.has(node.type) ? "" : node.getAttribute("placeholder") || "");
      if (shown.trim()) found.push({ el: node, raw: shown, hid: unseen(node, rectsOf(node.getClientRects())) });
      return;
    }
    if (tag === "IFRAME" || tag === "OBJECT" || tag === "EMBED") return;
    for (const child of node.childNodes) walk(child);
  };
  if (document.body) walk(document.body);
  return found;
}

// One string of the pieces without spaces, and where each piece starts in it.
function joined(list) {
  let text = "";
  const starts = [];
  for (const piece of list) {
    starts.push(text.length);
    if (piece.sq === undefined) piece.sq = squash(piece.raw);
    text += piece.sq;
  }
  return { text, starts };
}

// The rectangles of the part of a piece between two places of its squashed text.
function partRects(piece, from, to) {
  if (!piece.node) return rectsOf(piece.el.getClientRects());
  if (!piece.map) {
    piece.map = [];
    for (let i = 0; i < piece.raw.length; i += 1) if (!/\s/.test(piece.raw[i])) piece.map.push(i);
  }
  const range = document.createRange();
  range.setStart(piece.node, piece.map[from]);
  range.setEnd(piece.node, piece.map[to - 1] + 1);
  return rectsOf(range.getClientRects());
}

// Where a line stands: every place it is found among the pieces, the best one first.
function place(list, all, line) {
  let best = null;
  for (let at = all.text.indexOf(line), tries = 0; at !== -1 && tries < 40; at = all.text.indexOf(line, at + 1), tries += 1) {
    const end = at + line.length;
    let total = 0, kept = 0, on = true, by = "";
    let box = null;
    for (let i = 0; i < list.length; i += 1) {
      const start = all.starts[i], stop = start + list[i].sq.length;
      if (stop <= at || start >= end) continue;
      const c = clips(list[i].el);
      for (const r of partRects(list[i], Math.max(at, start) - start, Math.min(end, stop) - start)) {
        if (area(r) <= 0.25) continue;
        total += area(r);
        kept += area(cut(r, c.hard));
        if (area(cut(r, c.hard)) < area(r) * 0.98) by = c.by;
        const reach = cut(view(), c.soft);
        if (r[0] < reach[0] - 1 || r[1] < reach[1] - 1 || r[2] > reach[2] + 1 || r[3] > reach[3] + 1) on = false;
        box = box ? [Math.min(box[0], r[0]), Math.min(box[1], r[1]), Math.max(box[2], r[2]), Math.max(box[3], r[3])] : r.slice();
      }
    }
    const whole = total > 0 && kept >= total * 0.98;
    const found = { seen: whole, on: whole && on, cut: whole ? "" : "partly cut off by " + by + " (overflow hidden)", box };
    if (!best || (found.seen && !best.seen) || (found.on && !best.on)) best = found;
    if (best.on) break;
  }
  return best;
}

// arg.lines: the lines to look for, already without spaces and in small letters.
function seen(arg) {
  const everything = pieces();
  const drawn = everything.filter((piece) => !piece.hid);
  const visible = joined(drawn), all = joined(everything);
  const lines = (arg.lines || []).map((line) => {
    const found = place(drawn, visible, line);
    if (found && found.seen) return { seen: true, on: found.on, box: found.box, hiding: [] };
    // not seen: is it on the page at all, and what hides it?
    const hiding = [];
    if (found) hiding.push(found.cut);
    const at = all.text.indexOf(line);
    if (at !== -1) {
      for (let i = 0; i < everything.length; i += 1) {
        const start = all.starts[i], stop = start + everything[i].sq.length;
        if (stop > at && start < at + line.length && everything[i].hid && !hiding.includes(everything[i].hid)) hiding.push(everything[i].hid);
      }
    }
    return { seen: false, on: false, box: found ? found.box : null, hiding, present: at !== -1 || Boolean(found) };
  });
  return {
    lines,
    text: arg.text === false ? "" : drawn.map((piece) => plain(piece.raw)).join("\n"),
    hidden: everything.length - drawn.length,
    box: boxName,
    width: window.innerWidth,
    height: window.innerHeight,
    scroll: [Math.round(window.scrollX), Math.round(window.scrollY)],
    page: [document.documentElement.scrollWidth, document.documentElement.scrollHeight],
  };
}

// The page's main heading as a person sees it (the first h1, or role heading of level 1, that is drawn), or "".
// While a box is open over the page, the page's heading is behind it: the box's own title is what is seen.
function heading() {
  if (BOX) return boxName;
  for (const el of document.querySelectorAll('h1, [role="heading"][aria-level="1"]')) {
    const range = document.createRange();
    range.selectNodeContents(el);
    if (plain(el.textContent || "") && !unseen(el, rectsOf(range.getClientRects()))) return plain(el.textContent);
  }
  return "";
}

// A frame in the page: whether it is drawn, and the part of the screen its inside shows.
function frame(el) {
  const r = el.getBoundingClientRect();
  const inside = [r.left + el.clientLeft, r.top + el.clientTop, r.left + el.clientLeft + el.clientWidth, r.top + el.clientTop + el.clientHeight];
  return { hid: unseen(el, [inside]), inside, reach: cut(cut(view(), clips(el).soft), inside) };
}

// Everything a person can press or fill in, by kind and name, with why it cannot be reached when it cannot.
// A control in a panel that is parked off the screen (a drawer that is put away) is said to be "put away".
function controls() {
  const kinds = 'a[href], button, input:not([type="hidden"]), select, textarea, summary, [role="button"], [role="link"], [role="tab"], [role="checkbox"], [role="menuitem"]';
  const wide = Math.max(document.documentElement.scrollWidth, window.innerWidth);
  const sideways = !["hidden", "clip"].includes(getComputedStyle(document.documentElement).overflowX) && !["hidden", "clip"].includes(getComputedStyle(document.body).overflowX);
  const found = [];
  for (const el of document.querySelectorAll(kinds)) {
    const role = el.getAttribute("role") || { A: "link", BUTTON: "button", SELECT: "list", TEXTAREA: "box", SUMMARY: "fold", INPUT: PRESSED.has(el.type) ? "button" : el.type === "checkbox" || el.type === "radio" ? el.type : el.type === "file" ? "file" : "box" }[el.tagName] || el.tagName.toLowerCase();
    let name = el.getAttribute("aria-label") || "";
    if (!name && el.labels && el.labels.length) name = el.labels[0].textContent;
    if (!name && el.getAttribute("aria-labelledby")) name = (document.getElementById(el.getAttribute("aria-labelledby")) || {}).textContent || "";
    if (!name) name = el.tagName === "INPUT" ? el.getAttribute("placeholder") || el.value || "" : el.tagName === "SELECT" ? "" : el.textContent || "";
    if (!name) name = el.getAttribute("title") || "";
    // a file box is drawn as its label (the box itself is one pixel): its label is what a person presses
    const drawnAs = el.tagName === "INPUT" && el.type === "file" && el.labels && el.labels.length ? el.labels[0] : el;
    const rects = rectsOf(drawnAs.getClientRects());
    let lost = unseen(drawnAs, rects);
    const put = /^parked off the screen/.test(lost);
    const r = drawnAs.getBoundingClientRect();
    if (!lost) {
      const c = clips(drawnAs);
      const kept = rects.reduce((sum, one) => sum + area(cut(one, c.hard)), 0), total = rects.reduce((sum, one) => sum + area(one), 0);
      if (total > 0 && kept < total * 0.5) lost = "more than half cut off by " + c.by;
      else if (!c.fixed && r.left + window.scrollX >= wide - 1) lost = "pushed off the right edge of the page";
      else if (!c.fixed && !sideways && r.right + window.scrollX > window.innerWidth + 1 && r.left + window.scrollX >= window.innerWidth - 8) lost = "off the right edge, and the page does not scroll sideways";
    }
    found.push({ role, name: plain(name).slice(0, 80), lost: put ? "" : lost, put, off: !el.disabled ? "" : "switched off", at: [Math.round(r.left + window.scrollX), Math.round(r.top + window.scrollY), Math.round(r.width), Math.round(r.height)] });
  }
  return { controls: found, sideways: document.documentElement.scrollWidth > window.innerWidth + 1, width: window.innerWidth };
}

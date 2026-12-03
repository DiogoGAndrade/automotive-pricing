// Hand-written SVG charts: one axis each, thin marks, a tooltip on every mark.
import { h } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";

function s(tag, attributes = {}, ...children) {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (key === "fill" || key === "stroke") node.style[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children);
  return node;
}

const text = (x, y, content, attributes = {}) => s("text", { x, y, ...attributes }, content);

let tip;
function showTip(event, lines) {
  tip ??= document.body.appendChild(h("div", { class: "tooltip", role: "tooltip" }));
  tip.replaceChildren(h("strong", {}, lines[0]), ...lines.slice(1).map((line) => h("div", {}, line)));
  tip.hidden = false;
  const box = event.target.getBoundingClientRect();
  const x = event.clientX ?? box.left + box.width / 2;
  const y = event.clientY ?? box.top;
  const left = Math.min(x + 12, window.innerWidth - tip.offsetWidth - 8);
  tip.style.left = `${Math.max(8, left)}px`;
  tip.style.top = `${Math.max(8, y - tip.offsetHeight - 12)}px`;
}
export const hideTip = () => {
  if (tip) tip.hidden = true;
};
window.addEventListener("scroll", hideTip, { passive: true });

function hover(node, lines) {
  node.addEventListener("pointermove", (event) => showTip(event, lines));
  node.addEventListener("pointerleave", hideTip);
  node.addEventListener("focus", (event) => showTip(event, lines));
  node.addEventListener("blur", hideTip);
  // The tooltip text is also the mark's accessible name.
  node.setAttribute("aria-label", lines.join(", "));
  if (!node.hasAttribute("role")) node.setAttribute("role", "img");
  return node;
}

// A keyboard choice redraws its chart; this puts the focus back on the chosen mark.
let refocus = null;

function press(node, label, action) {
  node.setAttribute("role", "button");
  node.setAttribute("tabindex", "0");
  node.setAttribute("aria-label", label);
  node.addEventListener("click", action);
  node.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      refocus = label;
      action();
    }
  });
  if (label === refocus) {
    refocus = null;
    queueMicrotask(() => node.focus());
  }
  return node;
}

function canvas(container, height, label) {
  const width = Math.max(280, Math.floor(container.clientWidth) || 640);
  const root = s("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "group", "aria-label": label });
  container.replaceChildren(root);
  return { root, width };
}

const linear = (d0, d1, r0, r1) => (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
const logarithmic = (d0, d1, r0, r1) => {
  const scale = linear(Math.log(d0), Math.log(d1), r0, r1);
  return (v) => scale(Math.log(v));
};

function niceTicks(max, wanted = 4) {
  const raw = max / wanted || 1;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((v) => v >= raw);
  const ticks = [];
  for (let v = 0; v < max + step; v += step) ticks.push(+v.toFixed(10));
  return ticks;
}

const clip = (label, width) => {
  const room = Math.max(6, Math.floor(width / 6.8));
  return label.length > room ? `${label.slice(0, room - 1)}…` : label;
};

// A bar anchored to its baseline with a rounded data end.
function barPath(x, y, width, height, horizontal) {
  const r = Math.min(4, horizontal ? width : height, (horizontal ? height : width) / 2);
  return horizontal
    ? `M${x},${y}h${width - r}q${r},0 ${r},${r}v${height - 2 * r}q0,${r} ${-r},${r}h${r - width}z`
    : `M${x},${y + height}v${r - height}q0,${-r} ${r},${-r}h${width - 2 * r}q${r},0 ${r},${r}v${height - r}z`;
}

// items: {label, value, shown, note, tip, selected, onSelect}
export function bars(container, items, { label, colour = "var(--petrol)" }) {
  const row = 26;
  const { root, width } = canvas(container, items.length * row + 4, label);
  const left = Math.min(220, width * 0.4);
  const right = 104;
  const x = linear(0, Math.max(...items.map((d) => d.value), 1e-9), 0, width - left - right);
  items.forEach((d, i) => {
    const y = i * row + 2;
    const group = s("g", d.selected ? { class: "selected" } : {});
    group.append(
      s("rect", { class: "hit", x: 0, y, width, height: row }),
      text(left - 8, y + 17, clip(d.label, left - 8), { "text-anchor": "end", class: "strong" }),
      " ", // keeps the visible words apart in the text content
      s("path", { d: barPath(left, y + 5, Math.max(1, x(d.value)), row - 10, true), fill: d.colour ?? colour }),
      text(left + x(d.value) + 6, y + 17, d.shown),
    );
    hover(group, d.tip ?? [d.label, d.shown]);
    if (d.onSelect) press(group, `${clip(d.label, left - 8)} ${d.shown}. ${d.label}, show over time.`, d.onSelect);
    root.append(group);
  });
}

export function columns(container, items, { label, format, colour = "var(--petrol)" }) {
  const height = 190;
  const { root, width } = canvas(container, height, label);
  const ticks = niceTicks(Math.max(...items.map((d) => d.value), 1));
  const y = linear(0, ticks.at(-1), height - 26, 8);
  const band = (width - 40) / items.length;
  for (const t of ticks) {
    root.append(
      s("line", { class: "gridline", x1: 36, x2: width, y1: y(t), y2: y(t) }),
      text(30, y(t) + 4, format(t), { "text-anchor": "end" }),
    );
  }
  const every = Math.ceil(46 / band);
  items.forEach((d, i) => {
    const x = 40 + i * band;
    const group = s("g");
    group.append(s("rect", { class: "hit", x, y: 0, width: band, height: height - 26 }));
    if (d.value > 0) {
      group.append(s("path", { d: barPath(x + 1, y(d.value), Math.max(2, band - 2), y(0) - y(d.value)), fill: colour }));
    }
    hover(group, d.tip);
    root.append(group);
    if (i % every === 0) root.append(text(x + band / 2, height - 8, d.label, { "text-anchor": "middle" }));
  });
}

// series: [{name, colour, values: [share per x]}]
export function stacked(container, xs, series, { label, format }) {
  const height = 260;
  const { root, width } = canvas(container, height, label);
  const y = linear(0, 1, height - 26, 6);
  const band = (width - 44) / xs.length;
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    root.append(
      s("line", { class: "gridline", x1: 40, x2: width, y1: y(t), y2: y(t) }),
      text(34, y(t) + 4, `${t * 100}%`, { "text-anchor": "end" }),
    );
  }
  xs.forEach((year, i) => {
    const x = 44 + i * band;
    let base = 0;
    for (const part of series) {
      const value = part.values[i] ?? 0;
      const top = y(base + value);
      const size = y(base) - top;
      if (size > 0) {
        const mark = s("rect", {
          x: x + band * 0.14,
          y: top,
          width: band * 0.72,
          height: Math.max(0.5, size - 2),
          fill: part.colour,
          tabindex: 0,
        });
        hover(mark, [part.name, `${year}: ${format(value)}`]);
        root.append(mark);
      }
      base += value;
    }
    if ((xs.length - 1 - i) % Math.ceil(36 / band) === 0) {
      root.append(text(x + band / 2, height - 8, year, { "text-anchor": "middle" }));
    }
  });
}

// from: baseline of the axis; zero unless the series is an index.
export function lines(container, xs, series, { label, format, from = 0, endLabels = true }) {
  const height = 240;
  const { root, width } = canvas(container, height, label);
  const values = series.flatMap((d) => d.values).filter((v) => v !== null);
  const ticks = niceTicks(Math.max(...values, 1e-9) - from).map((t) => t + from);
  const y = linear(from, ticks.at(-1), height - 26, 10);
  const x = linear(0, xs.length - 1, 52, width - (endLabels ? 62 : 14));
  for (const t of ticks) {
    root.append(
      s("line", { class: "gridline", x1: 48, x2: width, y1: y(t), y2: y(t) }),
      text(42, y(t) + 4, format(t, true), { "text-anchor": "end" }),
    );
  }
  const every = Math.ceil(36 / (x(1) - x(0) || 36));
  xs.forEach((year, i) => {
    if ((xs.length - 1 - i) % every === 0) root.append(text(x(i), height - 8, year, { "text-anchor": "middle" }));
  });
  const ends = [];
  for (const part of series) {
    let path = "";
    let pen = "M";
    part.values.forEach((value, i) => {
      if (value === null) {
        pen = "M";
        return;
      }
      path += `${pen}${x(i)},${y(value)}`;
      pen = "L";
    });
    root.append(s("path", { d: path, fill: "none", stroke: part.colour, "stroke-width": 2 }));
    part.values.forEach((value, i) => {
      if (value === null) return;
      const point = s("g", { tabindex: 0 });
      point.append(
        s("circle", { class: "hit", cx: x(i), cy: y(value), r: 12 }),
        s("circle", { cx: x(i), cy: y(value), r: 4, fill: part.colour, stroke: "var(--surface)", "stroke-width": 2 }),
      );
      hover(point, [part.name, `${xs[i]}: ${format(value)}`]);
      root.append(point);
    });
    const last = part.values.at(-1);
    if (last !== null && last !== undefined) ends.push({ at: y(last), shown: format(last) });
  }
  if (!endLabels) return;
  let placed = -Infinity;
  for (const end of ends.sort((a, b) => a.at - b.at)) {
    placed = Math.max(end.at, placed + 14);
    root.append(text(x(xs.length - 1) + 9, placed + 4, end.shown, { class: "strong" }));
  }
}

// One row per car: its list price against the range expected from its specification.
export function ranges(container, items, { label, domain, format }) {
  const row = 30;
  const { root, width } = canvas(container, items.length * row + 30, label);
  const left = Math.min(250, width * 0.42);
  const x = logarithmic(domain[0], domain[1], left + 8, width - 8);
  const ticks = [1e4, 2e4, 4e4, 8e4, 1.6e5, 3.2e5, 6.4e5, 1.28e6].filter((t) => t >= domain[0] && t <= domain[1]);
  for (const t of ticks) {
    root.append(
      s("line", { class: "gridline", x1: x(t), x2: x(t), y1: 20, y2: items.length * row + 24 }),
      text(x(t), 13, format(t), { "text-anchor": "middle" }),
    );
  }
  items.forEach((d, i) => {
    const y = i * row + 24;
    const middle = y + row / 2;
    const group = s("g", d.selected ? { class: "selected" } : {});
    group.append(
      s("rect", { class: "hit", x: 0, y, width, height: row }),
      text(0, middle - 2, clip(d.label, left), { class: "strong" }),
      " ",
      text(0, middle + 11, clip(d.sub, left)),
      s("rect", { x: x(d.low), y: middle - 5, width: x(d.high) - x(d.low), height: 10, rx: 5, fill: "var(--range)" }),
      s("rect", { x: x(d.centre) - 1.5, y: middle - 9, width: 3, height: 18, fill: "var(--secondary)" }),
      s("circle", { cx: x(d.value), cy: middle, r: 5, fill: "var(--petrol)", stroke: "var(--surface)", "stroke-width": 2 }),
    );
    hover(group, d.tip);
    press(group, `${clip(d.label, left)} ${clip(d.sub, left)} ${d.label}, ${d.sub}, ${d.tip.slice(1).join(", ")}`, d.onSelect);
    root.append(group);
  });
}

// Coefficients with 95% intervals around a zero line. items: {label, group, estimates: [...]}
export function intervals(container, items, { label }) {
  const stackedLabels = (container.clientWidth || 640) < 520;
  const row = stackedLabels ? 56 : 44;
  const head = stackedLabels ? 16 : 0;
  const { root, width } = canvas(container, items.length * row + 30, label);
  const left = stackedLabels ? 0 : Math.min(290, width * 0.45);
  const all = items.flatMap((d) => d.estimates);
  const low = Math.min(0, ...all.map((e) => e.low));
  const high = Math.max(0, ...all.map((e) => e.high));
  const x = linear(Math.floor(low * 2) / 2, Math.ceil(high * 2) / 2, left + 10, width - 10);
  for (let t = Math.floor(low * 2) / 2; t <= Math.ceil(high * 2) / 2; t += 0.5) {
    root.append(
      s("line", { class: t === 0 ? "axisline" : "gridline", x1: x(t), x2: x(t), y1: 0, y2: items.length * row }),
      text(x(t), items.length * row + 18, String(t).replace("-", "−"), { "text-anchor": "middle" }),
    );
  }
  root.append(s("line", { x1: x(0), x2: x(0), y1: 0, y2: items.length * row, stroke: "var(--ink)", "stroke-width": 1.5 }));
  items.forEach((d, i) => {
    const y = i * row;
    if (stackedLabels) {
      root.append(text(0, y + 12, clip(d.label, width), { class: "strong" }));
    } else {
      const words = d.label.split(" ");
      const room = Math.floor(left / 6.8);
      const first = [];
      while (words.length && [...first, words[0]].join(" ").length <= room) first.push(words.shift());
      root.append(text(0, y + (words.length ? 18 : 26), first.join(" "), { class: "strong" }));
      if (words.length) root.append(text(0, y + 33, clip(words.join(" "), left), { class: "strong" }));
    }
    d.estimates.forEach((e, j) => {
      const at = y + head + 15 + j * 15;
      const group = s("g", { tabindex: 0 });
      group.append(
        s("rect", { class: "hit", x: x(e.low) - 6, y: at - 7, width: x(e.high) - x(e.low) + 12, height: 14 }),
        s("line", { x1: x(e.low), x2: x(e.high), y1: at, y2: at, stroke: e.colour, "stroke-width": 2 }),
        s("circle", { cx: x(e.value), cy: at, r: 4.5, fill: e.colour, stroke: "var(--surface)", "stroke-width": 2 }),
      );
      hover(group, e.tip);
      root.append(group);
    });
  });
}

// Points: {x, y (share, positive), label, tip}
export function scatter(container, points, { label, xTitle, yTitle, named = 6 }) {
  const height = 360;
  const { root, width } = canvas(container, height, label);
  const xs = points.map((p) => p.x);
  const x0 = Math.floor(Math.min(0, ...xs) * 4) / 4;
  const x1 = Math.ceil(Math.max(0, ...xs) * 4) / 4;
  const x = linear(x0, x1, 52, width - 12);
  const y0 = Math.min(...points.map((p) => p.y)) / 1.4;
  const y1 = Math.min(1, Math.max(...points.map((p) => p.y)) * 1.4);
  const y = logarithmic(y0, y1, height - 42, 20);
  for (const t of [0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1].filter((v) => v >= y0 && v <= y1)) {
    root.append(
      s("line", { class: "gridline", x1: 48, x2: width, y1: y(t), y2: y(t) }),
      text(42, y(t) + 4, `${+(t * 100).toFixed(1)}%`, { "text-anchor": "end" }),
    );
  }
  const step = x1 - x0 > 1.5 ? 0.5 : 0.25;
  for (let t = Math.ceil(x0 / step) * step; t <= x1 + 1e-9; t += step) {
    root.append(
      s("line", { class: t === 0 ? "axisline" : "gridline", x1: x(t), x2: x(t), y1: 20, y2: height - 42 }),
      text(x(t), height - 26, String(+t.toFixed(2)).replace("-", "−"), { "text-anchor": "middle" }),
    );
  }
  root.append(text(0, 10, yTitle), text(width - 12, height - 6, xTitle, { "text-anchor": "end" }));
  for (const p of points) {
    const group = s("g", { tabindex: 0 });
    group.append(
      s("circle", { class: "hit", cx: x(p.x), cy: y(p.y), r: 11 }),
      s("circle", { cx: x(p.x), cy: y(p.y), r: 5, fill: "var(--petrol)", stroke: "var(--surface)", "stroke-width": 2 }),
    );
    hover(group, p.tip);
    root.append(group);
  }
  const taken = [];
  for (const p of [...points].sort((a, b) => b.weight - a.weight).slice(0, named)) {
    const wide = p.label.length * 6.6;
    const start = Math.min(x(p.x) + 8, width - wide);
    const at = y(p.y) - 7;
    if (taken.some((b) => Math.abs(b.at - at) < 13 && start < b.end && start + wide > b.start)) continue;
    taken.push({ at, start, end: start + wide });
    root.append(text(start, at, p.label, { class: "strong" }));
  }
}

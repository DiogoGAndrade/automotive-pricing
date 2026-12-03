// Small DOM and number helpers. Data strings only ever reach the page as text nodes.

export const POWERTRAINS = ["Petrol ICE", "Diesel ICE", "HEV", "PHEV", "BEV"];

const POWERTRAIN_NAMES = {
  "Petrol ICE": "Petrol",
  "Diesel ICE": "Diesel",
  HEV: "Hybrid",
  PHEV: "Plug-in hybrid",
  BEV: "Battery electric",
  Other: "Other",
  Unknown: "Not classified",
  "Other or not reported": "Other or not reported",
};

const COLOURS = {
  "Petrol ICE": "var(--petrol)",
  "Diesel ICE": "var(--diesel)",
  HEV: "var(--hev)",
  PHEV: "var(--phev)",
  BEV: "var(--bev)",
};

export const powertrainName = (key) => POWERTRAIN_NAMES[key] ?? key;
export const powertrainColour = (key) => COLOURS[key] ?? "var(--rest)";

export function h(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attributes)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined));
  return node;
}

// {columns, rows} as written by the export script, turned into objects.
export const records = ({ columns, rows }) =>
  rows.map((row) => Object.fromEntries(columns.map((column, i) => [column, row[i]])));

export const unique = (values) => [...new Set(values)];
export const total = (items, key) => items.reduce((sum, item) => sum + (item[key] ?? 0), 0);

export function groupSum(items, keyOf, valueKey = "registrations") {
  const groups = new Map();
  for (const item of items) {
    const key = keyOf(item);
    groups.set(key, (groups.get(key) ?? 0) + item[valueKey]);
  }
  return groups;
}

export function median(values) {
  const sorted = values.filter((v) => v !== null).sort((a, b) => a - b);
  if (!sorted.length) return null;
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

const whole = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
export const count = (value) => (value === null ? "not reported" : whole.format(value));
export const euro = (value) => (value === null ? "not reported" : `€${whole.format(value)}`);
export const euroShort = (value) =>
  value >= 1e6 ? `€${+(value / 1e6).toFixed(1)}m` : `€${+(value / 1e3).toFixed(0)}k`;
export const percent = (value, digits = 1) =>
  value === null ? "not reported" : `${(value * 100).toFixed(digits)}%`;
export const signed = (value, digits = 1) =>
  `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(digits)}`;

export function select(label, options, value, onChange) {
  const control = h(
    "select",
    { onchange: (event) => onChange(event.target.value) },
    options.map(([key, text]) => h("option", { value: key, selected: String(key) === String(value) }, text)),
  );
  return h("label", {}, label, control);
}

export function legend(items) {
  return h(
    "ul",
    { class: "legend" },
    items.map(({ label, colour, shape }) => {
      const swatch = h("span", { class: `swatch ${shape ?? ""}`, "aria-hidden": "true" });
      swatch.style.background = colour;
      return h("li", {}, swatch, label);
    }),
  );
}

export function dataTable(headers, rows, caption = "Show as table") {
  return h(
    "details",
    {},
    h("summary", {}, caption),
    h(
      "div",
      { class: "scroll", tabindex: "0" },
      h(
        "table",
        {},
        h("thead", {}, h("tr", {}, headers.map((text) => h("th", { scope: "col" }, text)))),
        h("tbody", {}, rows.map((row) => h("tr", {}, row.map((cell) => h("td", {}, String(cell)))))),
      ),
    ),
  );
}

export const limits = (items) => h("ul", { class: "limits" }, items.map((text) => h("li", {}, text)));

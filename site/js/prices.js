// View 1: French list prices against what the specification would predict.
import { columns, ranges } from "./charts.js";
import {
  count, dataTable, euro, euroShort, h, legend, limits, median, percent, powertrainName,
  records, select, unique,
} from "./ui.js";

const BINS = [0, 15e3, 20e3, 25e3, 30e3, 40e3, 50e3, 60e3, 80e3, 100e3, 150e3, 250e3, Infinity];
const PAGE = 20;
const MODEL_NAMES = {
  median: "Guess the typical price",
  ridge: "Linear model (ridge)",
  boosting: "Gradient boosting",
};

const titleCase = (value) => value.charAt(0) + value.slice(1).toLowerCase();

export function prices(root, { pricing, meta }) {
  const variants = records(pricing.variants).map((v, id) => ({ ...v, id }));
  const unseen = Object.fromEntries(records(pricing.unseen_families).map((r) => [r.model, r]));
  const interval = records(pricing.intervals).find((r) => r.model === "boosting");
  const effects = Object.fromEntries(records(pricing.hedonic).map((r) => [r.term, r]));
  const state = { make: "", powertrain: "", body: "", query: "", sort: "cheap", shown: PAGE, selected: null };

  const options = (key, name = (v) => v) => [
    ["", "All"],
    ...unique(variants.map((v) => v[key])).sort().map((v) => [v, name(v)]),
  ];
  const set = (key) => (value) => {
    Object.assign(state, { [key]: value, shown: PAGE, selected: null });
    update();
  };

  const histogram = h("div", { class: "chart" });
  const histogramNote = h("p", { class: "note", "aria-live": "polite" });
  const histogramTable = h("div");
  const list = h("div", { class: "chart" });
  const sheet = h("aside", { class: "sheet", "aria-live": "polite" });
  const more = h("button", { type: "button", onclick: () => { state.shown += PAGE; update(); } }, "Show more cars");
  const listNote = h("p", { class: "note" });

  const tenPercent = (c) => percent(1.1 ** c - 1);

  root.append(
    h("h2", {}, "How far do specifications go in accounting for a list price?"),
    h("p", { class: "answer" },
      `For a model family it had never seen, the model was typically ${euro(unseen.boosting.median_ae_eur)} away from the French list price. Guessing the typical price is typically ${euro(unseen.median.median_ae_eur)} away.`),
    h("p", { class: "note" },
      `${count(variants.length)} distinct cars in ${count(pricing.families)} model families, from one ADEME file updated ${meta.ademe_data_updated}. The file does not say whether prices include tax or options.`),

    h("div", { class: "filters" },
      select("Make", options("make"), "", set("make")),
      select("Powertrain", options("powertrain", powertrainName), "", set("powertrain")),
      select("Body", options("body", titleCase), "", set("body")),
      h("label", {}, "Name contains",
        h("input", { type: "search", oninput: (e) => set("query")(e.target.value.trim().toLowerCase()) })),
      select("Sort cars by", [
        ["cheap", "List price, low to high"],
        ["price", "List price, high to low"],
        ["above", "Furthest above estimate"],
        ["below", "Furthest below estimate"],
      ], state.sort, set("sort")),
    ),

    h("div", { class: "panel" }, h("h3", {}, "List prices of the selected cars"), histogramNote, histogram, histogramTable),

    h("div", { class: "block" },
      h("h3", {}, "Each car against its expected range"),
      h("p", { class: "note" },
        `Every estimate is held out: it comes from a model trained without that car's family. No in-sample fits and no invented cars are shown. Ranges are split-conformal, calibrated on other training families; they are meant to hold 90% of prices; here they hold ${percent(pricing.shown_interval_coverage, 0)}. A price outside its range does not mean the car is over- or underpriced: the model sees nothing about equipment or brand position beyond the make. Choose a car for its details.`),
      legend([
        { label: "List price", colour: "var(--petrol)", shape: "dot" },
        { label: "Held-out estimate", colour: "var(--secondary)", shape: "tick" },
        { label: "90% range", colour: "var(--range)" },
      ]),
      h("div", { class: "explorer" }, h("div", { class: "panel" }, list, listNote, more), sheet),
    ),

    h("div", { class: "block" },
      h("h3", {}, "How accurate the estimates are"),
      h("p", { class: "note" },
        `Averages over five repeats of five-fold cross-validation with whole families held out. The typical 90% range is ${euro(interval.median_width_eur)} wide.`),
      accuracy(pricing),
      h("p", {},
        `Errors grow with price. For cars of €100,000 or more the typical error is ${euro(records(pricing.price_bands).find((r) => r.value === ">=100k").median_ae_eur)}.`),
    ),

    h("div", { class: "block" },
      h("h3", {}, "What goes with a higher price"),
      h("p", {},
        `Among cars with a combustion engine of the same make, powertrain, body and gearbox, 10% more engine power goes with a list price about ${tenPercent(effects.power.coefficient)} higher (95% interval ${tenPercent(effects.power.ci_low)} to ${tenPercent(effects.power.ci_high)}), and 10% more mass with one about ${tenPercent(effects.mass.coefficient)} higher (${tenPercent(effects.mass.ci_low)} to ${tenPercent(effects.mass.ci_high)}).`),
      h("p", { class: "note" },
        "These are associations in one catalogue. Adding power or weight to a car would not necessarily raise its price by this much."),
    ),

    h("div", { class: "block" },
      h("h3", {}, "Limits"),
      limits([
        "Catalogue prices, not what buyers pay. VAT, options and the date each price refers to are not fully documented.",
        "The file is not a representative or sales-weighted sample of cars sold in France.",
        "One snapshot in time, so nothing here is a forecast or a price trend.",
        "BMW and MINI make up almost half of the rows in the source file, before repeated rows are collapsed.",
        "Equipment, finish, warranty and brand position are not in the data.",
        "14 of the cars have a twin with identical specifications in another family, which makes errors slightly optimistic.",
      ]),
    ),
  );

  function filtered() {
    const gap = (v) => v.price_eur / v.centre_eur;
    const order = {
      price: (a, b) => b.price_eur - a.price_eur,
      cheap: (a, b) => a.price_eur - b.price_eur,
      above: (a, b) => gap(b) - gap(a),
      below: (a, b) => gap(a) - gap(b),
    }[state.sort];
    return variants
      .filter((v) =>
        ["make", "powertrain", "body"].every((key) => !state[key] || v[key] === state[key]) &&
        (!state.query || `${v.make} ${v.model_family} ${v.src_description}`.toLowerCase().includes(state.query)))
      .sort(order);
  }

  function describe(car, selection) {
    if (!car) {
      sheet.replaceChildren(h("p", {}, "No car matches these filters. Clear a filter to see cars again."));
      return;
    }
    const outside = car.price_eur > car.upper_eur ? "above" : car.price_eur < car.lower_eur ? "below" : "inside";
    const difference = car.price_eur / car.centre_eur - 1;
    const power = car.engine_power_kw ?? car.electric_nominal_power_kw;
    const peers = selection.map((v) => v.engine_power_kw).filter((v) => v !== null);
    const row = (term, value) => [h("dt", {}, term), h("dd", {}, value)];
    sheet.replaceChildren(
      h("h3", {}, `${car.make} ${car.src_description}`),
      h("p", { class: "figure" }, euro(car.price_eur)),
      h("p", {},
        `List price ${percent(Math.abs(difference), 0)} ${difference >= 0 ? "above" : "below"} the held-out estimate and ${outside} the 90% range.`),
      h("dl", {},
        row("Held-out estimate", euro(car.centre_eur)),
        row("90% range", `${euroShort(car.lower_eur)} to ${euroShort(car.upper_eur)}`),
        row("Model family", car.model_family),
        row("Powertrain", powertrainName(car.powertrain)),
        row("Body", titleCase(car.body)),
        row(car.engine_power_kw === null ? "Electric rated power" : "Engine power",
          power === null ? "not reported" : `${count(power)} kW`),
        row("Kerb mass", car.kerb_mass_kg === null ? "not reported" : `${count(car.kerb_mass_kg)} kg`),
        row("Median engine power, selection", peers.length ? `${count(median(peers))} kW` : "not reported"),
        row("Median mass, selection", `${count(median(selection.map((v) => v.kerb_mass_kg)))} kg`),
        row("Median price, selection", euro(median(selection.map((v) => v.price_eur)))),
      ),
    );
  }

  function update() {
    const selection = filtered();
    const bins = BINS.slice(0, -1).map((low, i) => {
      const high = BINS[i + 1];
      const n = selection.filter((v) => v.price_eur >= low && v.price_eur < high).length;
      const range = high === Infinity ? `${euroShort(low)} or more`
        : low === 0 ? `under ${euroShort(high)}` : `${euroShort(low)} to under ${euroShort(high)}`;
      return { label: high === Infinity ? `${euroShort(low)}+` : low === 0 ? "€0" : euroShort(low), value: n, range, tip: [range, `${count(n)} cars`] };
    });
    histogramNote.textContent = selection.length
      ? `${count(selection.length)} cars, median list price ${euro(median(selection.map((v) => v.price_eur)))}. Each column starts at the price below it; columns are not equally wide in euros.`
      : "No car matches these filters.";
    columns(histogram, bins, { label: "Number of cars by list price band", format: count });
    histogramTable.replaceChildren(dataTable(["List price", "Cars"], bins.map((b) => [b.range, b.value])));

    const visible = selection.slice(0, state.shown);
    const car = selection.find((v) => v.id === state.selected) ?? selection[0];
    if (visible.length) {
      const domain = [
        Math.min(...visible.map((v) => Math.min(v.lower_eur, v.price_eur))) * 0.9,
        Math.max(...visible.map((v) => Math.max(v.upper_eur, v.price_eur))) * 1.1,
      ];
      ranges(list, visible.map((v) => ({
        label: `${v.make} ${v.src_description}`,
        sub: `${powertrainName(v.powertrain)}, ${titleCase(v.body)}${v.kerb_mass_kg === null ? "" : `, ${count(v.kerb_mass_kg)} kg`}`,
        value: v.price_eur,
        centre: v.centre_eur,
        low: v.lower_eur,
        high: v.upper_eur,
        selected: car && v.id === car.id,
        tip: [`${v.make} ${v.src_description}`, `List price ${euro(v.price_eur)}`, `Estimate ${euro(v.centre_eur)}`,
          `Range ${euro(v.lower_eur)} to ${euro(v.upper_eur)}`],
        onSelect: () => { state.selected = v.id; update(); },
      })), { label: "List price and expected range for each car", domain, format: euroShort });
    } else {
      list.replaceChildren();
    }
    listNote.textContent = `Showing ${count(visible.length)} of ${count(selection.length)}. Price axis is logarithmic.`;
    more.hidden = visible.length >= selection.length;
    describe(car, selection);
  }

  return update;
}

function accuracy(pricing) {
  const unseenVariants = Object.fromEntries(records(pricing.unseen_variants).map((r) => [r.model, r]));
  const rows = records(pricing.unseen_families).map((r) => [
    MODEL_NAMES[r.model],
    euro(r.median_ae_eur),
    euro(r.mae_eur),
    percent(r.mape),
    euro(unseenVariants[r.model].median_ae_eur),
  ]);
  const table = dataTable(
    ["Method", "Typical error (median)", "Mean error", "Mean % error", "Typical error, family partly seen"],
    rows,
    "Accuracy by method",
  );
  table.open = true;
  return h("div", { class: "panel" }, table);
}

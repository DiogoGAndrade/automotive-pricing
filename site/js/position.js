// View 3: relative list price against next-year registration share (Netherlands).
import { intervals, lines, scatter } from "./charts.js";
import { countryName } from "./market.js";
import {
  POWERTRAINS, count, dataTable, h, legend, limits, percent, powertrainName, records, select,
  signed, unique,
} from "./ui.js";

const SPECS = {
  main: "Price one year, share the next",
  diff: "Change in price against change in share",
  S1: "Also holding the number of variants fixed",
  "S2 levels": "Without 2019",
  "S2 diff": "Without 2019, using changes",
  S3: "Without launch years",
  S4: "Without BMW, Mercedes-Benz and Lexus",
};
const UNITS = [
  ["model family", "Model families (headline)", "var(--petrol)"],
  ["commercial name", "Raw commercial names", "var(--diesel)"],
];
const BANDS = {
  "<400cm": "under 4.00 m",
  "400-439cm": "4.00 to 4.39 m",
  "440-469cm": "4.40 to 4.69 m",
  ">=470cm": "4.70 m or longer",
};
const PLACES = [["NL", "var(--petrol)"], ["FR", "var(--diesel)"], ["PT", "var(--hev)"], ["EU27_2020", "var(--phev)"]];

export function position(root, { positioning, market }) {
  const panel = records(positioning.panel);
  const estimates = records(positioning.estimates);
  const summary = positioning.summary["model family"];
  const main = estimates.find((e) => e.unit === "model family" && e.id === "main");
  const lag = summary.spearman_within_segment.lagged_price;
  // Share change that goes with a relative price 0.1 log points higher.
  const effect = (coefficient) => percent(Math.abs(Math.exp(0.1 * coefficient) - 1));

  const years = unique(panel.map((r) => r.year)).sort();
  const state = { year: years.at(-1), powertrain: "BEV", band: null };

  const forest = h("div", { class: "chart" });
  const cloud = h("div", { class: "chart" });
  const cloudNote = h("p", { class: "note", "aria-live": "polite" });
  const cloudTable = h("div");
  const filters = h("div", { class: "filters" });
  const priceIndex = h("div", { class: "chart" });
  const electric = h("div", { class: "chart" });

  const failing = summary.failing.map((id) => SPECS[id].charAt(0).toLowerCase() + SPECS[id].slice(1));
  const verdictText = failing.length
    ? `Somewhat, in the Netherlands, but not firmly. The result is sensitive to how it is measured: it fails ${failing.length} of ${Object.keys(SPECS).length} checks (${failing.join("; ")}).`
    : "As an association in the Netherlands, yes: it holds in every check declared beforehand.";

  const index = priceSeries(market);
  const bev = bevSeries(market);

  root.append(
    h("h2", {}, "Do dearer models of a kind have smaller shares?"),
    h("div", { class: "verdict" },
      h("p", { class: "answer" }, verdictText),
      h("p", {},
        `In the headline estimate, a relative price about 11% higher goes with a segment share about ${effect(main.coefficient)} smaller the next year (95% interval ${effect(main.ci_high)} to ${effect(main.ci_low)} smaller). That is a relative change, not percentage points, and an association, not what a price change would do. Within segments the typical rank correlation is only ${signed(lag.median_rho, 2)}.`),
    ),

    h("div", { class: "block panel" },
      h("h3", {}, "The checks, declared before they were run"),
      h("p", { class: "note" },
        "Each dot is a coefficient with its 95% interval. Left of zero means a higher relative price goes with a smaller share. A line touching zero fails the check."),
      legend(UNITS.map(([, label, colour]) => ({ label, colour, shape: "dot" }))),
      forest,
      h("p", { class: "note" },
        "Raw commercial names pass every check, model families do not. Families were set as the headline before the run. These checks were designed after a first result had been seen, so they are not independent confirmation. A later audit corrected some family groupings; the verdict and the two failing checks did not change."),
      dataTable(
        ["Check", "Unit", "Coefficient", "95% interval", "Rows", "R²"],
        estimates.map((e) => [
          SPECS[e.id], e.unit, signed(e.coefficient, 2),
          `${signed(e.ci_low, 2)} to ${signed(e.ci_high, 2)}`, count(e.observations), e.r_squared.toFixed(2),
        ]),
      ),
    ),

    h("div", { class: "block" },
      h("h3", {}, "Look inside one segment"),
      h("p", { class: "note" },
        "A segment is a year, a powertrain and a car length. Length is a stand-in built for this project, not an official class."),
      filters,
      h("div", { class: "panel" }, cloudNote, cloud, cloudTable),
    ),

    h("div", { class: "block" },
      h("h3", {}, "Why this cannot be called a price effect"),
      limits([
        "Price and demand can move each other: a maker may price a popular car higher.",
        "Supply, incentives, launches, company and lease (fleet) demand, marketing and dealer coverage are not observed.",
        "Prices are catalogue prices including VAT and registration tax, as recorded for cars still on the register. They are not what buyers paid, and not a verified snapshot of list prices in that year.",
        "Segments are built for this project from car length; they are not an official market classification.",
        "A model's price is the median over its registered variants, so the variant list partly reflects what sold.",
        `Only family-years with at least 50 registrations in both years are used: ${count(summary.lagged_panel_rows)} rows for ${count(summary.lagged_panel_models)} model families.`,
        "This is not a price elasticity, and it does not say what would happen if a price were changed.",
      ]),
    ),

    h("div", { class: "block" },
      h("h3", {}, "France, Portugal and the EU: separate trends only"),
      h("p", {},
        "The French price file has no registrations by model and describes a later moment than the registration counts. This project has no open model-level price or registration source for Portugal. So prices and registrations are shown side by side and are not linked."),
      h("div", { class: "pair" },
        trendPanel("Price index for new cars", "Eurostat consumer price index, first year = 100. An index, not a price in euros. The axis starts at 90.", index, priceIndex, (v) => v.toFixed(0)),
        trendPanel("Battery-electric share", "Share of new passenger-car registrations. Eurostat flags a 2025 break in series for France and Portugal.", bev, electric, (v) => percent(v)),
      ),
    ),
  );

  function drawForest() {
    intervals(forest, Object.entries(SPECS).map(([id, label]) => ({
      label,
      estimates: UNITS.map(([unit, name, colour]) => {
        const e = estimates.find((r) => r.id === id && r.unit === unit);
        return {
          value: e.coefficient, low: e.ci_low, high: e.ci_high, colour,
          tip: [name, label, `${signed(e.coefficient, 2)} (${signed(e.ci_low, 2)} to ${signed(e.ci_high, 2)})`],
        };
      }),
    })), { label: "Coefficient on relative price under each check" });
  }

  function drawSegment() {
    const inYear = panel.filter((r) => r.year === Number(state.year));
    const available = POWERTRAINS.filter((p) => inYear.some((r) => r.powertrain === p));
    if (!available.includes(state.powertrain)) state.powertrain = available[0];
    const inPower = inYear.filter((r) => r.powertrain === state.powertrain);
    const bands = Object.keys(BANDS).filter((b) => inPower.some((r) => r.size_band === b));
    if (!bands.includes(state.band)) {
      state.band = bands.reduce((best, b) =>
        inPower.filter((r) => r.size_band === b).length > inPower.filter((r) => r.size_band === best).length ? b : best, bands[0]);
    }
    // The selects are rebuilt, so remember which one the reader was using.
    const set = (key) => (value) => {
      const used = [...filters.querySelectorAll("select")].indexOf(document.activeElement);
      state[key] = value;
      drawSegment();
      filters.querySelectorAll("select")[used]?.focus();
    };
    filters.replaceChildren(
      select("Year of the share", years.map((y) => [y, y]), state.year, set("year")),
      select("Powertrain", available.map((p) => [p, powertrainName(p)]), state.powertrain, set("powertrain")),
      select("Car length", bands.map((b) => [b, BANDS[b]]), state.band, set("band")),
    );
    const rows = inPower.filter((r) => r.size_band === state.band).sort((a, b) => b.share - a.share);
    cloudNote.textContent = `${count(rows.length)} model families. Across: list price in ${state.year - 1} relative to the segment median (0 is the median, 0.1 is about 11% dearer). Up: share of the segment in ${state.year}, logarithmic.`;
    scatter(cloud, rows.map((r) => ({
      x: r.relative_price_lag,
      y: r.share,
      weight: r.share,
      label: `${r.make} ${r.model}`,
      tip: [`${r.make} ${r.model}`, `Relative price ${signed(r.relative_price_lag, 2)}`,
        `Share ${percent(r.share)}`, `${count(r.registrations)} registrations`],
    })), { label: "Relative price against next-year share", xTitle: "Relative list price, year before", yTitle: "Segment share" });
    cloudTable.replaceChildren(dataTable(
      ["Model family", "Relative price", "Share", "Registrations"],
      rows.map((r) => [`${r.make} ${r.model}`, signed(r.relative_price_lag, 2), percent(r.share), count(r.registrations)]),
    ));
  }

  return () => {
    drawForest();
    drawSegment();
    lines(priceIndex, index.years, index.series, { label: "Price index for new cars", format: (v) => v.toFixed(0), from: 90 });
    lines(electric, bev.years, bev.series, { label: "Battery-electric share", format: (v, axis) => percent(v, axis ? 0 : 1) });
  };
}

function trendPanel(title, note, data, chart, format) {
  return h("div", { class: "panel" },
    h("h3", {}, title),
    h("p", { class: "note" }, note),
    legend(data.series.map((s) => ({ label: s.name, colour: s.colour }))),
    chart,
    dataTable(["Place", ...data.years],
      data.series.map((s) => [s.name, ...s.values.map((v) => (v === null ? "not reported" : format(v)))])),
  );
}

function priceSeries(market) {
  const rows = records(market.hicp);
  const years = unique(rows.map((r) => r.year)).sort();
  const series = PLACES.map(([geo, colour]) => {
    const values = years.map((y) => rows.find((r) => r.geo === geo && r.year === y)?.value ?? null);
    const base = values.find((v) => v !== null);
    return { name: countryName(geo), colour, values: values.map((v) => (v === null ? null : (v / base) * 100)) };
  });
  return { years, series };
}

function bevSeries(market) {
  const rows = records(market.europe).filter((r) => r.powertrain === "BEV");
  const years = unique(rows.map((r) => r.year)).sort();
  const series = PLACES.map(([geo, colour]) => ({
    name: countryName(geo),
    colour,
    values: years.map((y) => rows.find((r) => r.geo === geo && r.year === y)?.share ?? null),
  }));
  return { years, series };
}

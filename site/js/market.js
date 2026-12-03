// View 2: new passenger-car registrations by country, year and powertrain.
import { bars, lines, stacked } from "./charts.js";
import {
  POWERTRAINS, count, dataTable, groupSum, h, legend, limits, percent, powertrainColour,
  powertrainName, records, select, signed, total, unique,
} from "./ui.js";

const COUNTRIES = {
  AT: "Austria", BE: "Belgium", BG: "Bulgaria", CY: "Cyprus", CZ: "Czechia", DE: "Germany",
  DK: "Denmark", EE: "Estonia", EL: "Greece", ES: "Spain", EU27_2020: "EU-27", FI: "Finland",
  FR: "France", HR: "Croatia", HU: "Hungary", IE: "Ireland", IT: "Italy", LT: "Lithuania",
  LU: "Luxembourg", LV: "Latvia", MT: "Malta", NL: "Netherlands", PL: "Poland", PT: "Portugal",
  RO: "Romania", SE: "Sweden", SI: "Slovenia", SK: "Slovakia",
};
const FLAGS = {
  b: "a break in series",
  e: "estimated values",
  i: "values imputed by Eurostat or other receiving agencies",
};
const FOLDED = new Set(["Other makes", "Other families"]);
export const countryName = (code) => COUNTRIES[code] ?? code;

export function market(root, { market: data, meta }) {
  const cube = records(data.nl);
  const europe = records(data.europe);
  const years = unique(cube.map((r) => r.year)).sort();
  const [first, last] = [years[0], years.at(-1)];
  const state = { country: "NL", year: String(last), powertrain: "", make: null, family: null };

  const body = h("div");
  const countries = unique(europe.map((r) => r.geo)).sort((a, b) => countryName(a).localeCompare(countryName(b)));
  const change = (key) => (value) => {
    state[key] = value;
    if (key !== "year") Object.assign(state, { make: null, family: null });
    update();
  };

  root.append(
    h("h2", {}, "Who gets registered, and how that has changed"),
    h("p", { class: "answer" }, headline(cube, first, last)),
    h("p", { class: "note" }, official(europe, first, last)),
    h("div", { class: "filters" },
      select("Country", countries.map((c) => [c, countryName(c)]), state.country, change("country")),
      select("Year", years.map((y) => [y, y]), state.year, change("year")),
      select("Powertrain", [["", "All"], ...[...POWERTRAINS, "Other", "Unknown"].map((p) => [p, powertrainName(p)])],
        state.powertrain, change("powertrain")),
    ),
    body,
  );

  function update() {
    body.replaceChildren();
    if (state.country === "NL") netherlands();
    else elsewhere();
  }

  // Every flag for a country, whether it sits on the total or on one powertrain.
  function flagNote(flags) {
    const parts = unique(flags.map((f) => f.flag)).map((flag) => {
      const flagged = unique(flags.filter((f) => f.flag === flag).map((f) => f.year)).sort();
      return `${FLAGS[flag] ?? `flag "${flag}"`} in ${flagged.join(", ")}`;
    });
    return `Eurostat flags on one or more figures: ${parts.join("; ")}.`;
  }

  function netherlands() {
    const year = Number(state.year);
    const scoped = state.powertrain ? cube.filter((r) => r.powertrain === state.powertrain) : cube;
    const scope = state.powertrain ? ` ${powertrainName(state.powertrain).toLowerCase()}` : "";
    const yearTotal = (y) => total(scoped.filter((r) => r.year === y), "registrations");

    function ranking(key, nameOf, title, noun) {
      const chart = h("div", { class: "chart" });
      const trend = h("div", { class: "chart" });
      const trendTitle = h("h3");
      const now = groupSum(scoped.filter((r) => r.year === year), nameOf);
      const before = groupSum(scoped.filter((r) => r.year === first), nameOf);
      const ranked = [...now.entries()]
        .filter(([name]) => !FOLDED.has(name.split("|").at(-1)))
        .sort((a, b) => b[1] - a[1]);
      const all = yearTotal(year);
      const label = (name) => name.replace("|", " ");
      if (!ranked.length) {
        return h("div", { class: "panel" }, h("h3", {}, title),
          h("p", {}, `No ${noun} has at least ${data.threshold}${scope} registrations in ${year}.`));
      }
      const chosen = now.has(state[key]) ? state[key] : ranked[0][0];
      // A name that is absent had too few cars to be shown, which is not the same as none.
      const share = (name, y, groups) => (groups.has(name) && yearTotal(y) ? groups.get(name) / yearTotal(y) : null);
      const place = () => root.isConnected;
      const panel = h("div", { class: "panel" },
        h("h3", {}, title),
        h("p", { class: "note" },
          `Share of ${count(all)}${scope} registrations in ${year}. Top 12 shown. Choose a ${noun} to follow it over time.`),
        chart,
        dataTable(
          [noun === "make" ? "Make" : "Model family", "Registrations", "Share", `Change since ${first}, points`],
          ranked.slice(0, 100).map(([name, n]) => [
            label(name), count(n), percent(n / all, 2),
            year === first ? "not applicable"
              : before.has(name) ? signed((n / all - share(name, first, before)) * 100, 2) : `too few in ${first}`,
          ]),
        ),
        h("div", { class: "block" }, trendTitle,
          h("p", { class: "note" }, `A year without a point had too few registrations to show (under ${data.threshold}), possibly none.`),
          trend),
      );
      queue(() => {
        if (!place()) return;
        bars(chart, ranked.slice(0, 12).map(([name, n]) => ({
          label: label(name),
          value: n / all,
          shown: percent(n / all),
          selected: name === chosen,
          tip: [label(name), `${count(n)} registrations`, `${percent(n / all, 2)} in ${year}`],
          onSelect: () => { state[key] = name; update(); },
        })), { label: title });
        trendTitle.textContent = `${label(chosen)}: share by year`;
        lines(trend, years, [{
          name: label(chosen),
          colour: "var(--petrol)",
          values: years.map((y) => share(chosen, y, groupSum(scoped.filter((r) => r.year === y), nameOf))),
        }], { label: `${label(chosen)} share by year`, format: (v) => percent(v) });
      });
      return panel;
    }

    const reconciliation = records(data.reconciliation).filter((r) => r.geo === "NL" && r.source === "RDW");
    const coverage = (measure, y) => reconciliation.find((r) => r.measure === measure && r.year === y).coverage_ratio;

    body.append(
      h("div", { class: "pair" },
        ranking("make", (r) => r.make, "Makes", "make"),
        ranking("family", (r) => `${r.make}|${r.family}`, "Model families", "model family"),
      ),
      h("p", { class: "note" },
        `Model families group names such as trim and battery versions using written rules. The AI assistant that wrote them also audited them; no independent person has. Counts under ${data.threshold} are folded into "other" groups per year and powertrain. Totals stay exact, but a single name's count can be short by a few cars.`),
      h("div", { class: "block pair" }, mix(scopeMix(cube), "Netherlands", "RDW, cars still on the register"), concentration(data)),
      h("div", { class: "block" },
        h("h3", {}, "Limits of the Dutch figures"),
        limits([
          "Registrations are not sales. They include company, lease and rental cars.",
          `The register is a snapshot of cars still on it. Against Eurostat it holds ${percent(coverage("total", first), 0)} of the ${first} total (${percent(coverage("BEV", first), 0)} for battery-electric cars) and ${percent(coverage("total", last), 0)} for ${last}.`,
          "Why cars are missing was not checked. Shares for early years may be distorted if some kinds of car are missing more often.",
          "The register's passenger cars include motorhomes (about 0.7%) and wheelchair-accessible vehicles.",
          `Retrieved ${meta.rdw_retrieved}. Only complete years are shown.`,
        ]),
      ),
    );
  }

  function elsewhere() {
    const code = state.country;
    const rows = europe.filter((r) => r.geo === code);
    const geoYears = unique(rows.map((r) => r.year)).sort();
    const flags = records(data.europe_flags).filter((r) => r.geo === code);
    const focus = state.powertrain && !["Other", "Unknown"].includes(state.powertrain) ? state.powertrain : "BEV";
    const trend = h("div", { class: "chart" });
    const selectedYear = rows.filter((r) => r.year === Number(state.year));
    const noPlugIn = rows.some((r) => r.powertrain === "PHEV" && !r.registrations);

    const parts = [
      h("p", {},
        `Only powertrain figures are available for ${countryName(code)} in this project. Make and model shares are shown for the Netherlands alone.`),
      flags.length ? h("p", { class: "note" }, flagNote(flags)) : null,
      noPlugIn
        ? h("p", { class: "note" }, "Some years show no plug-in hybrids. They may be counted with hybrids instead of being absent.")
        : null,
      h("div", { class: "pair" },
        mix(rows, countryName(code), "Eurostat"),
        h("div", { class: "panel" },
          h("h3", {}, `${powertrainName(focus)}: share by year`),
          h("p", { class: "note" }, `Share of all new passenger-car registrations in ${countryName(code)}.`),
          trend,
        ),
      ),
      h("div", { class: "block panel" },
        h("h3", {}, `${countryName(code)}, ${state.year}`),
        selectedYear.length
          ? openTable(["Powertrain", "Registrations", "Share"],
            selectedYear.map((r) => [powertrainName(r.powertrain), count(r.registrations), percent(r.share)]))
          : h("p", {}, `Eurostat has no total for ${state.year}. Choose another year.`),
      ),
      code === "FR" ? french() : null,
    ];
    body.append(...parts.filter(Boolean));
    queue(() => {
      if (!trend.isConnected) return;
      lines(trend, geoYears, [{
        name: powertrainName(focus),
        colour: powertrainColour(focus),
        values: geoYears.map((y) => rows.find((r) => r.year === y && r.powertrain === focus)?.share ?? null),
      }], { label: `${powertrainName(focus)} share by year`, format: (v) => percent(v) });
    });
  }

  function french() {
    const gap = records(data.reconciliation)
      .filter((r) => r.geo === "FR" && r.measure === "total")
      .sort((a, b) => a.year - b.year)
      .at(-1);
    return h("div", { class: "block" },
      h("h3", {}, "France from the national source"),
      h("p", { class: "note" },
        `SDES publishes its own counts. In ${gap.year} its total was ${percent(1 - gap.coverage_ratio)} below Eurostat's, and the reason is not known.`),
      mix(records(data.fr_sdes), "France", "SDES"),
    );
  }

  // Composition over time. With a powertrain filter, that powertrain stays highlighted.
  function scopeMix(rows) {
    const byKey = groupSum(rows, (r) => `${r.year}|${r.powertrain}`);
    const byYear = groupSum(rows, (r) => r.year);
    return [...byKey.entries()].map(([key, n]) => {
      const [year, powertrain] = key.split("|");
      return { year: Number(year), powertrain, registrations: n, share: n / byYear.get(Number(year)) };
    });
  }

  function mix(rows, place, source) {
    const chart = h("div", { class: "chart" });
    const mixYears = unique(rows.map((r) => r.year)).sort();
    const rest = unique(rows.map((r) => r.powertrain)).filter((p) => !POWERTRAINS.includes(p));
    const value = (p, y) => rows.find((r) => r.year === y && r.powertrain === p)?.share ?? null;
    const dim = (p) => state.powertrain && state.powertrain !== p;
    const series = POWERTRAINS.map((p) => ({
      name: powertrainName(p),
      colour: dim(p) ? "var(--grid)" : powertrainColour(p),
      values: mixYears.map((y) => value(p, y)),
    }));
    series.push({
      name: "Other or not classified",
      colour: "var(--rest)",
      values: mixYears.map((y) => rest.reduce((sum, p) => sum + (value(p, y) ?? 0), 0)),
    });
    queue(() => {
      if (chart.isConnected) {
        stacked(chart, mixYears, series, { label: `${place} powertrain mix by year`, format: (v) => percent(v) });
      }
    });
    return h("div", { class: "panel" },
      h("h3", {}, `${place}: powertrain mix`),
      h("p", { class: "note" }, `Share of new passenger-car registrations. Source: ${source}.`),
      legend(series.map((s) => ({ label: s.name, colour: s.colour }))),
      chart,
      dataTable(["Powertrain", ...mixYears], series.map((s) => [s.name, ...s.values.map((v) => percent(v))])),
    );
  }

  function concentration(source) {
    const rows = records(source.nl_concentration);
    const chart = h("div", { class: "chart" });
    const levels = [["Makes", "var(--petrol)"], ["Model families", "var(--diesel)"], ["Commercial names", "var(--hev)"]];
    const series = levels.map(([name, colour]) => ({
      name, colour, values: years.map((y) => rows.find((r) => r.year === y && r.level === name)?.hhi ?? null),
    }));
    queue(() => {
      if (chart.isConnected) {
        lines(chart, years, series, { label: "Concentration by year", format: (v) => count(v) });
      }
    });
    return h("div", { class: "panel" },
      h("h3", {}, "Netherlands: concentration"),
      h("p", { class: "note" },
        "Herfindahl-Hirschman index, 0 to 10,000. Higher means registrations sit with fewer names. All powertrains; the filter does not apply."),
      legend(series.map((s) => ({ label: s.name, colour: s.colour }))),
      chart,
      dataTable(["Level", ...years], series.map((s) => [s.name, ...s.values.map((v) => count(v === null ? null : Math.round(v)))])),
    );
  }

  return update;
}

// Charts are drawn once their panel is in the page and has a width.
const queue = (draw) => queueMicrotask(draw);

function openTable(headers, rows) {
  const table = dataTable(headers, rows, "Counts");
  table.open = true;
  return table;
}

function headline(cube, first, last) {
  const share = (year) => {
    const rows = cube.filter((r) => r.year === year);
    return total(rows.filter((r) => r.powertrain === "BEV"), "registrations") / total(rows, "registrations");
  };
  return `Among Dutch cars still on the register, battery-electric cars are ${percent(share(first))} of those first registered new in ${first} and ${percent(share(last))} of those from ${last}.`;
}

// Eurostat counts registrations as they happened; the register only holds what is left.
function official(europe, first, last) {
  const share = (year) =>
    europe.find((r) => r.geo === "NL" && r.year === year && r.powertrain === "BEV").share;
  return `Official Eurostat registrations give ${percent(share(first))} for ${first} and ${percent(share(last))} for ${last}. The make and family figures below describe the register, not the official market flow.`;
}

// Loads the exported data, switches views and redraws charts when the width changes.
import { hideTip } from "./charts.js";
import { market } from "./market.js";
import { position } from "./position.js";
import { prices } from "./prices.js";
import { h } from "./ui.js";

const VIEWS = { prices, market, position };
const status = document.getElementById("status");
const draw = {};
let data;
let current;
let drawnWidth = 0;

async function load(name) {
  const response = await fetch(`data/${name}.json`);
  if (!response.ok) throw new Error(`data/${name}.json returned ${response.status}`);
  return response.json();
}

function show() {
  const wanted = location.hash.slice(1);
  if (wanted === "content" && current) return;
  current = Object.hasOwn(VIEWS, wanted) ? wanted : "prices";
  hideTip();
  for (const name of Object.keys(VIEWS)) {
    document.getElementById(`view-${name}`).hidden = name !== current;
    const link = document.querySelector(`nav a[data-view="${name}"]`);
    if (name === current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  const section = document.getElementById(`view-${current}`);
  draw[current] ??= VIEWS[current](section, data);
  drawnWidth = section.clientWidth;
  draw[current]();
}

function sources(meta) {
  document.getElementById("sources").replaceChildren(
    ...[
      [`ADEME, Car Labelling (France), data updated ${meta.ademe_data_updated}. Licence Ouverte.`,
        "https://data.ademe.fr/datasets/ademe-car-labelling"],
      [`RDW open data (Netherlands), retrieved ${meta.rdw_retrieved}. CC0.`,
        "https://opendata.rdw.nl/d/m9d7-ebf2"],
      [`SDES, road vehicle registrations (France), 2026-02 edition, retrieved ${meta.sdes_retrieved}. Licence Ouverte.`,
        "https://www.data.gouv.fr/datasets/immatriculations-de-vehicules-routiers"],
      [`Eurostat, road_eqr_carpda, accessed ${meta.eurostat_retrieved}.`,
        "https://doi.org/10.2908/road_eqr_carpda"],
      [`Eurostat, prc_hicp_ainr, accessed ${meta.eurostat_retrieved}.`,
        "https://doi.org/10.2908/prc_hicp_ainr"],
    ].map(([line, url]) => h("li", {}, h("a", { href: url, rel: "noreferrer" }, line))),
  );
}

try {
  const [meta, pricing, marketData, positioning] = await Promise.all(
    ["meta", "pricing", "market", "positioning"].map(load),
  );
  data = { meta, pricing, market: marketData, positioning };
  status.hidden = true;
  sources(meta);
  window.addEventListener("hashchange", show);
  show();
  let timer;
  window.addEventListener("resize", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const section = document.getElementById(`view-${current}`);
      if (section.clientWidth !== drawnWidth) show();
    }, 150);
  });
} catch (error) {
  console.error(error);
  status.hidden = false;
  status.textContent =
    "The data could not be loaded. Serve this folder with a web server (opening the file directly does not work) and reload.";
}

// Interactive map of the venues. They are read from the list of the page, whose address tells
// which one is chosen ("#theatre-sorano"): a touch on a mark only changes the address. Everything
// comes from this site: MapLibre draws the map, PMTiles reads the data of OpenStreetMap
// (toulouse.pmtiles, see basemap.py).
import * as maplibre from "./maplibre-gl.mjs";

const box = document.getElementById("map");
const items = [...document.querySelectorAll("li[data-longitude]")];
const positionOf = (item) => [Number(item.dataset.longitude), Number(item.dataset.latitude)];
const findChosen = () => items.find((item) => item.dataset.slug === location.hash.slice(1));
const toPoints = (shown) => ({
  type: "FeatureCollection",
  features: shown.map((item) => ({
    type: "Feature",
    geometry: { type: "Point", coordinates: positionOf(item) },
    properties: { slug: item.dataset.slug, name: item.dataset.name },
  })),
});
const readVenues = () => toPoints(items.filter((item) => !item.hidden));
// The chosen venue has its own mark and name, on top of the others.
const isNamed = () => ["all",
  ["!", ["has", "point_count"]], ["!=", ["get", "slug"], findChosen()?.dataset.slug ?? ""],
];
const readChosen = () => toPoints([findChosen()].filter(Boolean));

const AREA = [[1.34, 43.52], [1.53, 43.67]]; // same as in basemap.py
const CENTRE = { center: [1.4425, 43.602], zoom: 12.6 };
const NEAREST_ZOOM = 18;
const VENUE_ZOOM = 15;
const FONT = ["Hanken Grotesk"];
const CHOSEN = "#c93a22";

const COLORS = {
  light: {
    ground: "#f4f4f2", park: "#dcebd5", water: "#b9dcef", path: "#e2e2df",
    street: "#ffffff", avenue: "#ffffff", edge: "#dcdcd8", rail: "#cfcfcb",
    name: "#6b6b6b", halo: "#ffffff", mark: "#111111", onMark: "#ffffff",
  },
  dark: {
    ground: "#19191b", park: "#1d2a20", water: "#1d3a4c", path: "#2b2b2e",
    street: "#323236", avenue: "#424247", edge: "#19191b", rail: "#3a3a3e",
    name: "#a0a0a0", halo: "#19191b", mark: "#f3f3f2", onMark: "#0f0f10",
  },
};

// Width of a street in pixels, from the whole city to a single crossing.
const width = (far, near) => ["interpolate", ["exponential", 1.6], ["zoom"], 11, far, 18, near];
const AVENUES = ["highway", "major_road"];

function makeStyle(color) {
  const ground = (id, layer, paint, more = {}) =>
    ({ id, type: "fill", source: "city", "source-layer": layer, paint: { "fill-color": paint }, ...more });
  const line = (id, kinds, paint, size, more = {}) => ({
    id, type: "line", source: "city", "source-layer": "roads",
    filter: ["in", ["get", "kind"], ["literal", kinds]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": paint, "line-width": size }, ...more,
  });
  const name = (id, layer, layout, more = {}) => ({
    id, type: "symbol", source: "city", "source-layer": layer,
    layout: { "text-field": ["get", "name"], "text-font": FONT, "text-size": 12, ...layout },
    paint: { "text-color": color.name, "text-halo-color": color.halo, "text-halo-width": 1.5 }, ...more,
  });
  return {
    version: 8,
    sources: {
      city: {
        type: "vector",
        url: `pmtiles://${new URL("toulouse.pmtiles", import.meta.url)}`,
        attribution: '© <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a>',
      },
      venues: {
        type: "geojson",
        data: readVenues(),
        maxzoom: NEAREST_ZOOM + 1,
        cluster: true,
        clusterRadius: 26,
        clusterMaxZoom: NEAREST_ZOOM, // venues at the same address always share a mark
      },
      chosen: { type: "geojson", data: readChosen() },
    },
    layers: [
      { id: "ground", type: "background", paint: { "background-color": color.ground } },
      ground("parks", "landuse", color.park, {
        filter: ["in", ["get", "kind"], ["literal", [
          "park", "garden", "forest", "wood", "grass", "cemetery", "nature_reserve", "playground", "pitch",
        ]]],
      }),
      ground("water", "water", color.water, { filter: ["==", ["geometry-type"], "Polygon"] }),
      {
        id: "streams", type: "line", source: "city", "source-layer": "water",
        filter: ["==", ["geometry-type"], "LineString"],
        paint: { "line-color": color.water, "line-width": width(1, 8) },
      },
      line("rails", ["rail"], color.rail, width(0.6, 2)),
      line("paths", ["path"], color.path, width(0.2, 4), { minzoom: 14 }),
      line("street-edges", ["minor_road"], color.edge, width(0.4, 20), { minzoom: 13 }),
      line("avenue-edges", AVENUES, color.edge, width(2, 30)),
      line("streets", ["minor_road"], color.street, width(0.2, 17)),
      line("avenues", AVENUES, color.avenue, width(1.2, 27)),
      name("street-names", "roads", { "symbol-placement": "line" }, {
        minzoom: 14, filter: ["!=", ["get", "kind"], "rail"],
      }),
      name("places", "places", { "text-size": 14 }, { maxzoom: 15 }),
      {
        id: "venue-names", type: "symbol", source: "venues", minzoom: 13,
        filter: isNamed(),
        layout: {
          "text-field": ["get", "name"], "text-font": FONT, "text-size": 14, "text-max-width": 9,
          "text-variable-anchor": ["left", "right", "top", "bottom"], "text-radial-offset": 1.1,
          "text-justify": "auto",
        },
        paint: { "text-color": color.mark, "text-halo-color": color.halo, "text-halo-width": 2 },
      },
      {
        id: "marks", type: "circle", source: "venues",
        paint: {
          "circle-color": color.mark, "circle-stroke-color": color.onMark, "circle-stroke-width": 2,
          "circle-radius": ["case", ["has", "point_count"], 14, 8],
        },
      },
      {
        id: "counts", type: "symbol", source: "venues", filter: ["has", "point_count"],
        layout: {
          "text-field": ["get", "point_count"], "text-font": FONT, "text-size": 14,
          "text-allow-overlap": true, "text-padding": 8,
        },
        paint: { "text-color": color.onMark },
      },
      { // hidden behind the marks: their only use is to keep the names away from them
        id: "dots", type: "symbol", source: "venues", filter: ["!", ["has", "point_count"]],
        layout: {
          "text-field": "•", "text-font": FONT, "text-size": 14,
          "text-allow-overlap": true, "text-padding": 5,
        },
        paint: { "text-color": color.mark },
      },
      {
        id: "chosen-mark", type: "circle", source: "chosen",
        paint: {
          "circle-color": CHOSEN, "circle-stroke-color": "#ffffff", "circle-stroke-width": 3,
          "circle-radius": 12,
        },
      },
      {
        id: "chosen-name", type: "symbol", source: "chosen",
        layout: {
          "text-field": ["get", "name"], "text-font": FONT, "text-size": 16, "text-max-width": 12,
          "text-anchor": "bottom", "text-offset": [0, -1.1], "text-allow-overlap": true,
        },
        paint: { "text-color": color.mark, "text-halo-color": color.halo, "text-halo-width": 2.5 },
      },
    ],
  };
}

const darkMode = matchMedia("(prefers-color-scheme: dark)");
const currentStyle = () => {
  const theme = document.documentElement.dataset.theme ?? (darkMode.matches ? "dark" : "light");
  return makeStyle(COLORS[theme]);
};

maplibre.addProtocol("pmtiles", new pmtiles.Protocol().tile);
box.hidden = false;
const map = new maplibre.Map({
  container: box,
  style: currentStyle(),
  ...CENTRE,
  maxBounds: AREA,
  maxZoom: NEAREST_ZOOM,
  dragRotate: false,
  pitchWithRotate: false,
  touchPitch: false,
  attributionControl: { compact: false },
  locale: {
    "Map.Title": "Carte des lieux",
    "NavigationControl.ZoomIn": "Zoomer",
    "NavigationControl.ZoomOut": "Dézoomer",
    "GeolocateControl.FindMyLocation": "Me situer",
    "GeolocateControl.LocationNotAvailable": "Position indisponible",
    "Popup.Close": "Fermer",
  },
});
map.touchZoomRotate.disableRotation();
map.addControl(new maplibre.NavigationControl({ showCompass: false }), "bottom-left");
map.addControl(new maplibre.GeolocateControl({ fitBoundsOptions: { maxZoom: 15 } }), "bottom-left");
darkMode.addEventListener("change", () => map.setStyle(currentStyle()));

// Show the chosen venue, near enough to read the names of the streets.
function showChosen() {
  popup.remove();
  if (map.getSource("chosen")) {
    map.getSource("chosen").setData(readChosen());
    map.setFilter("venue-names", isNamed());
  }
  const item = findChosen();
  if (item) map.easeTo({ center: positionOf(item), zoom: Math.max(map.getZoom(), VENUE_ZOOM) });
}
addEventListener("hashchange", showChosen);
document.addEventListener("venues-filtered", () => map.getSource("venues")?.setData(readVenues()));

// Several venues can have the same address: the visitor chooses one of them.
const popup = new maplibre.Popup({ maxWidth: "280px", offset: 16 });
function askWhich(members) {
  const links = document.createElement("div");
  for (const { properties } of members) {
    const link = document.createElement("a");
    link.href = `#${properties.slug}`;
    link.textContent = properties.name;
    links.append(link);
  }
  popup.setLngLat(members[0].geometry.coordinates).setDOMContent(links).addTo(map);
}

map.on("click", "marks", async ({ features: [mark] }) => {
  const { slug, cluster_id: group } = mark.properties;
  if (group === undefined) {
    location.hash = slug;
    return;
  }
  const venues = map.getSource("venues");
  const zoom = await venues.getClusterExpansionZoom(group);
  if (zoom <= NEAREST_ZOOM) {
    map.easeTo({ center: mark.geometry.coordinates, zoom });
  } else {
    askWhich(await venues.getClusterLeaves(group, items.length, 0));
  }
});
map.on("mouseenter", "marks", () => { map.getCanvas().style.cursor = "pointer"; });
map.on("mouseleave", "marks", () => { map.getCanvas().style.cursor = ""; });
showChosen();

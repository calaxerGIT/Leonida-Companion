/*!
 * Leonida Companion — Midnight Survey map theme v1.0
 * Standalone integration file for Claude / MapLibre GL JS 5.x.
 * Original cartographic treatment; uses Leonida's existing map data.
 *
 * INTEGRATION (app/index.html):
 * 1. Place this file beside index.html.
 * 2. Include <script src="leonida-map-style.js"></script> before the
 *    inline application script that constructs the map.
 * 3. In mp.on('load',()=>{ ... }), add:
 *      LeonidaMapTheme.apply(mp);
 *    This is safe for the current map and does not reload its style.
 *    Alternatively, wrap the original style object passed to the Map
 *    constructor: style: LeonidaMapTheme.decorateStyle({ ... })
 *    to paint the first frame, and call syncBackground() separately.
 *    Use either style integration, not both.
 * 4. If the PWA service worker caches app assets, add this file to the
 *    cache manifest and bump the cache version according to the project.
 * 5. Check iPhone Safari and desktop: pan, pinch, markers, clusters,
 *    search, selection, discovered-state opacity, and offline loading.
 *
 * Do not replace map geometry, sources, road classes, layer ordering,
 * marker images, coordinate data, filters, search, or progress logic.
 * This file is a style module, not a replacement geographic dataset.
 */
(function (root, factory) {
  'use strict';
  var theme = factory();
  if (typeof module === 'object' && module.exports) module.exports = theme;
  else root.LeonidaMapTheme = theme;
}(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var palette = Object.freeze({
    sea: '#102632',
    shallow: '#25434d',
    land: '#37464a',
    park: '#30483d',
    urban: '#4b5354',
    sand: '#80765c',
    paved: '#465459',
    building: '#626e71',
    coastline: '#749094',
    rail: '#a29987',
    roadCasing: '#202b30',
    localRoad: '#8a999a',
    collectorRoad: '#a8b1ae',
    arterialRoad: '#d6dcd4',
    highway: '#f0d8a8',
    cluster: '#193a43',
    clusterBorder: '#a9cec8',
    selection: '#f3d7a2'
  });

  var layers = {
    sea: { 'background-color': palette.sea },
    shallow: { 'fill-color': palette.shallow },
    land: { 'fill-color': palette.land },
    park: { 'fill-color': palette.park },
    urban: { 'fill-color': palette.urban },
    sand: { 'fill-color': palette.sand },
    paved: { 'fill-color': palette.paved },
    bld: {
      'fill-color': palette.building,
      'fill-opacity': ['interpolate', ['linear'], ['zoom'], 3.6, 0, 4.5, 0.72, 7, 0.88]
    },
    coast: {
      'line-color': palette.coastline,
      'line-width': ['interpolate', ['linear'], ['zoom'], 0, 0.5, 5, 1.1, 8, 1.6],
      'line-opacity': 0.75
    },
    rail: {
      'line-color': palette.rail,
      'line-opacity': 0.68
    },
    cluster: {
      'circle-color': palette.cluster,
      'circle-stroke-color': palette.clusterBorder,
      'circle-stroke-width': 1.6
    },
    halo: {
      'circle-color': 'rgba(243,215,162,0.24)',
      'circle-stroke-color': palette.selection,
      'circle-stroke-width': 2.5
    }
  };

  // Preserve the existing road width, zoom visibility and class filters.
  // Four distinct road tones improve hierarchy without changing geometry.
  var roadColors = [
    palette.localRoad, palette.collectorRoad,
    palette.arterialRoad, palette.highway
  ];
  for (var i = 0; i < 4; i += 1) {
    layers['rc' + i] = {
      'line-color': palette.roadCasing,
      'line-opacity': i < 2 ? 0.8 : 1
    };
    layers['rd' + i] = {
      'line-color': roadColors[i]
    };
  }

  function clonePaint(value) {
    return JSON.parse(JSON.stringify(value));
  }

  /**
   * Create an independently styled copy of a MapLibre style object.
   * Sources are retained by reference; no sources or data are changed.
   */
  function decorateStyle(style) {
    if (!style || !Array.isArray(style.layers)) {
      throw new TypeError('LeonidaMapTheme expects a MapLibre style with layers.');
    }
    return Object.assign({}, style, {
      layers: style.layers.map(function (layer) {
        if (!Object.prototype.hasOwnProperty.call(layers, layer.id)) return layer;
        return Object.assign({}, layer, {
          paint: Object.assign({}, layer.paint || {}, clonePaint(layers[layer.id]))
        });
      })
    });
  }

  // Match the existing two map backgrounds without touching the app theme.
  function syncBackground(doc) {
    doc = doc || (typeof document !== 'undefined' ? document : null);
    if (!doc) return;
    ['map', 'ms'].forEach(function (id) {
      var el = doc.getElementById(id);
      if (el) el.style.backgroundColor = palette.sea;
    });
  }

  /**
   * Apply paint overrides to an already loaded MapLibre map.
   * Returns the IDs updated and skipped, with any rejected properties.
   * Does not call setStyle(), addLayer(), setData(), or remove anything.
   */
  function apply(map) {
    if (!map || typeof map.getLayer !== 'function' ||
        typeof map.setPaintProperty !== 'function') {
      throw new TypeError('LeonidaMapTheme.apply requires a loaded MapLibre map.');
    }
    var report = { updated: [], skipped: [], errors: [] };
    Object.keys(layers).forEach(function (id) {
      if (!map.getLayer(id)) {
        report.skipped.push(id);
        return;
      }
      var failed = false;
      Object.keys(layers[id]).forEach(function (prop) {
        try {
          map.setPaintProperty(id, prop, clonePaint(layers[id][prop]));
        } catch (error) {
          failed = true;
          report.errors.push({ layer: id, property: prop, message: String(error) });
        }
      });
      if (!failed) report.updated.push(id);
    });
    syncBackground();
    return report;
  }

  return Object.freeze({
    name: 'Midnight Survey',
    version: '1.0.0',
    palette: palette,
    decorateStyle: decorateStyle,
    apply: apply,
    syncBackground: syncBackground
  });
}));

/* Sabah Grid Atlas: static front end. No backend, no build step, no runtime geocoding.
   Data: data/curated_overlays.json (records, layers) joined by exact osm_ref to data/osm_sabah_grid.geojson. */
(function () {
  'use strict';

  // Basemap configuration. The standard OSM raster tiles are requested only while a person views the map
  // (Leaflet's normal on-demand loading). No prefetching, crawling, offline download, proxy or cache-busting.
  // To use another provider, change this object only; keep its attribution visible.
  var TILES = {
    url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    maxZoom: 18,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
  };

  // Rendered documentation lives on GitHub (Pages would serve raw Markdown). Uses the main branch.
  var DOCS_BASE = 'https://github.com/QuickStickk/sabah-grid-atlas/blob/main/';

  var COLORS = { c275: '#6a2c91', c132: '#0b5cad', c66: '#c25b00', cbuf: '#8a94a3', clab: '#12857a',
                 plant: '#b0391d', sub: '#1b2430' };
  var STATUS_LABEL = { Operational: 'Operational', Under_Construction: 'Under construction', Planned: 'Planned',
                       Proposed: 'Proposed', Historical: 'Historical', Unverified: 'Unverified' };
  var TYPE_LABEL = { power_plant: 'Power plant', substation: 'Substation', transmission_line: 'Transmission line',
                     power_cable: 'Power cable', locality_marker: 'Locality marker', project: 'Project' };
  var SOURCE_LABEL = { S01: 'SE-RAMP 2040 (ECoS, 2023)', S06: 'Borneo Post engineering column (28 Jun 2026)',
                       S18: 'OpenStreetMap extract (Geofabrik, 19 Dec 2026)', S25: 'Sabah Baru News (30 Nov 2026)',
                       S29: 'Sarawak Energy release (24 Jan 2026)', S37: 'Nominatim town lookup (20 Dec 2026)',
                       S44: 'ST electricity statistics (2022), Table 36', S45: 'Ranhill annual report (FY2023)',
                       S46: 'Bernama construction update (29 Nov 2026)' };
  var AREA_LABEL = { inside_sabah: 'Inside Sabah', inside_labuan: 'Labuan', buffer_zone_outside_study_area:
                     'Buffer zone outside Sabah (context only)', crosses_study_area_boundary: 'Crosses the Sabah boundary' };

  var state = { map: null, records: [], byId: {}, layers: {}, highlight: null, selected: null, joinFailures: 0, geoCount: 0 };

  function el(tag, attrs) {
    var n = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      if (k === 'class') n.className = attrs[k]; else if (k === 'text') n.textContent = attrs[k];
      else if (attrs[k] !== null && attrs[k] !== undefined) n.setAttribute(k, attrs[k]);
    });
    for (var i = 2; i < arguments.length; i++) {
      var c = arguments[i]; if (c === null || c === undefined) continue;
      n.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    }
    return n;
  }
  function safeUrl(u) { return /^https:\/\//.test(u || '') ? u : null; }
  function $(id) { return document.getElementById(id); }

  /* ---------- symbols (shared by map markers and legend) ---------- */
  function svgIcon(shape, o) {
    var s = o.size || 16, c = s / 2, sw = o.dashed ? 2 : 2;
    var common = 'fill="' + (o.fill || 'none') + '" stroke="' + o.stroke + '" stroke-width="' + sw + '"' +
                 (o.dashed ? ' stroke-dasharray="3 2"' : '');
    var body;
    if (shape === 'diamond') body = '<polygon points="' + c + ',2 ' + (s - 2) + ',' + c + ' ' + c + ',' + (s - 2) + ' 2,' + c + '" ' + common + '/>';
    else body = '<circle cx="' + c + '" cy="' + c + '" r="' + (c - 2.5) + '" ' + common + '/>';
    return '<svg xmlns="http://www.w3.org/2000/svg" width="' + s + '" height="' + s + '" viewBox="0 0 ' + s + ' ' + s + '">' + body + '</svg>';
  }
  function markerStyle(rec) {
    var l = rec.layer;
    if (rec.type === 'locality_marker') return { shape: 'circle', size: 22, stroke: COLORS.c66, fill: 'rgba(255,255,255,.6)', dashed: true };
    if (rec.type === 'power_plant') {
      var listed = l === 'plants_se_ramp_listed';
      return { shape: 'diamond', size: 18, stroke: COLORS.plant, fill: listed ? COLORS.plant : '#fff' };
    }
    if (l === 'substations_hv') return { shape: 'circle', size: 14, stroke: COLORS.sub, fill: COLORS.sub };
    if (l === 'substations_66kv') return { shape: 'circle', size: 14, stroke: COLORS.c66, fill: '#fff' };
    if (l === 'substations_tag_conflict') return { shape: 'circle', size: 14, stroke: '#b3261e', fill: '#fff' };
    return { shape: 'circle', size: 14, stroke: COLORS.cbuf, fill: '#fff' };
  }
  function lineStyle(rec) {
    var l = rec.layer, base = { lineCap: 'round', lineJoin: 'round' }; // never dashed: OSM geometry is solid
    var map = { lines_275kv: [COLORS.c275, 4, .9], interconnection_sabah_sarawak: [COLORS.c275, 5, 1], lines_132kv: [COLORS.c132, 2.5, .85],
                lines_66kv: [COLORS.c66, 3, .9], context_buffer_lines: [COLORS.cbuf, 2, .8], network_labuan: [COLORS.clab, 3, .9] };
    var m = map[l] || [COLORS.cbuf, 2, .8];
    base.color = m[0]; base.weight = m[1]; base.opacity = m[2];
    return base;
  }

  function lineSwatch(color, w, dashed) {
    return '<svg width="24" height="12" aria-hidden="true"><line x1="2" y1="6" x2="22" y2="6" stroke="' + color + '" stroke-width="' + w +
           '" stroke-linecap="round"' + (dashed ? ' stroke-dasharray="4 4"' : '') + '/></svg>';
  }
  // The map symbol a layer draws with, taken from the same style functions as the map itself.
  function layerSwatch(id) {
    var span = el('span', { class: 'swatch', 'aria-hidden': 'true' });
    var fake = { layer: id, type: id.indexOf('plants') === 0 ? 'power_plant' : id === 'projects_ssml' ? 'locality_marker' : '' };
    if (/lines|network|interconnection/.test(id)) { var s = lineStyle(fake); span.innerHTML = lineSwatch(s.color, s.weight); }
    else { var m = markerStyle(fake); span.innerHTML = svgIcon(m.shape, { size: 16, stroke: m.stroke, fill: m.fill, dashed: m.dashed }); }
    return span;
  }

  /* ---------- data load and join ---------- */
  function getJSON(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(url + ' -> HTTP ' + r.status); return r.json(); });
  }

  function init() {
    Promise.all([getJSON('data/curated_overlays.json'), getJSON('data/osm_sabah_grid.geojson')]).then(function (res) {
      build(res[0], res[1]);
    }).catch(function (e) {
      console.error(e);
      $('status-line').textContent = 'Could not load map data: ' + e.message;
    });
  }

  function build(cur, geo) {
    var byRef = {}, dup = {};
    geo.features.forEach(function (f) {
      var ref = f.properties.osm_ref;
      if (byRef[ref]) dup[ref] = true; else byRef[ref] = f;
    });
    state.geoCount = geo.features.length;
    state.layerDefs = cur.layers;
    state.meta = cur;

    state.map = L.map('map', { zoomControl: true, minZoom: 5 }).setView([5.3, 117], 7);
    L.tileLayer(TILES.url, { maxZoom: TILES.maxZoom, attribution: TILES.attribution }).addTo(state.map);
    var canvas = L.canvas({ padding: 0.5, tolerance: 7 });

    Object.keys(cur.layers).forEach(function (id) {
      state.layers[id] = { id: id, def: cur.layers[id], group: L.layerGroup(), records: [], on: false };
    });

    cur.records.forEach(function (rec) {
      state.records.push(rec); state.byId[rec.id] = rec;
      var L_ = state.layers[rec.layer]; L_.records.push(rec);
      var geom = null;
      if (rec.osm_ref) {
        var f = byRef[rec.osm_ref];
        if (!f || dup[rec.osm_ref]) { state.joinFailures++; console.warn('osm_ref did not resolve to exactly one feature:', rec.osm_ref); return; }
        geom = f.geometry;
      } else if (rec.geometry) geom = rec.geometry; // supplemental point stored in the curated data
      rec._plotted = false;
      if (!geom) return; // null geometry is never plotted
      var lyr;
      if (geom.type === 'Point') {
        var st = markerStyle(rec), sz = st.size;
        lyr = L.marker([geom.coordinates[1], geom.coordinates[0]], {
          icon: L.divIcon({ className: 'mk', html: svgIcon(st.shape, st), iconSize: [sz, sz], iconAnchor: [sz / 2, sz / 2] }),
          keyboard: true, title: rec.name, alt: rec.name, riseOnHover: true
        });
        rec._latlng = lyr.getLatLng();
      } else if (geom.type === 'LineString') {
        var ll = geom.coordinates.map(function (c) { return [c[1], c[0]]; });
        lyr = L.polyline(ll, Object.assign({ renderer: canvas }, lineStyle(rec)));
        rec._bounds = lyr.getBounds();
      } else return;
      lyr.bindTooltip(el('span', { text: rec.name }), { sticky: true }); // element, not string: Leaflet parses strings as HTML
      lyr.on('click', function (e) { if (e.originalEvent) L.DomEvent.stopPropagation(e); select(rec, { fit: false }); });
      L_.group.addLayer(lyr); rec._lyr = lyr; rec._plotted = true;
    });

    // initial layer visibility strictly from default_visible
    var b = null;
    Object.keys(state.layers).forEach(function (id) {
      var l = state.layers[id];
      if (l.def.default_visible) {
        l.on = true; l.group.addTo(state.map);
        l.records.forEach(function (r) {
          if (!r._plotted) return;
          var bb = r._bounds || L.latLngBounds([r._latlng, r._latlng]);
          b = b ? b.extend(bb) : L.latLngBounds(bb.getSouthWest(), bb.getNorthEast());
        });
      }
    });
    if (b) state.map.fitBounds(b.pad(0.04));
    state.map.on('click', function () { clearHighlight(); });

    buildLayerPanel(); buildLegend(); updateStatus();
    setupSearch();
    L.control.scale({ imperial: false }).addTo(state.map);
    window.addEventListener('hashchange', applyHash);
    applyHash();
  }

  /* ---------- layers panel ---------- */
  function buildLayerPanel() {
    var host = $('layer-list'); host.textContent = '';
    var groups = [
      ['Shown by default', function (l) { return l.def.default_visible; }, 'OSM-mapped and historically evidenced; not all verified'],
      ['Off by default: unverified or context', function (l) { return !l.def.default_visible && l.id !== 'projects_ssml'; }, 'enable to inspect'],
      ['Projects (information, off by default)', function (l) { return l.id === 'projects_ssml'; }, 'no route geometry']
    ];
    groups.forEach(function (g) {
      var ls = Object.keys(state.layers).map(function (k) { return state.layers[k]; }).filter(g[1]);
      if (!ls.length) return;
      var box = el('div', { class: 'layer-group' }, el('h3', null, g[0] + ' ', el('span', { class: 'tag', text: '(' + g[2] + ')' })));
      ls.forEach(function (l) {
        var plotted = l.records.filter(function (r) { return r._plotted; }).length;
        var cid = 'chk-' + l.id;
        var cb = el('input', { type: 'checkbox', id: cid, 'data-layer': l.id });
        cb.checked = l.on;
        cb.addEventListener('change', function () { setLayer(l.id, cb.checked); });
        var cnt = l.records.length + ' record' + (l.records.length === 1 ? '' : 's') + (plotted < l.records.length ? ', ' + plotted + ' on map' : '');
        var desc = el('p', { class: 'desc', id: 'desc-' + l.id, text: cnt + '. ' + l.def.description });
        desc.hidden = true;
        var more = el('button', { type: 'button', class: 'more', 'aria-expanded': 'false', 'aria-controls': 'desc-' + l.id,
                                  'aria-label': 'About ' + l.def.label, title: 'About this layer' });
        more.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>';
        more.addEventListener('click', function () { desc.hidden = !desc.hidden; more.setAttribute('aria-expanded', String(!desc.hidden)); });
        var row = el('div', { class: 'layer-row' }, cb, layerSwatch(l.id),
          el('label', { for: cid }, l.def.label + ' ', el('span', { class: 'count', text: String(l.records.length) })), more);
        box.appendChild(row); box.appendChild(desc);
        var info = l.records.filter(function (r) { return !r._plotted; });
        if (info.length) {
          var sub = el('div', { class: 'info-only', id: 'info-' + l.id });
          sub.hidden = !l.on;
          var wrap = el('div', null, el('span', { class: 'desc', text: 'Information only, not plotted:' }));
          info.forEach(function (r) {
            var bt = el('button', { type: 'button', class: 'linkish', text: r.name });
            bt.addEventListener('click', function () { select(r, { fit: false }); });
            wrap.appendChild(bt);
          });
          sub.appendChild(wrap); box.appendChild(sub);
        }
      });
      host.appendChild(box);
    });
  }
  function setLayer(id, on) {
    var l = state.layers[id]; if (!l) return;
    l.on = on;
    if (on) l.group.addTo(state.map); else state.map.removeLayer(l.group);
    var cb = $('chk-' + id); if (cb && cb.checked !== on) cb.checked = on;
    var info = $('info-' + id); if (info) info.hidden = !on;
    if (!on && state.selected && state.selected.layer === id) clearHighlight();
    updateStatus();
  }
  function visibleCount() {
    var n = 0;
    Object.keys(state.layers).forEach(function (k) { var l = state.layers[k]; if (l.on) n += l.records.filter(function (r) { return r._plotted; }).length; });
    return n;
  }
  function updateStatus() {
    var total = state.records.length, def = state.records.filter(function (r) { return r.default_visible; }).length;
    $('status-line').textContent = visibleCount() + ' records plotted \u00b7 ' + def + ' on by default \u00b7 ' + total + ' in total' +
      (state.joinFailures ? '. WARNING: ' + state.joinFailures + ' records failed to join.' : '');
  }

  /* ---------- legend ---------- */
  function buildLegend() {
    var host = $('legend-body'); host.textContent = '';
    $('legend-caution').textContent = 'Most features here are mapped by OpenStreetMap contributors and are not confirmed by SESB, ECoS or any utility source. A feature on the map is not proof that it exists, is energised, or is owned by SESB. The Lahad Datu BESS (operational, TNB) has no map point because no defensible location was found. 290 features were extracted from OpenStreetMap; 84 have no record here.';
    function item(svg, text) { var d = el('div', { class: 'item' }); d.innerHTML = svg; d.appendChild(el('span', { text: text })); host.appendChild(d); }
    function line(color, w, text) { item('<svg width="26" height="10"><line x1="1" y1="5" x2="25" y2="5" stroke="' + color + '" stroke-width="' + w + '" stroke-linecap="round"/></svg>', text); }
    host.appendChild(el('p', null, el('strong', { text: 'OSM-mapped geometry (solid)' })));
    line(COLORS.c275, 4, '275 kV line (OSM tag; Lawas-Mengalong tie is thicker)');
    line(COLORS.c132, 2.5, '132 kV line (OSM tag)');
    line(COLORS.c66, 3, '66 kV line, off by default (OSM tag, unverified)');
    line(COLORS.cbuf, 2, 'Buffer-zone context line, off by default');
    line(COLORS.clab, 3, 'Labuan line, off by default');
    item(svgIcon('diamond', { size: 18, stroke: COLORS.plant, fill: COLORS.plant }), 'Plant listed as existing in SE-RAMP 2040 (2021/22 data)');
    item(svgIcon('diamond', { size: 18, stroke: COLORS.plant, fill: '#fff' }), 'Optional plant (Powertron historical match or OSM-only solar site)');
    item(svgIcon('circle', { size: 14, stroke: COLORS.sub, fill: COLORS.sub }), 'Substation tagged 132/275 kV in OSM (role unverified)');
    item(svgIcon('circle', { size: 14, stroke: COLORS.c66, fill: '#fff' }), 'Substation tagged 66 kV (off by default)');
    item(svgIcon('circle', { size: 14, stroke: COLORS.cbuf, fill: '#fff' }), 'Named PPU substation (off by default)');
    item(svgIcon('circle', { size: 14, stroke: '#b3261e', fill: '#fff' }), 'Substation with conflicting OSM tags (off by default)');
    host.appendChild(el('p', null, el('strong', { text: 'Approximate marker (dashed)' })));
    item(svgIcon('circle', { size: 22, stroke: COLORS.c66, fill: 'rgba(255,255,255,.6)', dashed: true }), 'Tawau town-centre locality marker (Projects layer). Not a substation.');
    host.appendChild(el('p', null, el('strong', { text: 'Project information' })));
    host.appendChild(el('p', { text: 'SSML Phase 1A and 1B are listed as text in the Projects layer. No route, connector or Upper Padas marker is drawn because none could be located defensibly.' }));
  }

  /* ---------- selection, highlight ---------- */
  function clearHighlight() {
    if (state.highlight) { state.map.removeLayer(state.highlight); state.highlight = null; }
  }
  // select(): user action. Records the choice in the URL (#feature=<id>) so Back/Forward and links work;
  // applyHash() then performs the display via show().
  function select(rec, opts) {
    state.returnFocus = document.activeElement.closest('#search-results') ? $('search-input') : document.activeElement;
    state.nextFit = !(opts && opts.fit === false);
    var h = '#feature=' + encodeURIComponent(rec.id);
    if (location.hash === h) { var f = state.nextFit; state.nextFit = undefined; show(rec, { fit: f }); }
    else location.hash = h;
  }
  function notice(msg) { var n = $('link-notice'); n.textContent = msg || ''; n.hidden = !msg; }
  function applyHash() {
    var id = new URLSearchParams(location.hash.replace(/^#/, '')).get('feature');
    if (id === null) { notice(''); if (state.selected) closeDrawer(true); return; }
    if (!Object.prototype.hasOwnProperty.call(state.byId, id)) {
      state.nextFit = undefined;
      if (state.selected || !$('drawer').hidden) closeDrawer(true); // never leave the previous feature's details or highlight showing
      notice('Feature link "' + id.slice(0, 60) + '" was not recognised, so the previous selection was cleared. Your layer choices are unchanged.');
      return;
    }
    notice('');
    var fit = state.nextFit === undefined ? true : state.nextFit; state.nextFit = undefined;
    state.showTab('map');
    show(state.byId[id], { fit: fit });
  }
  function show(rec, opts) {
    opts = opts || {};
    var l = state.layers[rec.layer];
    if (!l.on) setLayer(rec.layer, true);
    clearHighlight(); state.selected = rec;
    if (rec._plotted) {
      if (rec._lyr instanceof L.Marker) {
        state.highlight = L.marker(rec._latlng, { interactive: false, keyboard: false, icon: L.divIcon({ className: 'mk', html: '<div class="hl-ring" style="width:34px;height:34px"></div>', iconSize: [34, 34], iconAnchor: [17, 17] }) }).addTo(state.map);
      } else {
        state.highlight = L.polyline(rec._lyr.getLatLngs(), { color: '#f2b705', weight: 9, opacity: .75, interactive: false, renderer: L.svg() }).addTo(state.map);
      }
    }
    showDetails(rec);
    setSidebar(false);
    $('drawer-close').focus({ preventScroll: true });
    fitSelection(opts.fit !== false);
  }

  // Reserve the actual space covered by the drawer and mobile panel button.
  function fitSelection(zoom) {
    var r = state.selected, map = state.map;
    if (!r || !r._plotted || $('view-map').hidden || !state.highlight) return;
    map.invalidateSize({ pan: false });
    var rect = $('drawer').getBoundingClientRect();
    var top = mobile.matches ? $('panel-toggle').offsetHeight + 16 : 0;
    var pad = {
      paddingTopLeft: [22, top + 22],
      paddingBottomRight: [22 + (mobile.matches ? 0 : rect.width), 22 + (mobile.matches ? rect.height : 0)],
      animate: false
    };
    if (r._latlng) {
      pad.maxZoom = zoom ? Math.max(map.getZoom(), 11) : map.getZoom();
      map.fitBounds(L.latLngBounds(r._latlng, r._latlng), pad);
    } else {
      pad.maxZoom = zoom ? 12 : map.getZoom();
      map.fitBounds(r._bounds, pad);
    }
  }

  /* ---------- feature details ---------- */
  function row(dl, k, v) { if (v === null || v === undefined || v === '') return; dl.appendChild(el('dt', { text: k })); dl.appendChild(typeof v === 'string' ? el('dd', { text: v }) : el('dd', null, v)); }
  function section(host, title) { host.appendChild(el('h3', { text: title })); var dl = el('dl'); host.appendChild(dl); return dl; }
  function provenance(rec) {
    if (rec.data_source === 'OSM_Geometry') return 'OSM-mapped geometry, drawn solid (contributor-mapped, not surveyed)';
    if (rec.data_source === 'Approximate') return 'Approximate marker, drawn as a dashed ring';
    if (rec.data_source === 'Schematic_Connector') return 'Schematic connector (visual only, not a route alignment)';
    if (rec.data_source === 'Schematic_Reported') return 'Reported project information, no map geometry';
    return rec.data_source;
  }
  function asOf(v, what) {
    if (v === null || v === undefined) return what;
    if (/^\d{4}\/\d{4}$/.test(v)) return v + ' (year-level evidence only)';
    return v;
  }
  function showDetails(rec) {
    var host = $('drawer-body'); host.textContent = '';
    host.appendChild(el('h2', null, layerSwatch(rec.layer), rec.name));
    var lay = state.layers[rec.layer].def.label;
    host.appendChild(el('p', { class: 'sub', text: (TYPE_LABEL[rec.type] || rec.type) + ' \u00b7 Layer: ' + lay }));
    if (!rec._plotted) host.appendChild(el('div', { class: 'notice', text: 'Information only. This record has no map geometry and is not plotted.' }));
    else if (rec.status === 'Unverified' && rec.data_source === 'OSM_Geometry')
      host.appendChild(el('div', { class: 'notice', text: 'Mapped by OpenStreetMap contributors. No utility or regulator source confirms this feature\u2019s current status, ownership or role.' }));
    if (rec.type === 'locality_marker') host.appendChild(el('div', { class: 'notice', text: 'A town-centre locality marker from a geocoder result. It is not a substation, not a confirmed transmission endpoint, and the exact terminal site is unknown.' }));

    var d = section(host, 'Status (operational or project)');
    row(d, rec.type === 'locality_marker' ? 'Phase 1B status' : 'Status', el('span', { class: 'chip ' + rec.status, text: STATUS_LABEL[rec.status] || rec.status }));
    row(d, rec.type === 'power_plant' && rec.status_as_of ? 'Historical evidence' : 'Status evidence date', asOf(rec.status_as_of, 'No status evidence'));
    row(d, 'Basis', rec.status_basis);
    if (rec.capacity) {
      var c = rec.capacity;
      d = section(host, 'Historical capacity (' + c.year + ', ' + c.source_id + ')');
      row(d, 'Installed', c.installed_mw + ' MW of equipment capacity');
      row(d, 'Dependable', c.dependable_mw + ' MW counted on for supply');
      row(d, 'Actual output', 'Unknown. These ratings do not measure electricity being delivered now.');
    }

    d = section(host, 'Geometry provenance');
    row(d, 'Provenance', provenance(rec));
    row(d, 'Geometry date', rec.geometry_as_of ? rec.geometry_as_of + (rec.osm_ref ? ' (OSM extract date)' : '') : 'No geometry');
    row(d, 'Coordinate accuracy', rec.coordinate_accuracy_m === null ? 'Not measured' : rec.coordinate_accuracy_m + ' m');
    row(d, 'Coordinate note', rec.coordinate_note);

    d = section(host, 'Evidence confidence');
    row(d, 'Confidence', el('span', { class: 'chip neutral', text: rec.evidence_confidence }));
    row(d, 'Meaning', rec.type === 'power_plant' && rec.status_as_of ?
      'Confidence in the historical name match. Current operation and coordinates are separate questions.' :
      'How well the sources support the status claim above. It is not a measure of coordinate accuracy.');

    d = section(host, 'Asset details');
    if (rec.voltage_kv && rec.voltage_kv.length) row(d, 'Voltage (OSM tag)', rec.voltage_kv.slice().sort(function (a, b) { return b - a; }).join(' / ') + ' kV');
    row(d, 'Location class', AREA_LABEL[rec.area_location]);
    row(d, 'OSM object', rec.osm_ref ? el('a', { href: 'https://www.openstreetmap.org/' + rec.osm_ref, target: '_blank', rel: 'noopener', text: rec.osm_ref }) : null);
    if (rec.osm_tags) row(d, 'OSM tags', Object.keys(rec.osm_tags).map(function (k) { return k + '=' + rec.osm_tags[k]; }).join('; '));
    if (rec.note) { host.appendChild(el('h3', { text: 'Notes' })); host.appendChild(el('p', { class: 'note', text: rec.note })); }

    host.appendChild(el('h3', { text: 'Sources' }));
    var ul = el('ul', { class: 'src' });
    rec.source_ids.forEach(function (s) { ul.appendChild(el('li', { text: s + (SOURCE_LABEL[s] ? ': ' + SOURCE_LABEL[s] : '') })); });
    host.appendChild(ul);
    var u = safeUrl(rec.source_url);
    var p = el('p', { class: 'note' });
    if (u) { p.appendChild(el('a', { href: u, target: '_blank', rel: 'noopener', text: 'Open cited source' })); p.appendChild(document.createTextNode(' \u00b7 ')); }
    p.appendChild(el('a', { href: DOCS_BASE + 'docs/SOURCES.md', target: '_blank', rel: 'noopener', text: 'Source register' }));
    p.appendChild(document.createTextNode(' \u00b7 '));
    p.appendChild(el('a', { href: '#feature=' + encodeURIComponent(rec.id), text: 'Link to this feature' }));
    host.appendChild(p);
    $('drawer').hidden = false; $('drawer').scrollTop = 0;
  }
  function closeDrawer(fromHash) {
    var restore = $('drawer').contains(document.activeElement);
    $('drawer').hidden = true; clearHighlight(); state.selected = null;
    if (restore) {
      var target = state.returnFocus;
      if (!target || !target.offsetWidth || target.closest('[inert]') || target === document.body)
        target = mobile.matches ? $('panel-toggle') : $('search-input');
      target.focus();
    }
    state.returnFocus = null;
    if (fromHash !== true && /(^#|&)feature=/.test(location.hash)) history.pushState(null, '', location.pathname + location.search);
  }

  /* ---------- search ---------- */
  function setupSearch() {
    var inp = $('search-input'), out = $('search-results');
    function run() {
      var q = inp.value.trim().toLowerCase();
      out.textContent = '';
      if (q.length < 2) { out.hidden = true; return; }
      var hits = state.records.filter(function (r) {
        return (r.name + ' ' + r.osm_ref + ' ' + r.id + ' ' + TYPE_LABEL[r.type]).toLowerCase().indexOf(q) >= 0;
      }).sort(function (a, b) {
        var as = a.name.toLowerCase().indexOf(q) === 0 ? 0 : 1, bs = b.name.toLowerCase().indexOf(q) === 0 ? 0 : 1;
        return as - bs || (b.default_visible - a.default_visible) || a.name.localeCompare(b.name);
      });
      out.hidden = false;
      if (!hits.length) { out.appendChild(el('li', null, el('span', { class: 'status-line', text: 'No match' }))); return; }
      hits.slice(0, 15).forEach(function (r) {
        var off = !state.layers[r.layer].on ? ' \u00b7 layer off' : '', np = r._plotted ? '' : ' \u00b7 info only';
        var b = el('button', { type: 'button', role: 'option' }, r.name, el('small', { text: (TYPE_LABEL[r.type]) + ' \u00b7 ' + (STATUS_LABEL[r.status]) + off + np }));
        b.addEventListener('click', function () { select(r, { fit: true }); out.hidden = true; });
        out.appendChild(el('li', null, b));
      });
      if (hits.length > 15) out.appendChild(el('li', null, el('span', { class: 'status-line', text: hits.length + ' matches; showing 15. Refine the search.' })));
    }
    inp.addEventListener('input', run);
    inp.addEventListener('keydown', function (e) { if (e.key === 'Escape' && inp.value) { e.stopPropagation(); inp.value = ''; run(); } });
  }

  /* ---------- chrome: tabs, sidebar ---------- */
  var mobile = window.matchMedia('(max-width:800px)');
  function setSidebar(open) {
    var panel = $('sidebar');
    panel.classList.toggle('open', open);
    panel.inert = mobile.matches && !open;
    $('panel-toggle').setAttribute('aria-expanded', String(open));
    if (open) $('search-input').focus({ preventScroll: true });
  }
  function dismissPanel() {
    setSidebar(false);
    $('panel-toggle').focus();
  }
  function setupChrome() {
    $('panel-toggle').addEventListener('click', function () {
      setSidebar(true);
    });
    setSidebar(false);
    $('panel-close').addEventListener('click', dismissPanel);
    mobile.addEventListener('change', function () {
      var inside = $('sidebar').contains(document.activeElement);
      setSidebar(false);
      if (inside && mobile.matches) $('panel-toggle').focus();
    });
    window.addEventListener('resize', function () {
      requestAnimationFrame(function () { fitSelection(false); });
    });
    $('view-map').addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      if ($('sidebar').classList.contains('open')) dismissPanel();
      else if (!$('drawer').hidden) closeDrawer();
    });
    $('drawer-close').addEventListener('click', function () { closeDrawer(); });
    var order = ['map', 'explainer'];
    function tab(which, focus) {
      order.forEach(function (k) {
        var on = k === which, t = $('tab-' + k);
        t.classList.toggle('active', on); t.setAttribute('aria-selected', String(on)); t.tabIndex = on ? 0 : -1;
        $('view-' + k).classList.toggle('active', on); $('view-' + k).hidden = !on;
      });
      if (focus) $('tab-' + which).focus();
      if (which === 'map' && state.map) setTimeout(function () { state.map.invalidateSize(); fitSelection(false); }, 50);
    }
    state.showTab = tab;
    order.forEach(function (k, i) {
      var t = $('tab-' + k);
      t.addEventListener('click', function () { tab(k); });
      t.addEventListener('keydown', function (e) {
        var j = null;
        if (e.key === 'ArrowRight') j = (i + 1) % order.length;
        else if (e.key === 'ArrowLeft') j = (i - 1 + order.length) % order.length;
        else if (e.key === 'Home') j = 0;
        else if (e.key === 'End') j = order.length - 1;
        if (j === null) return;
        e.preventDefault(); tab(order[j], true);
      });
    });
  }

  /* ---------- Source-to-Socket explainer (schematic; content from docs/05-source-to-socket.md) ---------- */
  var BANDS = [
    { id: 'gen', cls: '', title: 'A. Generation and grid connection', note: null, stages: [
      { n: '1', t: 'Generation', v: 'terminal voltage not sourced', st: 'Plants listed in SE-RAMP 2040 (2021 data)',
        doc: 'Gas CCGTs (Sepangar Bay 100 MW, Kimanis 285 MW, SPR 100 MW, Ranhill Powertron I and II at 190 MW each per SE-RAMP labels), Tenom Pangi hydro and East-Coast diesel, as listed in SE-RAMP 2040 (S01, 2021 data).',
        no: 'Generator terminal voltage and current dependable MW. The mapped boundaries are unverified. ST and Ranhill identify Powertron I at Teluk Salut and II at Rugading by name (S44, S45).' },
      { n: '2', t: 'Step-up and grid connection', v: '132 kV or 275 kV', st: 'OSM tag only',
        doc: 'OSM maps 132 kV substation yards beside several plants. That is all the atlas can say.',
        no: 'Which yard connects at 132 kV or 275 kV, and its configuration. These OSM yards are individually unverified.' } ] },
    { id: 'tx', cls: 'transmission', title: 'B. Transmission (66 kV and above, per the ECoS Sabah Distribution Code)',
      note: 'The 66 kV figure is a regulatory threshold: the Distribution Code defines SESB\u2019s Transmission System as 66 kV and above and the Distribution System as below 66 kV (s1.2.1 and s1.2.2, S20). It is separate from the 132/275 kV backbone that SE-RAMP calls the main grid. No 66 kV asset in Sabah is confirmed by a utility source; the 66 kV items on the map are OSM tags only, and another distributor may operate at 132 kV and below, so voltage alone does not show ownership or role.',
      stages: [
      { n: '3', t: '275 kV backbone', v: '275 kV', st: 'Documented structure; individual OSM lines unverified',
        doc: 'SE-RAMP describes one 275 kV corridor between coasts, Kolopis-Segaliud (2023, C17). Outage reporting identifies two circuits sharing it (C18). The Lawas-Mengalong 275 kV tie with Sarawak began power exchange on 13 Dec 2025 (Sarawak Energy, 24 Jan 2026).',
        no: 'Total length and the circuit routes. The Lawas-Mengalong length is disputed between sources (31 km vs 34 km).' },
      { n: '3a', t: 'Future 275 kV: Sabah Southern Madani Link (SSML)', v: '275 kV', st: 'Under construction (Phase 1A) / Planned (Phase 1B)',
        doc: 'Phase 1A (Mengalong to Upper Padas, about 60 km): project and loan commencement reported for Sept 2025, target Sept 2028. Bernama reported construction over 30% complete on 29 Nov 2026 (S46). Phase 1B (Upper Padas to Tawau, about 270 km): funding pending as reported 30 Nov 2026 (remarks by a political figure).',
        no: 'The exact start of physical installation, any route or waypoint, and the Phase 1B end (one June 2026 report names PMU Kalumpang, a Nov 2026 report names Tawau). No alignment is shown on the map.' },
      { n: '4', t: 'Regional transmission and main intake substations (PMU)', v: '132 kV (66 kV and above is transmission), stepping to 33 kV or 11 kV', st: 'Names documented; per-site role unverified',
        doc: 'SE-RAMP assigns PMUs (Pencawang Masuk Utama, main intake) to major towns and the 132 kV network.',
        no: 'PMU voltages, transformers and ratings. OSM sites named PMU are labelled as such but their role is not confirmed.' } ] },
    { id: 'dist', cls: 'distribution', title: 'C. Distribution (below 66 kV)', note: null, stages: [
      { n: '5', t: '33 kV distribution and PPU', v: '33 kV to 11 kV', st: 'Names documented; capacity unverified',
        doc: 'PPU means Pencawang Pembahagian Utama (main distribution substation). The 33 to 11 kV step is an example. The glossary gives no fixed ratio.', no: 'Capacity and feeders.' },
      { n: '6', t: '11 kV feeders', v: '11 kV', st: 'Improvement programme reported',
        doc: 'SE-RAMP describes a programme to replace bare overhead conductor with aerial bundled cable and to build rings.',
        no: 'Network lengths. The atlas does not map 11 kV feeders.' },
      { n: '7', t: 'Distribution transformer', v: '11 kV to 400/230 V', st: 'Inferred',
        doc: 'Local \u201cPencawang\u201d sites exist in OSM but are not mapped here.', no: 'Ratio, rating, and whether pole-mount or pad-mount.' } ] },
    { id: 'cust', cls: 'customer', title: 'D. Customer supply', note: null, stages: [
      { n: '8', t: 'Low-voltage supply', v: '230 V single-phase / 400 V three-phase', st: 'Regulatory standard',
        doc: 'Nominal 230 V single-phase and 400 V three-phase, with variation of +10% / -6% and 50 Hz \u00b11% (ECoS Sabah Distribution Code s5.4.3-5.4.4; ST guidance). ECoS lists 240/415 V through 31 Dec 2007 and 230/400 V from 1 Jan 2008. Equipment may still be marked 240 V or 415 V (S49, items 1 and 2).',
        no: 'The voltage measured at any particular home.' },
      { n: '9', t: 'Meter and household distribution board', v: '230 V / 400 V', st: 'Partly documented',
        doc: 'SE-RAMP mentions smart or remote meters for selected customers.', no: 'Distribution-board specification and RCCB rules (need ST/ECoS guidelines).' } ] }
  ];
  // Line colour per stage follows the map key; levels below 66 kV are not mapped, so they stay neutral.
  var STAGE_COLOR = { '1': COLORS.plant, '2': COLORS.c132, '3': COLORS.c275, '3a': COLORS.c275, '4': COLORS.c132,
                      '5': COLORS.cbuf, '6': COLORS.cbuf, '7': COLORS.cbuf, '8': COLORS.sub, '9': COLORS.sub };
  function buildExplainer() {
    var host = $('explainer');
    host.appendChild(el('h2', { text: 'Source to Socket: how power reaches a Sabah home' }));
    host.appendChild(el('div', { class: 'schematic-banner', text: 'This is a schematic of the typical chain, not a surveyed electrical route and not to scale. It shows documented system structure; it does not claim that any particular mapped plant or substation sits at any stage.' }));
    host.appendChild(el('p', { text: 'Select a stage to see what the sources document and what is not verified.' }));
    BANDS.forEach(function (b) {
      var box = el('section', { class: 'band' }, el('h3', { text: b.title }));
      if (b.note) box.appendChild(el('p', { class: 'thr', text: b.note }));
      b.stages.forEach(function (s) {
        var detail = el('div', { class: 'detail', id: 'stage-' + s.n },
          el('h4', { text: 'Documented' }), el('p', { text: s.doc }),
          el('h4', { text: 'Not verified' }), el('p', { text: s.no }));
        detail.hidden = true;
        var btn = el('button', { type: 'button', class: 'stage-head', 'aria-expanded': 'false', 'aria-controls': 'stage-' + s.n },
          el('span', { class: 't' }, el('span', { text: s.n + '. ' + s.t }), el('span', { class: 'v', text: s.v })),
          el('span', { class: 'st', text: s.st }));
        btn.addEventListener('click', function () {
          detail.hidden = !detail.hidden; btn.setAttribute('aria-expanded', String(!detail.hidden));
        });
        var stage = el('div', { class: 'stage' }, btn, detail);
        stage.style.setProperty('--line-color', STAGE_COLOR[s.n]);
        if (s.n === '3a') stage.classList.add('future');
        box.appendChild(stage);
      });
      host.appendChild(box);
    });
    host.appendChild(el('h3', { text: 'What can a megawatt tell us?' }));
    host.appendChild(el('p', { text: 'Kubota had 64 MW installed in 2022. The regulator counted 45 MW as dependable for supply (S44). Neither figure tells us what it generated at noon today.' }));
    host.appendChild(el('p', { text: 'A battery energy storage system (BESS) has a power rating in MW and stores energy in MWh. Lahad Datu has operated since August 2025 (S28). At 100 MW, its 400 MWh gives four hours in an ideal calculation. Actual duration depends on charge, losses and power drawn.' }));
    host.appendChild(el('h3', { text: 'Two projects to watch' }));
    host.appendChild(el('p', { text: 'Planned storage · ECoS sought 100 MW and 200 MWh each at Segaliud and Kalumpang (S47). That gives two hours each at rated power. A tender alone does not confirm an award or construction.' }));
    host.appendChild(el('p', { text: 'Under construction · RAM reported 86.6% progress at the separate 100 MW Kimanis Power Dua gas project at end October 2026 (S48). Its December target does not confirm a commercial start. The 285 MW Kimanis plant above is a different entry.' }));
    host.appendChild(el('h3', { text: 'Why the grid works this way' }));
    var ul = el('ul', { class: 'teach' });
    [ 'Why many voltage levels: higher voltage means lower current for the same power, so less I\u00b2R heat loss. This is physics, not a Sabah-specific claim.',
      'Two circuits on one corridor can both fail from one cause. Both Kolopis-Segaliud circuits were lost in Sept 2025 (The Star reports a landslide in Penampang brought down the tower; this is a news description, not a confirmed SESB finding). A separate event in Nov 2026 severed two circuits at tower T313 beside Sungai Liwagu in Ranau (SESB attributes it to erosion in heavy rain).',
      'The household end: 230 V is line-to-neutral; 400 V is between phases in a three-phase supply (400/\u221a3 \u2248 231 V per phase, a calculation).'
    ].forEach(function (t) { ul.appendChild(el('li', { text: t })); });
    host.appendChild(ul);
    host.appendChild(el('p', { class: 'tags' },
      el('a', { href: DOCS_BASE + 'docs/05-source-to-socket.md' }, 'Read the household journey'), ' · ',
      el('a', { href: DOCS_BASE + 'docs/SOURCES.md' }, 'Look up the source IDs')));
  }

  setupChrome();
  buildExplainer();
  init();
})();

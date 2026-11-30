/* Aether workspace: screens built from the product's own API description (lists, records, create forms, actions,
   CSV import). Every number shown comes from the product's live API. Config: GET /aether/workspace-config. */
(function () {
  'use strict';
  var CFG = {}, SPEC = {}, OPS = [], GROUPS = {}, ORDER = [], CACHE = {};
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var main = $('#main');
  var HIDE = [/^\/(health|healthz|readyz|ready|livez|metrics|docs|redoc|openapi)/, /\/(health|healthz|readyz)$/];

  function esc(v) { return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function el(tag, attrs, html) { var e = document.createElement(tag); for (var k in (attrs || {})) e.setAttribute(k, attrs[k]); if (html != null) e.innerHTML = html; return e; }
  function title(s) { s = String(s || '').replace(/[_-]+/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').trim(); return s.charAt(0).toUpperCase() + s.slice(1); }
  function label(op) { var L = CFG.labels || {}; return L[op.id] || L[op.method + ' ' + op.path] || op.summary || title(op.id); }

  function api(method, path, body, headers) {
    var h = Object.assign({ 'Accept': 'application/json' }, headers || {});
    var opt = { method: method, headers: h, credentials: 'same-origin' };
    if (body !== undefined) {
      if (body instanceof FormData) opt.body = body; else { h['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
    }
    return fetch((CFG.api || '') + path, opt).then(function (r) {
      return r.text().then(function (t) {
        var j; try { j = t ? JSON.parse(t) : null; } catch (e) { j = t; }
        if (!r.ok) { var e = new Error(errText(j, r.status)); e.status = r.status; e.body = j; throw e; }
        return j;
      });
    });
  }
  function errText(j, st) {
    if (j && j.detail) {
      if (Array.isArray(j.detail)) return j.detail.map(function (d) { return (d.loc ? d.loc.filter(function (x) { return x !== 'body'; }).join('.') + ': ' : '') + (d.msg || JSON.stringify(d)); }).join('\n');
      return typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail);
    }
    if (j && (j.error || j.message)) return (j.error || '') + (j.message ? ' ' + j.message : '');
    return 'Request failed (HTTP ' + st + ')' + (typeof j === 'string' && j ? ': ' + j.slice(0, 300) : '');
  }

  // ------------------------------------------------------------------ schema helpers
  function deref(s, depth) {
    depth = depth || 0;
    if (!s || depth > 12) return s || {};
    if (s.$ref) { var p = s.$ref.replace(/^#\//, '').split('/'), o = SPEC; p.forEach(function (k) { o = o && o[k]; }); return deref(Object.assign({}, o, { title: s.title || (o && o.title) }), depth + 1); }
    if (s.allOf) { var m = { properties: {}, required: [] }; s.allOf.forEach(function (x) { x = deref(x, depth + 1); Object.assign(m.properties, x.properties || {}); m.required = m.required.concat(x.required || []); if (x.type) m.type = x.type; if (x.enum) m.enum = x.enum; if (x.format) m.format = x.format; }); m.description = s.description; m['default'] = s['default']; return m; }
    var alt = s.anyOf || s.oneOf;
    if (alt) { var nn = alt.filter(function (x) { return x.type !== 'null'; }); var pick = deref(nn[0] || alt[0], depth + 1); return Object.assign({}, pick, { nullable: nn.length < alt.length, 'default': s['default'] !== undefined ? s['default'] : pick['default'], title: s.title || pick.title, description: s.description || pick.description }); }
    return s;
  }
  function bodySchema(op) {
    var rb = op.raw.requestBody; if (!rb) return null; rb = deref(rb);
    var c = rb.content || {};
    if (c['application/json']) return { kind: 'json', schema: deref(c['application/json'].schema) };
    if (c['multipart/form-data']) return { kind: 'form', schema: deref(c['multipart/form-data'].schema) };
    var k = Object.keys(c)[0]; return k ? { kind: 'raw', ctype: k, schema: deref(c[k].schema) } : null;
  }
  function respSchema(op) {
    var r = op.raw.responses || {}; var k = Object.keys(r).filter(function (x) { return /^2/.test(x); })[0]; if (!k) return null;
    var c = (deref(r[k]).content || {})['application/json']; return c ? deref(c.schema) : null;
  }
  function skeleton(s, d) {
    s = deref(s); d = d || 0; if (d > 5) return null;
    if (s['default'] !== undefined) return s['default'];
    if (s.example !== undefined) return s.example;
    if (s.enum) return s.enum[0];
    var t = s.type;
    if (t === 'object' || s.properties) { var o = {}; Object.keys(s.properties || {}).forEach(function (k) { o[k] = skeleton(s.properties[k], d + 1); }); return o; }
    if (t === 'array') return [skeleton(s.items || {}, d + 1)];
    if (t === 'integer' || t === 'number') return 0;
    if (t === 'boolean') return false;
    return '';
  }

  // ------------------------------------------------------------------ operations
  function load() {
    return fetch('/aether/workspace-config', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (c) {
      CFG = c || {};
      document.title = CFG.name || 'Workspace';
      $('#brand').textContent = CFG.name || '';
      return fetch((CFG.api || '') + (CFG.openapi || '/openapi.json'), { credentials: 'same-origin' });
    }).then(function (r) { if (!r.ok) throw new Error('The product service is not answering (HTTP ' + r.status + ').'); return r.json(); }).then(function (s) {
      SPEC = s; index();
    });
  }
  function groupKey(path, op) {
    if (CFG.groupBy === 'tag' && op.tags && op.tags[0]) return op.tags[0];
    var segs = path.split('/').filter(function (x) { return x && x.charAt(0) !== '{'; });
    var skip = CFG.skipSegments || ['api', 'v1', 'v2', 'v3'];
    while (segs.length > 1 && skip.indexOf(segs[0]) >= 0) segs.shift();
    var depth = CFG.groupDepth || 1;
    return segs.slice(0, depth).join('/') || 'general';
  }
  function index() {
    var hide = HIDE.concat((CFG.hide || []).map(function (x) { return new RegExp(x); }));
    Object.keys(SPEC.paths || {}).forEach(function (path) {
      if (hide.some(function (r) { return r.test(path); })) return;
      var item = SPEC.paths[path];
      ['get', 'post', 'put', 'patch', 'delete'].forEach(function (m) {
        var raw = item[m]; if (!raw) return;
        var params = (item.parameters || []).concat(raw.parameters || []).map(deref);
        var id = raw.operationId || (m + path.replace(/[^a-z0-9]+/gi, '_'));
        var op = { id: id, method: m.toUpperCase(), path: path, raw: raw, summary: raw.summary, params: params, tags: raw.tags,
          pathParams: params.filter(function (p) { return p.in === 'path'; }), query: params.filter(function (p) { return p.in === 'query'; }) };
        if ((CFG.hideOps || []).indexOf(id) >= 0) return;
        op.group = (CFG.groupOf || {})[id] || groupKey(path, op);
        OPS.push(op);
        if (!GROUPS[op.group]) { GROUPS[op.group] = []; ORDER.push(op.group); }
        GROUPS[op.group].push(op);
      });
    });
    if (CFG.order) ORDER.sort(function (a, b) { var ia = CFG.order.indexOf(a), ib = CFG.order.indexOf(b); return (ia < 0 ? 999 : ia) - (ib < 0 ? 999 : ib); });
    var nav = $('#groups'); nav.innerHTML = '<a href="#/">Overview</a>';
    ORDER.forEach(function (g) { nav.appendChild(el('a', { href: '#/g/' + encodeURIComponent(g), 'data-g': g }, esc(gname(g)))); });
  }
  function gname(g) { return (CFG.groups || {})[g] || title(g.split('/').pop()); }
  function isList(op) { return op.method === 'GET' && !op.pathParams.length && !op.query.some(function (q) { return q.required; }); }
  function isCreate(op) { return op.method === 'POST' && !op.pathParams.length; }

  function rows(data) {
    if (Array.isArray(data)) return data;
    if (data && typeof data === 'object') {
      var keys = Object.keys(data), arr = keys.filter(function (k) { return Array.isArray(data[k]); });
      if (arr.length === 1) return data[arr[0]];
      var pref = ['items', 'results', 'data', 'records', 'rows'];
      for (var i = 0; i < pref.length; i++) if (Array.isArray(data[pref[i]])) return data[pref[i]];
      if (keys.length && keys.every(function (k) { return data[k] && typeof data[k] === 'object' && !Array.isArray(data[k]); })) return keys.map(function (k) { return Object.assign({ key: k }, data[k]); });
    }
    return null;
  }
  function idOf(r) { if (!r || typeof r !== 'object') return null; var ks = CFG.idKeys || ['id', 'uuid', 'code', 'key']; for (var i = 0; i < ks.length; i++) if (r[ks[i]] != null) return r[ks[i]]; var k = Object.keys(r).filter(function (x) { return /_id$/.test(x); })[0]; return k ? r[k] : null; }

  // ------------------------------------------------------------------ rendering values
  function money(c) { return (c < 0 ? '-' : '') + (CFG.currency || '$') + (Math.abs(c) / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function cell(v, key) {
    if (v == null) return '<span class="muted">—</span>';
    if (key && /_cents$/.test(key) && typeof v === 'number') return esc(money(v));
    if (key && /(^id$|_id$|^uuid$)/.test(key) && /^[0-9a-f]{8}-[0-9a-f-]{27}$/i.test(String(v))) return '<span class="muted" title="' + esc(v) + '">' + esc(String(v).slice(0, 8)) + '</span>';
    if (typeof v === 'boolean') return v ? '<span class="pill ok">yes</span>' : '<span class="pill">no</span>';
    if (typeof v === 'number') return esc(Math.abs(v) < 1e15 && v % 1 ? (+v.toPrecision(8)).toString() : v);
    if (Array.isArray(v)) return v.length && typeof v[0] !== 'object' ? esc(v.join(', ')) : '<span class="muted">' + v.length + ' item' + (v.length === 1 ? '' : 's') + '</span>';
    if (typeof v === 'object') { var k = Object.keys(v); return '<span class="muted">' + esc(k.slice(0, 3).map(function (x) { return x + ': ' + (typeof v[x] === 'object' ? '…' : v[x]); }).join(', ')) + (k.length > 3 ? '…' : '') + '</span>'; }
    var s = String(v);
    if (/^(active|approved|ok|pass|passed|completed|complete|posted|open|ready|valid|succeeded|accepted|settled|paid)$/i.test(s)) return '<span class="pill ok">' + esc(s) + '</span>';
    if (/^(failed|fail|rejected|error|blocked|closed|cancelled|canceled|invalid|overdue|frozen|breach)$/i.test(s)) return '<span class="pill bad">' + esc(s) + '</span>';
    return esc(s.length > 140 ? s.slice(0, 140) + '…' : s);
  }
  function columns(list) {
    var seen = {}, cols = [];
    list.slice(0, 50).forEach(function (r) { if (r && typeof r === 'object') Object.keys(r).forEach(function (k) { if (!seen[k]) { seen[k] = 1; cols.push(k); } }); });
    var pri = function (k) { return /^(id|uuid)$/.test(k) ? 0 : /(name|title|number|code|label)$/.test(k) ? 1 : /status|state/.test(k) ? 2 : /(created|updated)_?at$/.test(k) ? 9 : 5; };
    cols.sort(function (a, b) { return pri(a) - pri(b); });
    return cols.slice(0, CFG.maxColumns || 9);
  }
  function table(list, onRow) {
    if (!list.length) return el('div', { 'class': 'empty' }, 'No records yet.');
    if (typeof list[0] !== 'object' || list[0] === null) return el('div', {}, esc(list.join(', ')));
    var cols = columns(list), w = el('div', { 'class': 'tw' }), t = el('table');
    t.innerHTML = '<thead><tr>' + cols.map(function (c) { return '<th>' + esc(title(c.replace(/_cents$/, ''))) + '</th>'; }).join('') + '</tr></thead>';
    var tb = el('tbody');
    list.slice(0, 500).forEach(function (r) {
      var tr = el('tr', onRow ? { 'class': 'click' } : {}, cols.map(function (c) { return '<td>' + cell(r[c], c) + '</td>'; }).join(''));
      if (onRow) tr.onclick = function () { onRow(r); };
      tb.appendChild(tr);
    });
    t.appendChild(tb); w.appendChild(t); return w;
  }
  function value(v, depth) {
    depth = depth || 0;
    var rs = rows(v);
    if (rs && rs.length && typeof rs[0] === 'object' && !(v && !Array.isArray(v) && Object.keys(v).length > 1 && depth === 0 && !Array.isArray(v))) return table(rs);
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      var dl = el('dl', { 'class': 'kv' });
      Object.keys(v).forEach(function (k) {
        dl.appendChild(el('dt', {}, esc(title(k.replace(/_cents$/, '')))));
        var dd = el('dd'), x = v[k];
        if (x && typeof x === 'object' && depth < 3) { var sub = Array.isArray(x) && x.length && typeof x[0] === 'object' ? table(x) : value(x, depth + 1); dd.appendChild(sub); }
        else dd.innerHTML = cell(x, k);
        dl.appendChild(dd);
      });
      return dl;
    }
    if (Array.isArray(v)) return v.length && typeof v[0] === 'object' ? table(v) : el('div', {}, esc(v.join(', ')) || '<span class="muted">none</span>');
    return el('div', {}, cell(v));
  }

  // ------------------------------------------------------------------ forms
  function fieldsOf(schema) { schema = deref(schema || {}); return Object.keys(schema.properties || {}).map(function (k) { return { name: k, s: deref(schema.properties[k]), req: (schema.required || []).indexOf(k) >= 0 }; }); }
  function input(name, s, req, preset) {
    s = deref(s); var lab = el('label', {}, '<span>' + esc(s.title || title(name)) + (req ? ' <span class="req">*</span>' : '') + '</span>');
    var v = preset !== undefined ? preset : s['default'], inp, t = s.type;
    if (s.enum) { inp = el('select'); if (!req) inp.appendChild(el('option', { value: '' }, '')); s.enum.forEach(function (o) { var op = el('option', { value: o }, esc(o)); if (o === v) op.selected = true; inp.appendChild(op); }); }
    else if (t === 'boolean') { inp = el('select'); ['', 'true', 'false'].forEach(function (o) { var op = el('option', { value: o }, o ? (o === 'true' ? 'Yes' : 'No') : ''); if (String(v) === o) op.selected = true; inp.appendChild(op); }); }
    else if (t === 'object' || (t === 'array' && deref(s.items || {}).type === 'object') || (!t && s.properties)) { inp = el('textarea'); inp.value = JSON.stringify(v !== undefined ? v : skeleton(s), null, 1); lab.className = 'wide'; inp.dataset.json = '1'; }
    else if (t === 'array') { inp = el('input', { placeholder: 'comma separated' }); if (Array.isArray(v)) inp.value = v.join(', '); inp.dataset.list = deref(s.items || {}).type || 'string'; }
    else {
      inp = el('input');
      if (t === 'integer' || t === 'number') { inp.type = 'number'; inp.step = t === 'integer' ? '1' : 'any'; if (s.minimum != null) inp.min = s.minimum; if (s.maximum != null) inp.max = s.maximum; }
      else if (s.format === 'date') inp.type = 'date';
      else if (s.format === 'date-time') inp.type = 'datetime-local';
      if (v != null && typeof v !== 'object') inp.value = s.format === 'date-time' ? String(v).slice(0, 16) : v;
      if (s.description) inp.placeholder = s.description.slice(0, 60);
    }
    inp.name = name; inp.dataset.type = t || ''; inp.dataset.fmt = s.format || ''; if (req) inp.dataset.req = '1';
    if (s.description) lab.title = s.description;
    lab.appendChild(inp); return lab;
  }
  function readField(inp) {
    var raw = inp.value, t = inp.dataset.type;
    if (raw === '' || raw == null) return undefined;
    if (inp.dataset.json) return JSON.parse(raw);
    if (inp.dataset.list) return raw.split(',').map(function (x) { x = x.trim(); return inp.dataset.list === 'number' || inp.dataset.list === 'integer' ? Number(x) : x; }).filter(function (x) { return x !== ''; });
    if (t === 'integer') return parseInt(raw, 10);
    if (t === 'number') return Number(raw);
    if (t === 'boolean') return raw === 'true';
    if (inp.dataset.fmt === 'date-time' && raw.length === 16) return raw + ':00Z';
    return raw;
  }
  function listOpsFor(name) {
    var base = name.replace(/_?(id|uuid)$/i, '').replace(/_/g, '-').toLowerCase();
    if (!base || base.length < 3) return [];
    var stem = base.replace(/s$/, '');
    return OPS.filter(function (o) { return isList(o) && (o.path.toLowerCase().split('/').pop().replace(/s$/, '').replace(/_/g, '-') === stem || o.path.toLowerCase().split('/').pop().replace(/_/g, '-') === base + 's'); });
  }
  function idPicker(name, req, preset, where) {
    // a *_id field becomes a choice of existing records when the product lists that kind of record
    var ops = listOpsFor(name); if (!ops.length || preset !== undefined) return null;
    var lab = el('label', {}, '<span>' + esc(title(name.replace(/_?(id|uuid)$/i, ''))) + (req ? ' <span class="req">*</span>' : '') + '</span>');
    var sel = el('select', { name: name }); sel.dataset.where = where; if (req) sel.dataset.req = '1';
    sel.appendChild(el('option', { value: '' }, 'Loading…')); lab.appendChild(sel);
    api('GET', ops[0].path).then(function (j) {
      var rs = rows(j) || []; sel.innerHTML = req ? '' : '<option value=""></option>';
      rs.forEach(function (r) { var id = idOf(r); if (id == null) return; var nm = r.name || r.title || r.number || r.code || r.label || r.customer_name || ''; var extra = [r.make, r.model, r.year].filter(Boolean).join(' ');
        sel.appendChild(el('option', { value: id }, esc((nm || extra || id) + (extra && nm ? ' · ' + extra : '') + (nm || extra ? ' · ' + String(id).slice(0, 8) : '')))); });
      if (!rs.length) sel.innerHTML = '<option value="">No records yet</option>';
    }).catch(function () { sel.innerHTML = '<option value="">Unavailable</option>'; });
    return lab;
  }
  function opForm(op, preset, done) {
    preset = preset || {};
    var wrap = el('div'), f = el('form', { 'class': 'f' });
    wrap.appendChild(el('h2', {}, esc(label(op))));
    if (op.raw.description) wrap.appendChild(el('p', { 'class': 'sub' }, esc(op.raw.description.split('\n')[0].slice(0, 300))));
    op.pathParams.concat(op.query).forEach(function (p) {
      var lab = (p.in === 'path' || /_id$/.test(p.name)) && idPicker(p.name, p.required, preset[p.name], p.in);
      if (!lab) { lab = input(p.name, p.schema || {}, p.required, preset[p.name]); lab.querySelector('input,select,textarea').dataset.where = p.in; }
      f.appendChild(lab);
    });
    var bs = bodySchema(op), single = null;
    if (bs && bs.kind === 'json') {
      var fs = fieldsOf(bs.schema);
      if (!fs.length) { single = el('label', { 'class': 'wide' }, 'Request'); var ta = el('textarea'); ta.value = JSON.stringify(skeleton(bs.schema), null, 1); single.appendChild(ta); f.appendChild(single); }
      fs.forEach(function (x) { var l = (x.s.type === 'string' || !x.s.type) && /_id$/.test(x.name) && idPicker(x.name, x.req, preset[x.name], 'body');
        if (!l) { l = input(x.name, x.s, x.req, preset[x.name]); l.querySelector('input,select,textarea').dataset.where = 'body'; } f.appendChild(l); });
    } else if (bs && bs.kind === 'form') {
      fieldsOf(bs.schema).forEach(function (x) {
        var l; if (x.s.format === 'binary') { l = el('label', {}, esc(title(x.name)) + (x.req ? ' <span class="req">*</span>' : '')); var fi = el('input', { type: 'file', name: x.name }); fi.dataset.where = 'file'; l.appendChild(fi); }
        else { l = input(x.name, x.s, x.req, preset[x.name]); l.querySelector('input,select,textarea').dataset.where = 'formfield'; }
        f.appendChild(l);
      });
    }
    var bar = el('div', { 'class': 'fbar' }), go = el('button', { 'class': 'btn', type: 'submit' }, op.method === 'GET' ? 'Run' : op.method === 'DELETE' ? 'Remove' : 'Submit');
    bar.appendChild(go); f.appendChild(bar);
    var res = el('div', { 'class': 'res' });
    f.onsubmit = function (ev) {
      ev.preventDefault(); res.innerHTML = '';
      var path = op.path, q = [], body = {}, fd = null, missing = [];
      try {
        f.querySelectorAll('[name]').forEach(function (i) {
          var w = i.dataset.where, v;
          if (w === 'file') { if (i.files[0]) { fd = fd || new FormData(); fd.append(i.name, i.files[0]); } else if (i.dataset.req) missing.push(i.name); return; }
          v = readField(i);
          if (v === undefined) { if (i.dataset.req && w !== 'body') missing.push(i.name); if (i.dataset.req && w === 'body') missing.push(i.name); return; }
          if (w === 'path') path = path.replace('{' + i.name + '}', encodeURIComponent(v));
          else if (w === 'query') q.push(encodeURIComponent(i.name) + '=' + encodeURIComponent(v));
          else if (w === 'formfield') { fd = fd || new FormData(); fd.append(i.name, v); }
          else body[i.name] = v;
        });
        if (single) body = JSON.parse(single.querySelector('textarea').value);
      } catch (e) { res.appendChild(el('div', { 'class': 'err' }, 'Check the highlighted values: ' + esc(e.message))); return; }
      if (missing.length) { res.appendChild(el('div', { 'class': 'err' }, 'Required: ' + esc(missing.map(title).join(', ')))); return; }
      go.disabled = true; go.textContent = 'Working…';
      var b = bs ? (fd || body) : undefined;
      api(op.method, path + (q.length ? '?' + q.join('&') : ''), b).then(function (j) {
        res.appendChild(el('div', { 'class': 'okmsg' }, 'Done.'));
        if (j != null && j !== '') res.appendChild(value(j));
        if (done) done(j);
      }).catch(function (e) { res.appendChild(el('div', { 'class': 'err' }, esc(e.message))); })
        .then(function () { go.disabled = false; go.textContent = op.method === 'GET' ? 'Run' : 'Submit'; });
    };
    wrap.appendChild(f); wrap.appendChild(res);
    if (isCreate(op) && bs && bs.kind === 'json' && fieldsOf(bs.schema).length) wrap.appendChild(importer(op, bs.schema));
    return wrap;
  }

  // ------------------------------------------------------------------ CSV import
  function parseCSV(text) {
    var out = [], row = [], cur = '', q = false;
    for (var i = 0; i < text.length; i++) {
      var c = text[i];
      if (q) { if (c === '"') { if (text[i + 1] === '"') { cur += '"'; i++; } else q = false; } else cur += c; }
      else if (c === '"') q = true; else if (c === ',') { row.push(cur); cur = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(cur); cur = ''; if (row.some(function (x) { return x !== ''; })) out.push(row); row = []; }
      else cur += c;
    }
    row.push(cur); if (row.some(function (x) { return x !== ''; })) out.push(row);
    return out;
  }
  function importer(op, schema) {
    var fs = fieldsOf(schema), box = el('div', { 'class': 'card' });
    box.innerHTML = '<h3>Import many<span class="sp"></span></h3><p class="muted">Upload a CSV with one row per record. Each row is checked and created through the same rules as the form; a report shows every row.</p>';
    var acts = el('div', { 'class': 'acts' }), tpl = el('button', { 'class': 'btn g', type: 'button' }, 'Download template'), fi = el('input', { type: 'file', accept: '.csv,text/csv' });
    acts.appendChild(tpl); acts.appendChild(fi); box.appendChild(acts);
    var rep = el('div'); box.appendChild(rep);
    tpl.onclick = function () {
      var a = el('a'); a.href = URL.createObjectURL(new Blob([fs.map(function (x) { return x.name; }).join(',') + '\n'], { type: 'text/csv' })); a.download = op.id + '-template.csv'; a.click();
    };
    fi.onchange = function () {
      var file = fi.files[0]; if (!file) return;
      file.text().then(function (t) {
        var data = parseCSV(t); if (data.length < 2) { rep.innerHTML = '<div class="err">The file has no data rows.</div>'; return; }
        var hdr = data[0].map(function (h) { return h.trim(); }), known = fs.map(function (x) { return x.name; });
        var unknown = hdr.filter(function (h) { return known.indexOf(h) < 0; });
        var results = [], i = 1;
        rep.innerHTML = '<p class="muted">Importing ' + (data.length - 1) + ' rows…</p>';
        (function next() {
          if (i >= data.length) {
            var okn = results.filter(function (r) { return r.result === 'created'; }).length;
            rep.innerHTML = '<div class="' + (okn === results.length ? 'okmsg' : 'err') + '">' + okn + ' of ' + results.length + ' rows created' + (unknown.length ? '. Ignored columns: ' + esc(unknown.join(', ')) : '') + '</div>';
            rep.appendChild(table(results)); render(); return;
          }
          var r = data[i], body = {}, bad = [];
          hdr.forEach(function (h, k) {
            var f = fs.filter(function (x) { return x.name === h; })[0], v = (r[k] || '').trim(); if (!f || v === '') return;
            var t2 = f.s.type;
            if (t2 === 'integer' || t2 === 'number') { if (isNaN(Number(v))) bad.push(h + ' is not a number'); body[h] = Number(v); }
            else if (t2 === 'boolean') body[h] = /^(true|yes|1)$/i.test(v);
            else if (t2 === 'object' || t2 === 'array') { try { body[h] = JSON.parse(v); } catch (e) { bad.push(h + ' is not valid JSON'); } }
            else body[h] = v;
          });
          fs.forEach(function (f) { if (f.req && body[f.name] === undefined) bad.push(f.name + ' is required'); });
          var rowNo = i; i++;
          if (bad.length) { results.push({ row: rowNo, result: 'rejected', detail: bad.join('; ') }); next(); return; }
          api('POST', op.path, body).then(function (j) { results.push({ row: rowNo, result: 'created', detail: idOf(j) || '' }); })
            .catch(function (e) { results.push({ row: rowNo, result: 'rejected', detail: e.message }); }).then(next);
        })();
      });
    };
    return box;
  }

  // ------------------------------------------------------------------ pages
  function modal(node) { var m = $('#modal'), b = $('#mbody'); b.innerHTML = ''; b.appendChild(node); m.hidden = false; }
  $('#mclose').onclick = function () { $('#modal').hidden = true; };
  $('#modal').onclick = function (e) { if (e.target.id === 'modal') $('#modal').hidden = true; };

  function fetchList(op) { return api('GET', op.path).then(function (j) { CACHE[op.group + '|' + op.id] = j; return j; }); }

  function overview() {
    main.innerHTML = '';
    var h = CFG.home || {};
    main.appendChild(el('h1', {}, esc(h.title || CFG.name)));
    if (h.intro) main.appendChild(el('p', { 'class': 'sub' }, esc(h.intro)));
    if (CFG.links && CFG.links.length) { var lk = el('div', { 'class': 'acts' }); CFG.links.forEach(function (l) { lk.appendChild(el('a', { 'class': 'btn g', href: (window.__AETHER_PREFIX__ || '') + l.href }, esc(l.label))); }); main.appendChild(lk); }
    var tiles = el('div', { 'class': 'tiles' }); main.appendChild(tiles);
    var recent = el('div'); main.appendChild(recent);
    ORDER.forEach(function (g) {
      var lists = GROUPS[g].filter(isList);
      var t = el('a', { 'class': 'tile', href: '#/g/' + encodeURIComponent(g) }, '<div class="n">·</div><div class="l">' + esc(gname(g)) + '</div>');
      tiles.appendChild(t);
      if (!lists.length) { t.querySelector('.n').textContent = GROUPS[g].length; t.querySelector('.l').textContent = gname(g) + ' · tools'; return; }
      fetchList(lists[0]).then(function (j) { var r = rows(j); t.querySelector('.n').textContent = r ? r.length : '✓'; if (r && r.length && recent.childElementCount < 4) {
        var c = el('div', { 'class': 'card' }); c.appendChild(el('h3', {}, esc(gname(g) + ' · ' + label(lists[0])))); c.appendChild(table(r.slice(0, 6), function () { location.hash = '#/g/' + encodeURIComponent(g); })); recent.appendChild(c); } })
        .catch(function (e) { t.querySelector('.n').textContent = '—'; t.title = e.message; });
    });
  }

  function groupPage(g) {
    main.innerHTML = '';
    var ops = GROUPS[g] || [];
    main.appendChild(el('h1', {}, esc(gname(g))));
    var creates = ops.filter(isCreate), lists = ops.filter(isList), others = ops.filter(function (o) { return !isCreate(o) && !isList(o); });
    var acts = el('div', { 'class': 'acts' });
    creates.forEach(function (op) { var b = el('button', { 'class': 'btn' }, esc(label(op))); b.onclick = function () { modal(opForm(op, {}, function () { setTimeout(render, 400); })); }; acts.appendChild(b); });
    main.appendChild(acts);
    var detailOps = others.filter(function (o) { return o.pathParams.length === 1; });
    lists.forEach(function (op) {
      var c = el('div', { 'class': 'card' }); c.innerHTML = '<h3>' + esc(label(op)) + '<span class="sp"></span></h3><div class="loading">Loading…</div>';
      var rb = el('button', { 'class': 'btn g s' }, 'Refresh'); rb.onclick = function () { groupPage(g); }; c.querySelector('h3').appendChild(rb);
      main.appendChild(c);
      fetchList(op).then(function (j) {
        var r = rows(j), body = c.querySelector('.loading');
        var node = r ? table(r, function (row) { record(g, row, detailOps); }) : value(j);
        c.replaceChild(node, body);
      }).catch(function (e) { c.querySelector('.loading').outerHTML = '<div class="err">' + esc(e.message) + '</div>'; });
    });
    if (others.length) {
      var c = el('div', { 'class': 'card' }); c.appendChild(el('h3', {}, 'Actions and calculations'));
      var a2 = el('div', { 'class': 'acts' });
      others.forEach(function (op) { var b = el('button', { 'class': 'btn g' }, esc(label(op))); b.onclick = function () { modal(opForm(op, {}, function () { setTimeout(function () { if (!$('#modal').hidden) return; groupPage(g); }, 400); })); }; a2.appendChild(b); });
      c.appendChild(a2); main.appendChild(c);
    }
  }

  function record(g, row, detailOps) {
    var id = idOf(row), box = el('div');
    box.appendChild(el('h2', {}, esc(row.name || row.title || row.number || row.code || ('Record ' + (id || '')))));
    box.appendChild(value(row));
    if (detailOps.length && id != null) {
      box.appendChild(el('h3', { style: 'margin-top:16px' }, 'Do something with this record'));
      var a = el('div', { 'class': 'acts' });
      detailOps.forEach(function (op) {
        var b = el('button', { 'class': op.method === 'GET' ? 'btn g' : 'btn' }, esc(label(op)));
        b.onclick = function () { var pre = {}; pre[op.pathParams[0].name] = id; var node = opForm(op, pre); box.querySelector('.slot').innerHTML = ''; box.querySelector('.slot').appendChild(node); if (op.method === 'GET' && !op.query.some(function (q) { return q.required; }) && !bodySchema(op)) node.querySelector('form').requestSubmit(); };
        a.appendChild(b);
      });
      box.appendChild(a);
    }
    box.appendChild(el('div', { 'class': 'slot' }));
    modal(box);
  }

  function activity() {
    main.innerHTML = '<h1>Activity</h1><p class="sub">Every change made in this product, newest first.</p>';
    fetch('/aether/audit', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (j) {
      var c = el('div', { 'class': 'card' }); c.appendChild(table((j.events || []).map(function (e) { return { when: e.at, who: e.email || e.user, via: e.via, action: e.method, what: e.path.replace(/^\/api/, ''), result: e.status }; }))); main.appendChild(c);
    });
  }

  function render() {
    var h = location.hash.replace(/^#/, '') || '/';
    document.querySelectorAll('#groups a').forEach(function (a) { a.classList.toggle('on', a.getAttribute('href') === '#' + h); });
    if (h.indexOf('/g/') === 0) groupPage(decodeURIComponent(h.slice(3)));
    else if (h === '/activity') activity();
    else overview();
  }
  window.addEventListener('hashchange', render);
  load().then(render).catch(function (e) { main.innerHTML = '<div class="err">' + esc(e.message) + '</div>'; });
})();

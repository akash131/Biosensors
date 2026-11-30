/* Aether Standard shell for a product behind its Aether gate (lane UXG2, 2026-11-28). The gate loads it after
 * aether-standard.js, around the owner's own pages (never replacing them):
 *   - the kit header: brand, breadcrumb, Ctrl K search, live status from the gate's /readyz, theme, notifications,
 *     suite switcher, the signed-in person and sign out,
 *   - a grouped left navigation (aether-rail.js) over the owner's screens and the product's record screens,
 *   - the keeper: header survives owner re-renders, owner panels pinned at the top move below it, the Assistant
 *     drafts answers from the product's live data and a person approves or rejects each draft,
 *   - short references (#3F2A9C) instead of raw identifiers on screen; the full value stays in the tooltip.
 * Optional product settings in aether/ux/ux.json: {"nav":[{group,icon,items:[{label,href,icon}]}], "rail":false,
 *   "home":"/", "harvest":false, "theme":"own", "workspace":false, "hide":"<css selector of the owner's own side menu>",
 *   "css":"<extra css>"}. */
(function () {
  'use strict';
  var A = window.Aether;
  if (!A || window.__AE_GATE_SHELL__) return; window.__AE_GATE_SHELL__ = 1;
  var P = window.__AETHER_PREFIX__ || '';
  var B = P + '/aether/ux/';
  var consoleUrl = location.pathname.indexOf('/apps/') === 0 ? location.origin : 'http://127.0.0.1:8995';
  var NAME = window.__AETHER_PRODUCT__ || document.title;
  function get(u) { return fetch(u, { credentials: 'same-origin', headers: { Accept: 'application/json' } }).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; }); }
  function tag(src, data, key) { var s = document.createElement('script'); s.src = B + src; s.async = false; s.dataset[key] = JSON.stringify(data); document.head.appendChild(s); }
  var GI = [[/home|overview|dashboard|start/i, 'dashboard'], [/record|data|registry|master/i, 'data'], [/report|analytic|insight|kpi/i, 'chart'], [/\bai\b|assistant|agent/i, 'sparkle'],
    [/setting|admin|config/i, 'settings'], [/customer|people|user|team|member|patient|employee/i, 'users'], [/money|payment|billing|finance|invoice|cost|ledger/i, 'money'],
    [/plan|schedul|calendar/i, 'calendar'], [/risk|alert|incident/i, 'alert'], [/asset|inventory|equipment|product|catalog|item/i, 'box'], [/flow|workflow|process/i, 'flow']];
  function gicon(t) { for (var i = 0; i < GI.length; i++) if (GI[i][0].test(t)) return GI[i][1]; return 'folder'; }
  function words(s) { s = String(s || '').replace(/[_-]+/g, ' ').trim(); return s.charAt(0).toUpperCase() + s.slice(1); }

  // the owner's own screens: root-relative links in its navigation (and on the home page when it has no navigation)
  function harvest() {
    var seen = {}, out = [];
    var KIT = '.ae-chrome,.ae-rail,.ae-palette,.ae-drawer,.ae-ai-panel,.ae-skip';
    var own = function (l) { return [].filter.call(l, function (a) { return !a.closest(KIT); }); };
    var scope = own(document.querySelectorAll('nav a[href], aside a[href], header a[href], [role=navigation] a[href], [class*=sidebar i] a[href], [class*=navbar i] a[href], [class*=menu i] a[href]'));
    if (scope.length < 3) scope = own(document.querySelectorAll('a[href]'));
    Array.prototype.forEach.call(scope, function (a) {
      if (a.closest('.ae-chrome,.ae-rail,.ae-palette,.ae-drawer,.ae-ai-panel') || a.target === '_blank') return;
      var href = a.getAttribute('href') || ''; var label = (a.innerText || a.getAttribute('aria-label') || a.title || '').replace(/\s+/g, ' ').trim();
      if (!label || label.length > 40 || /sign ?out|log ?out|console|^#|^\d+$/i.test(label)) return;
      try { var u = new URL(href, location.href); if (u.origin !== location.origin) return; href = u.pathname + u.search + u.hash; } catch (e) { return; }
      if (P && href.indexOf(P) === 0) href = href.slice(P.length) || '/';
      if (/^\/(aether|auth|workspace)\//.test(href) || /\.(json|pdf|csv|zip|png|jpg|svg)$/i.test(href)) return;
      var k = href.replace(/\/$/, '') || '/'; if (seen[k]) return; seen[k] = 1; out.push({ label: label, href: href });
    });
    // keep one stable navigation across the owner's pages: screens found on any page are remembered (per product)
    var key = 'ae.gate.nav.' + (P || location.host), keep = [];
    try { keep = JSON.parse(localStorage.getItem(key) || '[]') || []; } catch (e) { keep = []; }
    var have = {}; keep.forEach(function (l) { have[l.href.replace(/\/$/, '') || '/'] = 1; });
    out.forEach(function (l) { var k = l.href.replace(/\/$/, '') || '/'; if (!have[k]) { have[k] = 1; keep.push(l); } });
    keep = keep.slice(0, 16);
    try { localStorage.setItem(key, JSON.stringify(keep)); } catch (e) { /* private mode */ }
    return keep;
  }

  function start(who, ux, ws) {
    ux = ux || {};
    var me = who ? { name: who.name || who.email || '', email: who.email || '' } : null;
    var chrome = { name: NAME, console: consoleUrl, health: P + '/readyz', signOut: P + '/auth/signout', invert: ux.theme !== 'own', assistant: false };
    if (me && (me.name || me.email)) {
      // the person comes from the gate's whoami (no organisation id on screen); answered in the page, so owner pages with a
      // strict Content-Security-Policy (no data: URLs) still show it
      var ME = B + 'me.json', F = window.fetch;
      window.fetch = function (u, o) { if (u === ME) return Promise.resolve(new Response(JSON.stringify(me), { headers: { 'Content-Type': 'application/json' } })); return F.apply(this, arguments); };
      chrome.me = ME;
    }
    if (ux.hide || ux.css) { // the owner's own side menu / top bar when the Aether rail and header replace them
      var st = document.createElement('style'); st.setAttribute('data-ae-gate-shell', '');
      st.textContent = (ux.hide ? ux.hide + '{display:none!important}' : '') + (ux.css || ''); document.head.appendChild(st);
    }
    A.chrome(chrome);
    var nav = ux.nav ? ux.nav.slice() : null;
    var order = (ws && ws.order) || [], gn = (ws && ws.groups) || {};
    var records = order.length ? { group: 'Records', icon: 'data', items: [{ label: 'Records overview', href: '/workspace/', icon: 'data' }].concat(order.filter(function (g, i) { var n = words(gn[g] || g).toLowerCase(); return !order.slice(0, i).some(function (o) { return words(gn[o] || o).toLowerCase() === n; }); }).map(function (g) { return { label: words(gn[g] || g), href: '/workspace/#/g/' + encodeURIComponent(g), icon: gicon(gn[g] || g) }; })).concat([{ label: 'Activity', href: '/workspace/#/activity', icon: 'clock' }]) } : null;
    if (nav && records && ux.records !== false) nav.splice(Math.max(1, nav.length - 2), 0, records);
    if (!nav) {
      nav = [];
      var home = [{ label: 'Overview', href: ux.home || '/', icon: 'dashboard' }];
      if (ux.harvest !== false) harvest().forEach(function (l) { if ((l.href.replace(/\/$/, '') || '/') !== (home[0].href.replace(/\/$/, '') || '/')) home.push({ label: l.label, href: l.href, icon: gicon(l.label) }); });
      nav.push({ group: 'Home', icon: 'dashboard', items: home.slice(0, 12) });
      if (records) nav.push(records);
      nav.push({ group: 'AI', icon: 'sparkle', items: [{ label: 'Ask the Assistant', href: '#assistant', icon: 'sparkle' }] });
    }
    if (ux.rail !== false) tag('aether-rail.js', { product: NAME.replace(/^Aether /, ''), nav: nav }, 'aeRail');
    tag('aether-keeper.js', { chrome: chrome, navIcons: true, assistant: { endpoint: P + '/aether/ai/draft', decide: P + '/aether/ai/drafts/', style: 'gate' } }, 'aeKeeper');
    document.addEventListener('click', function (e) { var a = e.target.closest && e.target.closest('a[href$="#assistant"]'); if (!a) return; e.preventDefault(); var f = document.querySelector('.ae-ai-fab'); if (f) f.click(); }, true);
    shortRefs(document.body); heading();
    var ht = 0;
    new MutationObserver(function (ms) { clearTimeout(ht); ht = setTimeout(heading, 400); ms.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType === 1) shortRefs(n); else if (n.nodeType === 3) one(n); }); if (m.type === 'characterData') one(m.target); }); })
      .observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  // a page title landmark when the owner's screen titles itself with a styled h2-h5 instead of h1
  function heading() {
    var vis = function (e) { var r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2; };
    if ([].some.call(document.querySelectorAll('h1, [role=heading][aria-level="1"]'), function (e) { return vis(e) && !e.closest('.ae-chrome,.ae-rail,.ae-ai-panel'); })) return;
    var c = [].filter.call(document.querySelectorAll('main h2, main h3, main h4, main h5, [class*=MuiTypography-h4], [class*=MuiTypography-h5], h2, h3, h4'), function (e) {
      return vis(e) && !e.closest('.ae-chrome,.ae-rail,.ae-ai-panel,.ae-palette,[role=dialog]') && e.getBoundingClientRect().top < 400 && parseFloat(getComputedStyle(e).fontSize) >= 20; })[0];
    if (c) { c.setAttribute('role', 'heading'); c.setAttribute('aria-level', '1'); }
  }

  // raw identifiers -> short references
  var UUID = /\b(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{24,})\b/gi;
  function one(t) {
    var p = t.parentElement; if (!p || p.closest('script,style,textarea,input,code,pre,.ae-chrome,.ae-rail,.ae-palette,.ae-ai-panel')) return;
    var v = t.nodeValue; if (!v || v.length > 2000) return; UUID.lastIndex = 0; if (!UUID.test(v)) { UUID.lastIndex = 0; return; } UUID.lastIndex = 0;
    var full = v.match(UUID); t.nodeValue = v.replace(UUID, function (x) { return '#' + x.replace(/-/g, '').slice(0, 6).toUpperCase(); });
    if (!p.title) p.title = full.join(', ');
  }
  function shortRefs(root) {
    if (!root || !root.ownerDocument) return;
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT), n, k = 0; while ((n = w.nextNode()) && k++ < 20000) one(n);
  }

  function boot() {
    // single-page owner apps render after load: give them up to 2.5 s so their own links can be listed in the navigation
    var t0 = Date.now();
    (function wait() { if ((document.body.innerText || '').length > 400 || document.querySelectorAll('a[href]').length > 3 || Date.now() - t0 > 2500) go(); else setTimeout(wait, 150); })();
  }
  function go() {
    Promise.all([get(P + '/aether/whoami'), get(B + 'ux.json')]).then(function (r) {
      var ux = r[1] || {};
      (ux.workspace === false ? Promise.resolve(null) : get(P + '/aether/workspace-config')).then(function (ws) { start(r[0], ux, ws); });
    }, function () { start(null, null, null); });
  }
  // after the owner's framework has hydrated: changing the DOM earlier breaks hydration
  if (document.readyState === 'complete') setTimeout(boot, 150); else addEventListener('load', function () { setTimeout(boot, 150); });
})();

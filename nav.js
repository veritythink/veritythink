/* Menus and footers for every veritythink site. Reads https://veritythink.com/content/nav.json,
   which is written from the "Navigation" and "Site text" tabs of the content Sheet.
   If the file cannot be read, the menu and footer already in the page stay as they are. */
(function () {
  var host = location.hostname;
  var site = /^workshop\./.test(host) ? 'workshop' : /^blog\./.test(host) ? 'blog' : 'home';
  function here(href) {
    try {
      var u = new URL(href, location.href), p = location.pathname.replace(/index\.html$/, '');
      if (u.hostname.replace(/^www\./, '') !== host.replace(/^www\./, '')) return false;
      var q = u.pathname;
      if (q === '/') return p === '/' || p === '' || /^(blog|workshop)\./.test(u.hostname);
      return p.indexOf(q) === 0;
    } catch (e) { return false; }
  }
  function build(parent, list) {
    var cur = null, i, a;
    for (i = 0; i < list.length; i++) if (here(list[i].href) && (!cur || list[i].href.length > cur.href.length)) cur = list[i];
    while (parent.firstChild) parent.removeChild(parent.firstChild);
    list.forEach(function (l) {
      a = document.createElement('a'); a.href = l.href; a.textContent = l.label;
      if (l === cur) { a.className = 'cur'; a.setAttribute('aria-current', 'page'); }
      parent.appendChild(a);
    });
  }
  fetch('https://veritythink.com/content/nav.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) {
    var all = (d.links || []).filter(function (l) { return l.label && l.href && (l.sites.indexOf('all') > -1 || l.sites.indexOf(site) > -1); });
    var menu = all.filter(function (l) { return l.menu; }).sort(function (a, b) { return a.menu_order - b.menu_order; });
    var foot = all.filter(function (l) { return l.footer; }).sort(function (a, b) { return a.footer_order - b.footer_order; });
    var m = document.querySelector('nav .sm') || document.querySelector('nav.sm');
    if (m && menu.length) build(m, menu);
    var f = document.querySelector('footer .footLinks');
    if (f && foot.length) build(f, foot);
    var t = d.text || {}, s = document.querySelector('footer > span, footer > div:first-child:not(.footLinks):not(.fnote)');
    var wn = (site === 'workshop' && t.workshop_note) ? t.workshop_note : '';
    var ft = document.querySelector('footer');
    if (ft && wn && !ft.querySelector('.fnote')) {
      var p = document.createElement('div'); p.className = 'fnote'; p.textContent = wn;
      p.style.cssText = 'flex-basis:100%;font-size:.8rem;opacity:.85';
      ft.appendChild(p);
    }
    if (s && (t.copyright || t.tagline)) s.textContent = [t.copyright, t.tagline].filter(Boolean).join(' \u00b7 ');
  }).catch(function () {});
})();

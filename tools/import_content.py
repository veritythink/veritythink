"""Reads the About page content from private Google sources and writes content/about.json.

Sources (ids come from the SITE_SOURCE_CONFIG secret, never from the repo):
  - the Google Doc for the About text (sections under its Heading 1 titles)
  - the Sheet tabs "About cards" and "About links"
Only plain text, bold, italic and web links survive. Nothing else from the Doc is published.
No ids or tokens are printed or written to the output.
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser

WS_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'content', 'workshop.json')
CARDS_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'content', 'workshop-cards.json')
NAV_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'content', 'nav.json')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'content', 'about.json')
EXPECTED = ['intro', 'quote', 'the name', 'beyond work']  # followed by the closing section
SKIP_TITLES = {'notes (not published)'}

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urllib.parse.urlparse(newurl).hostname or ''
        if host not in ('www.googleapis.com', 'sheets.googleapis.com', 'docs.google.com') and not host.endswith('.googleusercontent.com'):
            raise urllib.error.HTTPError(newurl, code, 'redirect blocked', headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)
OPENER = urllib.request.build_opener(SafeRedirect())

def api(url, token):
    req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token})
    with OPENER.open(req, timeout=60) as r:
        return r.read()

def clean_href(href):
    p = urllib.parse.urlparse(href)
    if p.netloc == 'www.google.com' and p.path == '/url':
        href = urllib.parse.parse_qs(p.query).get('q', [''])[0]
    p = urllib.parse.urlparse(href)
    if p.scheme not in ('http', 'https'):
        return ''
    return href

class DocParser(HTMLParser):
    """Collects blocks: (kind, html) where kind is title/subtitle/h1/p."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []; self.cur = None; self.stack = []; self.in_body = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'body': self.in_body = True
        if not self.in_body: return
        if tag in ('p', 'h1', 'h2', 'h3', 'li'):
            cls = a.get('class', '')
            kind = 'title' if 'title' in cls else 'subtitle' if 'subtitle' in cls else tag
            self.cur = [kind, '']
        elif self.cur is not None and tag == 'a':
            href = clean_href(a.get('href', ''))
            self.stack.append('a' if href else None)
            if href: self.cur[1] += '<a href="%s">' % href.replace('&', '&amp;').replace('"', '&quot;')
        elif self.cur is not None and tag == 'span':
            st = a.get('style', '')
            tags = []
            if re.search(r'font-weight:\s*(700|bold)', st): tags.append('strong')
            if 'font-style:italic' in st.replace(' ', ''): tags.append('em')
            self.stack.append(tags)
            for t in tags: self.cur[1] += '<%s>' % t
        elif self.cur is not None and tag == 'br':
            self.cur[1] += ' '
    def handle_endtag(self, tag):
        if not self.in_body: return
        if tag in ('p', 'h1', 'h2', 'h3', 'li') and self.cur is not None:
            self.blocks.append((self.cur[0], self.cur[1].strip())); self.cur = None; self.stack = []
        elif self.cur is not None and tag == 'a':
            if self.stack and self.stack.pop() == 'a': self.cur[1] += '</a>'
        elif self.cur is not None and tag == 'span':
            tags = self.stack.pop() if self.stack else []
            for t in reversed(tags): self.cur[1] += '</%s>' % t
    def handle_data(self, data):
        if self.cur is not None:
            self.cur[1] += data.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def parse_doc(raw):
    p = DocParser(); p.feed(raw)
    sections = []; cur = None
    for kind, h in p.blocks:
        text = re.sub(r'<[^>]+>', '', h).strip()
        if kind == 'h1':
            cur = {'title': text, 'paras': []}; sections.append(cur)
        elif kind == 'p' and cur is not None and text:
            cur['paras'].append(h)
    sections = [s for s in sections if s['title'].lower() not in SKIP_TITLES]
    return sections

def sheet(sid, tab, token):
    rng = urllib.parse.quote("'%s'!A1:I60" % tab, safe='')
    d = json.loads(api('https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s' % (sid, rng), token))
    return d.get('values', [])

def main():
    token = os.environ['GOOGLE_ACCESS_TOKEN']
    cfg = json.loads(os.environ['SITE_SOURCE_CONFIG'])
    raw = api('https://www.googleapis.com/drive/v3/files/%s/export?mimeType=text%%2Fhtml' % cfg['about_doc_id'], token).decode('utf-8')
    secs = parse_doc(raw)
    if len(secs) < 5:
        sys.exit('FAIL: the About Doc needs 5 sections (Intro, Quote, The name, Beyond work, closing); found %d. Site not changed.' % len(secs))
    titles = [s['title'].lower() for s in secs[:4]]
    if titles != EXPECTED:
        sys.exit('FAIL: the first four Doc headings must be Intro, Quote, The name, Beyond work. Site not changed.')
    cards = []
    rows = sheet(cfg['site_sheet_id'], 'About cards', token)[1:]
    def num(v):
        try: return float(v)
        except Exception: return 999
    for r in sorted([r for r in rows if r and len(r) > 3], key=lambda r: num(r[0])):
        r = r + [''] * (5 - len(r))
        if r[1].strip().lower() not in ('yes', 'y', 'true'): continue
        link = clean_href(r[4].strip()) if r[4].strip() else ''
        cards.append({'label': r[2].strip(), 'text': r[3].strip(), 'link': link})
    links = {}
    for r in sheet(cfg['site_sheet_id'], 'About links', token)[1:]:
        if len(r) >= 3 and clean_href(r[2].strip()):
            links[r[0].strip()] = {'text': r[1].strip(), 'url': clean_href(r[2].strip())}
    for k in ('name_story', 'contact', 'linkedin'):
        if k not in links:
            sys.exit('FAIL: the "About links" tab needs a row with key %s. Site not changed.' % k)
    out = {'sections': secs[:5], 'cards': cards, 'links': links}
    new = json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + '\n'
    old = open(OUT, encoding='utf-8').read() if os.path.exists(OUT) else ''
    open(OUT, 'w', encoding='utf-8').write(new)
    print('PASS: About content read (%d sections, %d cards). %s' % (len(out['sections']), len(cards), 'Changed.' if new != old else 'No change.'))

def write_workshop():
    """Home page Workshop pills from the "Workshop" tab: Show on home = TRUE, sorted by Home order."""
    token = os.environ['GOOGLE_ACCESS_TOKEN']
    cfg = json.loads(os.environ['SITE_SOURCE_CONFIG'])
    try:
        rows = sheet(cfg['site_sheet_id'], 'Workshop', token)[1:]
    except Exception as e:
        print('NOTE: Workshop tab not read (%s). Home pills unchanged.' % type(e).__name__)
        return
    def num(v):
        try: return float(v)
        except Exception: return 999
    # Workshop page cards: every row with a title and a link, ordered by Sort order
    cards = []
    for r in sorted([r for r in rows if r], key=lambda r: num(r[5]) if len(r) > 5 else 999):
        r = r + [''] * (8 - len(r))
        href = clean_href(r[3].strip())
        if r[0].strip() and href:
            cards.append({'title': r[0].strip(), 'blurb': r[1].strip(), 'go': r[2].strip(), 'href': href,
                          'tags': [t.strip() for t in r[4].split(',') if t.strip()]})
    if cards:
        newc = json.dumps(cards, ensure_ascii=False, indent=2) + '\n'
        oldc = open(CARDS_OUT, encoding='utf-8').read() if os.path.exists(CARDS_OUT) else ''
        open(CARDS_OUT, 'w', encoding='utf-8').write(newc)
        print('PASS: Workshop cards read (%d). %s' % (len(cards), 'Changed.' if newc != oldc else 'No change.'))
    items = []
    for r in rows:
        r = r + [''] * (8 - len(r))
        link = clean_href(r[3].strip())
        if r[0].strip() and link and r[6].strip().lower() in ('true', 'yes', 'y', 'x'):
            items.append((num(r[7]), {'text': r[0].strip(), 'url': link}))
    items = [i[1] for i in sorted(items, key=lambda i: i[0])]
    if not items:
        print('NOTE: no Workshop rows marked Show on home. Home pills unchanged.')
        return
    new = json.dumps(items, ensure_ascii=False, indent=2) + '\n'
    old = open(WS_OUT, encoding='utf-8').read() if os.path.exists(WS_OUT) else ''
    open(WS_OUT, 'w', encoding='utf-8').write(new)
    print('PASS: Workshop pills read (%d). %s' % (len(items), 'Changed.' if new != old else 'No change.'))

def write_nav():
    """Menus and footers on every site: "Navigation" tab (links) and "Site text" tab (footer line)."""
    token = os.environ['GOOGLE_ACCESS_TOKEN']
    cfg = json.loads(os.environ['SITE_SOURCE_CONFIG'])
    try:
        rows = sheet(cfg['site_sheet_id'], 'Navigation', token)[1:]
        text_rows = sheet(cfg['site_sheet_id'], 'Site text', token)[1:]
    except Exception as e:
        print('NOTE: Navigation tabs not read (%s). Menus and footers unchanged.' % type(e).__name__)
        return
    def num(v):
        try: return float(v)
        except Exception: return 999
    def yes(v): return v.strip().lower() in ('yes', 'y', 'true', 'x')
    links = []
    for r in rows:
        r = [c.strip() if isinstance(c, str) else str(c) for c in r] + [''] * (9 - len(r))
        href = clean_href(r[2])
        if not r[1] or not href or 'google.com' in urllib.parse.urlparse(href).netloc: continue
        if not yes(r[8]): continue
        sites = [x.strip().lower() for x in r[7].split(',') if x.strip()] or ['all']
        links.append({'key': r[0], 'label': r[1], 'href': href, 'menu': yes(r[3]), 'footer': yes(r[4]),
                      'menu_order': num(r[5]), 'footer_order': num(r[6]), 'sites': sites})
    text = {}
    for r in text_rows:
        if len(r) >= 2 and r[0].strip() and r[1].strip():
            text[r[0].strip()] = r[1].strip()
    if not [l for l in links if l['menu']] or not [l for l in links if l['footer']]:
        print('NOTE: Navigation tab has no menu or no footer links. Menus and footers unchanged.')
        return
    links.sort(key=lambda l: (l['menu_order'], l['footer_order']))
    new = json.dumps({'links': links, 'text': text}, ensure_ascii=False, indent=2) + '\n'
    old = open(NAV_OUT, encoding='utf-8').read() if os.path.exists(NAV_OUT) else ''
    open(NAV_OUT, 'w', encoding='utf-8').write(new)
    print('PASS: Navigation read (%d links). %s' % (len(links), 'Changed.' if new != old else 'No change.'))

if __name__ == '__main__':
    main()
    write_workshop()
    write_nav()

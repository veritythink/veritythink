#!/usr/bin/env python3
"""Builds the verity-think main site from the old Publii output (a clone of the old repo).
Usage: build.py OLD_REPO_DIR OUT_DIR
Re-runnable: it only writes generated pages, copies of covers/PDFs/images, and redirect stubs."""
import csv, html, json, os, re, shutil, sys, urllib.parse, urllib.request
OLD, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
PREVIEW = True  # adds noindex; set False at cutover
SITE = 'https://veritythink.com'
FORM = 'https://docs.google.com/forms/d/e/1FAIpQLSe0uVMzjJECnAdOh2HAmc82YuqSHDykOYfsqIcL6QnlRTFQyA/viewform?embedded=true'

def rd(p): return open(p, encoding='utf-8').read()
def wr(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(s)
def slugify(t):
    t = re.sub(r'[^a-z0-9]+', '-', t.lower()); return t.strip('-')
def esc(s): return html.escape(s, quote=True)

CSS = rd(f'{HERE}/base.css') + '\n' + rd(f'{HERE}/extra.css')

def nav(depth, cur):
    r = '../' * depth
    items = [('Home', r or './', 'home'), ('Blog', 'https://blog.veritythink.com/', 'blog'),
             ('Reading Room', r + 'papers/', 'papers'), ('Workshop', 'https://workshop.veritythink.com/', 'workshop'),
             ('About', r + 'about/', 'about'), ('Contact', r + 'contact/', 'contact')]
    links = ''.join(f'<a href="{h}"' + (' class="cur" aria-current="page"' if k == cur else '') + f'>{n}</a>' for n, h, k in items)
    return (f'<nav class="sans"><a class="brand" href="{r or "./"}">verity<span>&bull;</span>think</a>'
            f'<input type="checkbox" id="mt" class="mt"><label for="mt" class="mb" aria-label="Menu">Menu &#9776;</label>'
            f'<span class="sm">{links}</span></nav>')

def footer(depth):
    r = '../' * depth
    return (f'<footer class="sans"><span>&copy; Andrej Verity &middot; verity&bull;think &middot; Humanitarian ideas. Technology. Possibility.</span>'
            f'<div class="footLinks"><a href="https://blog.veritythink.com/">Blog</a><a href="{r}papers/">Reading Room</a>'
            f'<a href="https://workshop.veritythink.com/">Workshop</a><a href="{r}about/">About</a><a href="{r}contact/">Contact</a>'
            f'<a href="https://www.linkedin.com/in/andrejverity/" target="_blank" rel="noopener noreferrer">LinkedIn</a></div></footer>')

def shell(title, desc, depth, cur, body, hero=None, extra_head=''):
    r = '../' * depth
    robots = '<meta name="robots" content="noindex">' if PREVIEW else ''
    hero = hero or ''
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{robots}'
            f'<link rel="icon" type="image/png" sizes="96x96" href="{r}favicon-96x96.png"><title>{esc(title)}</title>'
            f'<meta name="description" content="{esc(desc)}"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">'
            f'<link href="https://fonts.googleapis.com/css?family=PT+Serif:400,400i,700&display=swap" rel="stylesheet"><style>{CSS}</style>{extra_head}</head>'
            f'<body>{hero}{body}{footer(depth)}</body></html>')

def slim_hero(depth, cur, eyebrow, h1):
    return (f'<header class="hero slim"><div aria-hidden="true" class="orb"></div>{nav(depth, cur)}'
            f'<div class="heroText"><p class="eyebrow sans">{esc(eyebrow)}</p><h1>{h1}</h1></div></header>')

# ---------- read old pages ----------
def div_block(s, start_idx):
    """return (inner_html) of the div whose opening tag starts at start_idx"""
    m = re.compile(r'<div\b|</div>')
    depth = 0; pos = start_idx
    for mm in m.finditer(s, start_idx):
        depth += 1 if mm.group(0).startswith('<div') else -1
        if depth == 0:
            open_end = s.index('>', start_idx) + 1
            return s[open_end:mm.start()]
    return ''

def copied(url):
    """copy a file from the old repo to the same path in OUT; return root-relative path or None"""
    u = urllib.parse.urlparse(url)
    if u.netloc not in ('veritythink.com', 'www.veritythink.com'): return None
    path = urllib.parse.unquote(u.path).lstrip('/')
    if not path or path.endswith('/'): return None
    src = os.path.join(OLD, path)
    if not os.path.isfile(src): return None
    dst = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if not os.path.exists(dst): shutil.copy2(src, dst)
    return path

def best_from_srcset(srcset, src):
    cands = [(u.lstrip(','), w) for u, w in re.findall(r'(\S+)\s+(\d+)w', srcset or '')]
    best = None
    for u, w in cands:
        if int(w) <= 1024 and (best is None or int(w) > best[1]): best = (u, int(w))
    return best[0] if best else src

def parse_page(slug):
    s = rd(f'{OLD}/{slug}/index.html')
    title = html.unescape(re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S).group(1))
    title = re.sub(r'<[^>]+>', '', title).strip()
    i = s.find('class="wrapper post__entry"')
    entry = div_block(s, s.rfind('<div', 0, i)) if i >= 0 else ''
    cover = None
    fig = re.search(r'<figure class="post__image[^"]*">(.*?)</figure>', entry, re.S)
    if fig:
        im = re.search(r'<img[^>]*>', fig.group(1))
        if im:
            tag = im.group(0)
            src = re.search(r'\ssrc="([^"]*)"', tag); ss = re.search(r'data-srcset="([^"]*)"', tag)
            cover = best_from_srcset(ss.group(1) if ss else '', src.group(1) if src else '')
        entry = entry.replace(fig.group(0), '', 1)
    if cover is None:
        im = re.search(r'(<a [^>]*>\s*)?<img\b[^>]*>(\s*</a>)?', entry)
        if im:
            tag = re.search(r'<img\b[^>]*>', im.group(0)).group(0)
            src = re.search(r'\ssrc="([^"]*)"', tag); ss = re.search(r'data-srcset="([^"]*)"', tag)
            cover = best_from_srcset(ss.group(1) if ss else '', src.group(1) if src else '')
            entry = entry.replace(im.group(0), '', 1)
    hero_img = None
    hm = re.search(r'<img class="hero__image-img[^>]*>', s)
    if hm:
        tag = hm.group(0); src = re.search(r'\ssrc="([^"]*)"', tag); ss = re.search(r'data-srcset="([^"]*)"', tag)
        hero_img = best_from_srcset(ss.group(1) if ss else '', src.group(1) if src else '')
    return title, entry, cover, hero_img

# ---------- sheet ----------
rows = list(csv.reader(open(f'{HERE}/papers_sheet.csv', encoding='utf-8')))
hdr = rows[0]; recs = []
for r in rows[1:]:
    if not any(r): continue
    d = dict(zip(hdr, r)); recs.append(d)
def slug_for(d):
    m = re.match(r'https?://(www\.)?veritythink\.com/([^/]+)/?$', d['Paper URL'])
    return m.group(2) if m else slugify(d['Title'])
slugs = [slug_for(d) for d in recs]
missing = [s for s in slugs if not os.path.isfile(f'{OLD}/{s}/index.html')]
print('papers in sheet:', len(recs), 'without old page:', missing)

# old posts not in the sheet
sm = re.findall(r'<loc>https://veritythink.com/([^/<]+)/</loc>', rd(f'{OLD}/sitemap.xml'))
skip = {'about', 'contact', 'home', 'papers', 'workshop', 'swimming', 'whats-in-a-name'}
old_posts = [x for x in sm if x not in skip]
print('old article pages not in sheet:', [x for x in old_posts if x not in slugs])

# ---------- paper pages ----------
pdf_re = re.compile(r'https?://(?:www\.)?veritythink\.com/[^"\'<> ]+')
def fix_entry(entry, depth):
    r = '../' * depth
    entry = re.sub(r'\sdata-path-to-node="[^"]*"', '', entry)
    entry = re.sub(r'\sclass="citation-\d+"', '', entry)
    entry = re.sub(r'target="\s*_blank="', 'target="_blank" rel="noopener noreferrer"', entry)
    def sub(m):
        url = html.unescape(m.group(0))
        p = copied(url)
        if p: return urllib.parse.quote(r + p)
        mm = re.match(r'https?://(?:www\.)?veritythink\.com/([^/#?]+)/?$', url)
        if mm and mm.group(1) in slugs: return r + 'papers/' + mm.group(1) + '/'
        if mm and mm.group(1) == 'about': return r + 'about/'
        if mm and mm.group(1) == 'contact': return r + 'contact/'
        if mm and mm.group(1) == 'whats-in-a-name': return r + 'about/whats-in-a-name/'
        return m.group(0)
    entry = pdf_re.sub(sub, entry)
    entry = re.sub(r'<a ([^>]*href="https?://[^"]*"[^>]*)>', lambda m: m.group(0) if 'target=' in m.group(1) else f'<a {m.group(1)} target="_blank" rel="noopener noreferrer">', entry)
    return entry

papers_out = []
for d, slug in zip(recs, slugs):
    if slug in missing: continue
    title, entry, cover, _ = parse_page(slug)
    depth = 2
    entry = fix_entry(entry, depth)
    coverp = copied(cover) if cover else None
    if not coverp and cover:
        base = cover.rsplit('/', 1)[0]
        for ext in ('png', 'jpg', 'jpeg'):
            import glob
            g = sorted(glob.glob(os.path.join(OLD, urllib.parse.unquote(urllib.parse.urlparse(cover).path).lstrip('/').rsplit('/', 1)[0], '*')), key=os.path.getsize, reverse=True)
            for f in g:
                if f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
                    coverp = copied('https://veritythink.com/' + os.path.relpath(f, OLD).replace(os.sep, '/')); break
            break
    if not coverp and d['Cover URL']: coverp = copied(d['Cover URL'])
    # read link: sheet Paper URL if external, else first pdf in entry
    read = None
    if not re.match(r'https?://(www\.)?veritythink\.com/', d['Paper URL']): read = d['Paper URL']
    else:
        m = re.search(r'href="([^"]+\.pdf)"', entry)
        if m: read = html.unescape(m.group(1))
    text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', entry)))
    sm_i = text.find('AI generated summary')
    desc = (text[sm_i + 20:sm_i + 200] if sm_i >= 0 else text[:200]).strip()
    desc = desc[:157].rsplit(' ', 1)[0] + '...' if len(desc) > 160 else desc
    ym = d['Published month']
    try:
        import datetime; dt = datetime.date(int(ym[:4]), int(ym[5:7]), 1).strftime('%B %Y')
    except Exception: dt = ym
    coverhtml = ''
    if coverp:
        coverhtml = f'<div class="cw"><img src="{urllib.parse.quote("../../" + coverp)}" alt="{esc(title)} - cover"></div>'
    if not coverp:
        coverhtml = '<div class="cw" style="min-height:220px;align-items:center;text-align:center;font:italic 1.3rem Georgia,serif;color:#747577">A good question needs no cover.</div>'
    readbtn = f'<a class="read" href="{esc(read)}" target="_blank" rel="noopener noreferrer">Read the paper &#8599;</a>' if read else ''
    body = (f'<p class="crumbs sans"><a href="../">&larr; The Reading Room</a></p>'
            f'<main class="paperPage"><aside class="coverBox">{coverhtml}{readbtn}</aside>'
            f'<article><p class="meta">{esc(dt)}' + (f' &middot; {esc(d["Theme"])}' if d['Theme'] else '') + f'</p>'
            f'<h1 style="font-size:clamp(1.8rem,3.4vw,2.6rem);line-height:1.15;margin-bottom:22px">{esc(title)}</h1>'
            f'<div class="entry">{entry}</div>'
            f'<p class="sans" style="margin-top:36px"><a href="../" style="border:0">&larr; Back to the Reading Room</a></p></article></main>')
    page = shell(f'{title} | verity\u2022think', desc, 2, 'papers', body, hero=slim_hero(2, 'papers', 'The Reading Room', 'Papers I have authored or co-authored.'))
    wr(f'{OUT}/papers/{slug}/index.html', page)
    papers_out.append((slug, coverp))
print('paper pages:', len(papers_out))

# ---------- Reading Room index ----------
t = rd(f'{HERE}/papers_template.html')
t = re.sub(r'<style>.*?</style>', lambda m: f'<style>{CSS}</style>', t, count=1, flags=re.S)
t = re.sub(r'<link rel="icon"[^>]*>', '<link rel="icon" type="image/png" sizes="96x96" href="../favicon-96x96.png">' + ('<meta name="robots" content="noindex">' if PREVIEW else ''), t, count=1)
t = re.sub(r'<nav class="sans">.*?</nav>', lambda m: nav(1, 'papers'), t, count=1, flags=re.S)
t = re.sub(r'<p class="backws">.*?</style>', '', t, count=1, flags=re.S)
t = re.sub(r'<footer class="sans">.*?</footer>', lambda m: footer(1), t, count=1, flags=re.S)
slugset = {s for s, _ in papers_out}; cmap = {s: c for s, c in papers_out}
# static (no-JS) cards: point to local pages and local covers
def card_fix(m):
    sl = m.group(1)
    return f'href="./{sl}/"' if sl in slugset else m.group(0)
t = re.sub(r'href="https://veritythink\.com/([^/"]+)/"', card_fix, t)
t = re.sub(r'src="https://veritythink\.com/media/[^"]*"', lambda m: m.group(0), t)
js_helpers = ('const PAGES=' + json.dumps(sorted(slugset)) + ';const COVERS=' + json.dumps({k: v for k, v in cmap.items() if v}) + ';'
              "function slugOf(title,url){const m=/^https?:\\/\\/(www\\.)?veritythink\\.com\\/([^\\/]+)\\/?$/.exec(url);return m?m[2]:title.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'')}\n")
t = t.replace('function node(tag,cls,text)', js_helpers + 'function node(tag,cls,text)', 1)
t = t.replace("records.push({title,date,url,collab", "const sl=slugOf(title,url),has=PAGES.includes(sl);records.push({title,date,url:has?'./'+sl+'/':url,collab", 1)
t = t.replace("cover:http(get('Cover URL'))", "cover:(COVERS[sl]?'./'+COVERS[sl].replace(/^\\//,'')+'':http(get('Cover URL')))", 1)
t = t.replace("if(!/^https?:\\/\\/([^\\/]*\\.)?veritythink\\.com(\\/|$)/i.test(url))", "if(!/^(\\.\\/|https?:\\/\\/([^\\/]*\\.)?veritythink\\.com(\\/|$))/i.test(url))", 1)
# cover paths in JS are relative to /papers/ so prefix ../
t = t.replace("'./'+COVERS[sl].replace(/^\\//,'')+''", "'../'+encodeURI(COVERS[sl])", 1)
t = t.replace('Every paper opens at its source.', 'Every paper has its own page, with the original description, the authors and a link to read it.')
t = t.replace('Explore this paper \u2197', 'Open this paper \u2197')
t = re.sub(r'<p class="sourceNote">.*?</p>', '<p class="sourceNote">These are papers and reports I have authored or co-authored. This catalogue is maintained in a dedicated Google spreadsheet. Public summaries are labeled separately from full papers. Themes are editorial browsing aids. Covers and previews belong to the original publications. A saved catalogue is used if the live feed is unavailable.</p>', t, count=1, flags=re.S)
# static cover images: swap to local copies
def img_fix(m):
    return m.group(0)
for sl, c in cmap.items():
    pass
wr(f'{OUT}/papers/index.html', t)

# ---------- generic old pages ----------
def old_page(slug, outdir, depth, cur, eyebrow, h1, extra=''):
    title, entry, cover, hero_img = parse_page(slug)
    entry = fix_entry(entry, depth)
    himg = ''
    hp = copied(hero_img) if hero_img else None
    if hp: himg = f'<p><img src="{urllib.parse.quote("../" * depth + hp)}" alt=""></p>'
    body = f'<main class="page">{himg}{entry}{extra}</main>'
    wr(f'{OUT}/{outdir}/index.html', shell(f'{title} | verity\u2022think', title, depth, cur, body, hero=slim_hero(depth, cur, eyebrow, esc(h1))))
old_page('whats-in-a-name', 'about/whats-in-a-name', 2, 'about', 'About', "What's in a name?",
         '<p class="sans"><a href="../" style="border:0">&larr; Back to About</a></p>')

# ---------- Contact ----------
wr(f'{OUT}/contact/index.html', shell('Contact | verity\u2022think', 'Get in touch with Andrej Verity.', 1, 'contact',
   f'<div class="formWrap"><p style="font-size:1.15rem;margin-bottom:22px">Questions, ideas, papers you would like to talk about, or something you would like to build together. Use the form and I will get back to you.</p>'
   f'<iframe src="{FORM}" title="Contact form" loading="lazy">Loading&hellip;</iframe></div>',
   hero=slim_hero(1, 'contact', 'Contact', 'Let&rsquo;s start <em>working.</em>')))

# ---------- About (DRAFT) ----------
about = ('<main><section class="band" style="border-top:0"><div class="in twocol"><div>'
 '<span class="draftTag">Draft for Andrej to review</span>'
 '<p>I am a digital humanitarian, AI strategist and disaster responder with over 20 years of experience in international organizations.</p>'
 '<p>My work connects emerging technology with the practical realities of humanitarian response, from responsible AI to the information and tools people rely on during a crisis.</p>'
 '<p>This site is where my writing, ideas and experiments come together. My <a href="https://blog.veritythink.com/">blog</a> and <a href="../papers/">Reading Room</a> explore the questions. My <a href="https://workshop.veritythink.com/">Workshop</a> puts some of them into practice.</p>'
 '</div><blockquote>Technology changes. The human questions stick around.<small>The idea behind verity&bull;think</small></blockquote></div></section>'
 '<section class="band mist"><div class="in"><h2>What I work on</h2><div class="postGrid">'
 '<div class="postCard"><small>Responsible AI</small><b>How AI can help humanitarian organizations without putting people at risk.</b></div>'
 '<div class="postCard"><small>Information and data</small><b>The information and tools people rely on during a crisis, and how to improve them.</b></div>'
 '<div class="postCard"><small>Learning by building</small><b>Small tools and sites that turn ideas into something you can click. Together with my Instinct Agent.</b></div>'
 '</div></div></section>'
 '<section class="band"><div class="in twocol"><div><h2>The name</h2><p>Verity&bull;think is a play on my surname, a nod to Orwell&rsquo;s doublethink, and a reminder that these are my own thoughts, not those of an organization or group.</p><p><a class="btn p sans" href="whats-in-a-name/">Read the full story &rarr;</a></p></div>'
 '<div><h2>Beyond work</h2><p>I swim a lot, and keep a map of every place I have ever swum, powered by a Google Spreadsheet. I am also deep into family history. The map and other small projects live in the <a href="https://workshop.veritythink.com/swimming/">Workshop</a>.</p></div></div></section>'
 '<section class="band dark"><div class="in"><h2>Let&rsquo;s make something useful.</h2><p class="sub">I value collaborators who challenge my thinking, bring a different perspective and want to make useful things together. If something here sparks an idea, get in touch.</p>'
 '<p><a class="btn p sans" href="../contact/">Contact me</a> &nbsp; <a class="btn g sans" href="https://www.linkedin.com/in/andrejverity/" target="_blank" rel="noopener noreferrer">LinkedIn</a></p></div></section></main>')
wr(f'{OUT}/about/index.html', shell('About | verity\u2022think', 'Andrej Verity: digital humanitarian, AI strategist and disaster responder.', 1, 'about', about,
   hero=slim_hero(1, 'about', 'About', 'Hello, I&rsquo;m <em>Andrej.</em>')))

# ---------- Home ----------
feed = []
try:
    x = urllib.request.urlopen('https://blog.veritythink.com/feed.xml', timeout=20).read().decode()
    for it in re.findall(r'<item>(.*?)</item>', x, re.S)[:3]:
        feed.append((html.unescape(re.search(r'<title>(.*?)</title>', it, re.S).group(1)), re.search(r'<link>(.*?)</link>', it).group(1),
                     re.search(r'<pubDate>(.*?)</pubDate>', it).group(1)[5:16]))
except Exception as e: print('feed fetch failed', e)
cards = ''.join(f'<a class="postCard" href="{esc(l)}"><small>{esc(d)}</small><b>{esc(t)}</b></a>' for t, l, d in feed)
feat = [d for d in recs if d['Featured'].upper() == 'TRUE']
shelf = [(slug_for(d), d['Title']) for d in (feat + [x for x in recs if x not in feat])]
shelf = [(s, ti) for s, ti in shelf if cmap.get(s)][:5]
FALLBACK_PILLS = ''.join(f'<a href="{u}">{t}</a>' for t,u in [('The Situation Room','https://workshop.veritythink.com/situation-room/'),('Humanitarian AI Jobs Over Time','https://workshop.veritythink.com/ai-jobs/'),('Flight price monitoring','https://workshop.veritythink.com/flight-watch/'),('Swimming Map','https://workshop.veritythink.com/swimming/'),('Humanitarian Key Figure Extraction','https://workshop.veritythink.com/key-figure-extraction/')])
covers = ''.join(f'<a href="papers/{s}/"><img src="{urllib.parse.quote(cmap[s])}" alt="{esc(ti)}" loading="lazy"></a>' for s, ti in shelf)
home = ('<main>'
 '<section class="band" id="blog" style="border-top:0"><div class="in"><p class="eyebrow sans">The blog</p><h2>Thinking out loud.</h2><p class="sub">Humanitarian ideas, technology and possibility. Notes and essays since 2011, now a few clicks from here.</p>'
 f'<div class="postGrid" id="posts">{cards}</div><a class="btn p sans" href="https://blog.veritythink.com/">Read the blog &rarr;</a></div></section>'
 '<section class="band mist" id="papers"><div class="in"><p class="eyebrow sans">The Reading Room</p><h2>Good questions age well.</h2><p class="sub">51 papers and reports I have authored or co-authored, on technology, information and humanitarian action. Each one has its own page with the original description, the authors and the paper itself.</p>'
 f'<div class="covers">{covers}</div><a class="btn p sans" href="papers/">Enter the Reading Room &rarr;</a></div></section>'
 '<section class="band dark" id="workshop"><div class="in"><p class="eyebrow sans">The Workshop</p><h2>Small sites. Big curiosity.</h2><p class="sub">What happens when an idea can become something you can actually click, starting with a WhatsApp message? A growing collection of small sites, useful tools and experiments, built with my Instinct Agent.</p>'
 '<div class="pills" id="wsPills">'+FALLBACK_PILLS+'</div>'
 '<a class="btn p sans" href="https://workshop.veritythink.com/">Open the Workshop &rarr;</a></div></section>'
 '<section class="band" id="about"><div class="in twocol"><div><p class="eyebrow sans">About</p><h2>Hello, I&rsquo;m Andrej.</h2></div><div><p>I am a digital humanitarian, AI strategist and disaster responder with over 20 years of experience in international organizations. My work connects emerging technology with the practical realities of humanitarian response.</p><p><a class="btn p sans" href="about/">More about me &rarr;</a> &nbsp; <a class="btn g sans" style="border-color:#17181e;color:#17181e" href="contact/">Get in touch</a></p></div></div></section>'
 '</main>')
hero = ('<header class="hero"><div aria-hidden="true" class="orb"></div>' + nav(0, 'home') +
 '<div class="heroLayout"><div class="heroText"><p class="eyebrow sans">Andrej Verity</p><h1 class="big">Humanitarian ideas. <em>Technology.</em> Possibility.</h1>'
 '<p class="lede">Writing, papers and experiments on how technology meets the practical realities of humanitarian response. Read, explore, and if something sparks an idea, let&rsquo;s start working.</p>'
 '<div class="cta sans"><a class="btn p" href="#blog">Start reading &darr;</a><a class="btn g" href="contact/">Get in touch</a></div></div></div></header>'
 '<div aria-hidden="true" class="ticker sans"><div>Blog  &bull;  Reading Room  &bull;  Workshop  &bull;  About  &bull;  Blog  &bull;  Reading Room  &bull;  Workshop  &bull;  About  &bull;  Blog  &bull;  Reading Room  &bull;  Workshop  &bull;  About  &bull;  </div></div>')

pills = ("<script>fetch('https://docs.google.com/spreadsheets/d/e/2PACX-1vQVtdbSc09089D-KjpwY4M0SNSwhtGzjnvCcByS4VaCC5CJKxGB4KyRVuFSfiu09iwZjoN4zrYFEauj/pub?gid=990643714&single=true&output=csv').then(r=>r.text()).then(t=>{"
 "const rows=[];let row=[],f='',q=false;for(let i=0;i<t.length;i++){const c=t[i];if(q){if(c=='\"'){if(t[i+1]=='\"'){f+='\"';i++}else q=false}else f+=c}else if(c=='\"')q=true;else if(c==','){row.push(f);f=''}else if(c=='\\n'){row.push(f);rows.push(row);row=[];f=''}else if(c!='\\r')f+=c}"
 "if(f||row.length){row.push(f);rows.push(row)}"
 "const sel=rows.slice(1).filter(r=>/^(true|yes|x)$/i.test((r[6]||'').trim())&&r[0]&&r[3]).sort((a,b)=>(parseFloat(a[7])||999)-(parseFloat(b[7])||999));"
 "if(!sel.length)return;const box=document.getElementById('wsPills');box.innerHTML='';sel.forEach(r=>{const a=document.createElement('a');a.href=r[3];a.textContent=r[0];box.appendChild(a)})}).catch(()=>{})</script>")
live = ("<script>fetch('https://blog.veritythink.com/feed.xml').then(r=>r.text()).then(x=>{const d=new DOMParser().parseFromString(x,'text/xml');"
        "const items=[...d.querySelectorAll('item')].slice(0,3);if(!items.length)return;const box=document.getElementById('posts');box.replaceChildren(...items.map(i=>{"
        "const a=document.createElement('a');a.className='postCard';a.href=i.querySelector('link').textContent;const s=document.createElement('small');"
        "s.textContent=new Date(i.querySelector('pubDate').textContent).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});"
        "const b=document.createElement('b');b.textContent=i.querySelector('title').textContent;a.append(s,b);return a}))}).catch(()=>{})</script>")
wr(f'{OUT}/index.html', shell('verity\u2022think | Andrej Verity', 'Humanitarian ideas. Technology. Possibility. Writing, papers and experiments by Andrej Verity.', 0, 'home', home + live + pills, hero=hero))

# ---------- redirect stubs for old URLs ----------
def stub(old, new):
    depth = len(old.strip('/').split('/'))
    r = '../' * depth
    target = new if new.startswith('http') else r + new
    wr(f'{OUT}/{old.strip("/")}/index.html', f'<!DOCTYPE html><meta charset="utf-8"><meta name="robots" content="noindex"><title>Moved</title>'
       f'<link rel="canonical" href="{esc(target if new.startswith("http") else SITE + "/" + new)}"><meta http-equiv="refresh" content="0; url={esc(target)}">'
       f'<p>This page has moved to <a href="{esc(target)}">{esc(target if new.startswith("http") else "/" + new)}</a>.</p>')
for s in slugset: stub(s, f'papers/{s}/')
stub('home', ''); stub('workshop', 'https://workshop.veritythink.com/'); stub('swimming', 'https://workshop.veritythink.com/swimming/')
stub('whats-in-a-name', 'about/whats-in-a-name/')
for n in range(2, 11): stub(f'page/{n}', 'papers/')
print('done')

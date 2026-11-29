"""Rebuilds about/index.html from content/about.json, keeping the page header, menu and footer as they are."""
import html, json, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SITE = 'https://veritythink.com/'
def rel(h):
    """Links to this site become relative from /about/ so they work in preview and live."""
    h = re.sub(r'href="https?://(?:www\.)?veritythink\.com/([^"]*)"', lambda m: 'href="../%s"' % m.group(1) if m.group(1) else 'href="../"', h)
    return h
def url(u):
    return ('../' + u[len(SITE):] if u.startswith(SITE) and len(u) > len(SITE) else '../' if u == SITE else u)
def e(s): return html.escape(s, quote=True)
def ext(u):
    u = url(u)
    return ' target="_blank" rel="noopener noreferrer"' if u.startswith('http') else ''

d = json.load(open(os.path.join(ROOT, 'content', 'about.json'), encoding='utf-8'))
S = d['sections']; L = d['links']
intro = ''.join('<p>%s</p>' % rel(p) for p in S[0]['paras'])
q = S[1]['paras']
quote = '<blockquote>%s<small>%s</small></blockquote>' % (re.sub(r'<[^>]+>', '', q[0]) if q else '', re.sub(r'<[^>]+>', '', q[1]) if len(q) > 1 else '')
cards = ''.join('<div class="postCard"><small>%s</small><b>%s</b></div>' % (e(c['label']), e(c['text'])) if not c['link'] else
                '<a class="postCard" href="%s"%s><small>%s</small><b>%s</b></a>' % (e(url(c['link'])), ext(c['link']), e(c['label']), e(c['text'])) for c in d['cards'])
name = ''.join('<p>%s</p>' % rel(p) for p in S[2]['paras'])
beyond = ''.join('<p>%s</p>' % rel(p) for p in S[3]['paras'])
close_title = re.sub(r'<[^>]+>', '', S[4]['title'])
close = ''.join('<p class="sub">%s</p>' % rel(p) for p in S[4]['paras'][:1]) + ''.join('<p>%s</p>' % rel(p) for p in S[4]['paras'][1:])
def btn(k, cls, style=''):
    l = L[k]; return '<a class="btn %s sans" href="%s"%s>%s</a>' % (cls, e(url(l['url'])), ext(l['url']), e(l['text']))
main = ('<main><section class="band" style="border-top:0"><div class="in twocol"><div>%s</div>%s</div></section>'
        '<section class="band mist"><div class="in"><h2>What I work on</h2><div class="postGrid">%s</div></div></section>'
        '<section class="band"><div class="in twocol"><div><h2>%s</h2>%s<p>%s</p></div><div><h2>%s</h2>%s</div></div></section>'
        '<section class="band dark"><div class="in"><h2>%s</h2>%s<p>%s &nbsp; %s</p></div></section></main>') % (
    intro, quote, cards, e(S[2]['title']), name, btn('name_story', 'p'), e(S[3]['title']), beyond,
    e(close_title), close, btn('contact', 'p'), btn('linkedin', 'g'))
p = os.path.join(ROOT, 'about', 'index.html')
h = open(p, encoding='utf-8').read()
new = re.sub(r'<main>.*?</main>', lambda m: main, h, count=1, flags=re.S)
if new != h:
    open(p, 'w', encoding='utf-8').write(new); print('about/index.html updated')
else:
    print('about/index.html unchanged')

#!/usr/bin/env python3
"""Writes Open Graph and Twitter tags into each page listed in tools/social_cards.json. Safe to re-run.
To add a page: add an entry there, put its 1200x630 card image at the listed address, and run this from anywhere."""
import html, json, os, re
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OLD = re.compile(r'[ \t]*<meta\b(?=[^>]*\b(?:property|name)=["\'](?:og|twitter):)[^>]*>\n?', re.I)
changed = 0
for page, c in json.load(open(os.path.join(ROOT, 'tools', 'social_cards.json'), encoding='utf-8')).items():
    path = os.path.join(ROOT, page)
    s = open(path, encoding='utf-8', newline='').read()
    head, sep, rest = s.partition('</head>')
    if not sep:  # the small "Moved" redirect stubs have no </head>
        head, sep, rest = s.partition('<p>')
    if not sep:
        print('nowhere to put tags, skipped:', page); continue
    e = lambda k: html.escape(c[k], quote=True)
    tags = [('property', 'og:type', e('type')), ('property', 'og:site_name', e('site')), ('property', 'og:title', e('title')),
            ('property', 'og:description', e('desc')), ('property', 'og:url', e('url')), ('property', 'og:image', e('image')),
            ('property', 'og:image:width', '1200'), ('property', 'og:image:height', '630'), ('property', 'og:image:alt', e('alt')),
            ('name', 'twitter:card', 'summary_large_image'), ('name', 'twitter:title', e('title')),
            ('name', 'twitter:description', e('desc')), ('name', 'twitter:image', e('image')), ('name', 'twitter:image:alt', e('alt'))]
    block = ''.join('<meta %s="%s" content="%s">' % t for t in tags)
    if not re.search(r'<meta\b[^>]*name=["\']description["\']', head, re.I):
        block = '<meta name="description" content="%s">' % e('desc') + block
    new = OLD.sub('', head) + block + sep + rest
    if new != s:
        open(path, 'w', encoding='utf-8', newline='').write(new); changed += 1
print('pages updated:', changed)

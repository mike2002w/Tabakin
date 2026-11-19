#!/usr/bin/env python3
"""Rebuild llms-full.txt (plain-text copy of every page, for AI assistants) from the HTML pages.
Run from anywhere after changing page text:  python3 scripts/build_llms_full.py
Pages come from sitemap.xml, so a new or removed page is picked up automatically."""
import os, re, sys, html, datetime
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://centralnjurogynecology.com/'
FIRST = ['', 'about.html', 'conditions.html', 'treatments.html', 'publications.html', 'faq.html', 'insurance.html', 'reviews.html']
LAST = ['appointments.html']
SOURCE_HOSTS = ('pubmed.ncbi.nlm.nih.gov', 'doi.org', 'www.voicesforpfd.org', 'www.yourpelvicfloor.org',
                'www.niddk.nih.gov', 'www.acog.org', 'my.clevelandclinic.org')
SKIP = {'script', 'style', 'svg', 'form', 'iframe', 'noscript', 'select'}
BLOCK = {'h1', 'h2', 'h3', 'h4', 'p', 'li', 'summary', 'div', 'section', 'ul', 'ol', 'details', 'table', 'tr',
         'button', 'main', 'br', 'blockquote'}
PREFIX = {'h1': '# ', 'h2': '## ', 'h3': '### ', 'h4': '#### ', 'li': '- ', 'summary': '### '}
LABEL_SPANS = ('hub-title', 'service-link-title', 'qf-label')
DROP_SPANS = ('hub-more',)
CARD_LINKS = ('btn', 'hub-card', 'service-link', 'nf-card', 'inline-cta-phone')


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.buf, self.prefix = [], [], ''
        self.skip, self.stack, self.links = 0, [], []

    def flush(self):
        text = re.sub(r'\s+', ' ', ''.join(self.buf)).strip()
        text = re.sub(r'\s+([.,;:])', r'\1', text)
        text = re.sub(r'([?!.])\.(\s|$)', r'\1\2', text)
        if text and text != '>':
            self.lines.append(self.prefix + text)
        self.buf, self.prefix = [], ''

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get('class') or ''
        if tag in SKIP:
            self.skip += 1
            return
        if self.skip:
            return
        if tag == 'span':
            kind = ('drop' if any(c in cls for c in DROP_SPANS) else 'label' if any(c in cls for c in LABEL_SPANS)
                    else 'title' if 'pub-title' in cls else '')
            self.stack.append(kind)
            if kind == 'drop':
                self.skip += 1
            return
        if tag == 'a':
            href = a.get('href') or ''
            host = re.sub(r'^https?://', '', href).split('/')[0]
            self.links.append(href if host in SOURCE_HOSTS else '')
            if any(c in cls.split() for c in CARD_LINKS):
                self.flush()
            return
        if tag in BLOCK:
            self.flush()
            self.prefix = PREFIX.get(tag, '')

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if tag == 'span':
            kind = self.stack.pop() if self.stack else ''
            if kind == 'drop':
                self.skip = max(0, self.skip - 1)
            elif not self.skip:
                self.buf.append(': ' if kind == 'label' else '. ' if kind == 'title' else ' ')
            return
        if self.skip:
            return
        if tag == 'a':
            href = self.links.pop() if self.links else ''
            if href:
                self.buf.append(f' ({href})')
            return
        if tag == 'th':
            self.buf.append(': ')
        elif tag == 'td':
            self.buf.append(' ')
        elif tag in BLOCK:
            self.flush()

    def handle_data(self, data):
        if not self.skip:
            self.buf.append(data)


def page_text(name):
    src = open(os.path.join(ROOT, name or 'index.html'), encoding='utf-8').read()
    title = html.unescape(re.search(r'<title>(.*?)</title>', src, re.S).group(1).strip())
    desc = re.search(r'<meta name="description" content="([^"]*)"', src)
    m = re.search(r'<main\b.*?</main>', src, re.S)
    main = m.group(0) if m else src[src.index('</nav>'):src.index('<footer')]   # the homepage has no <main>
    main = re.sub(r'<!--.*?-->', '', main, flags=re.S)
    p = Page()
    p.feed(main)
    p.flush()
    out, prev = [], None
    for line in p.lines:
        if line != prev:
            out.append(line)
        prev = line
    head = f'## {title}\nURL: {SITE}{name}\n'
    if desc:
        head += f'\n> {html.unescape(desc.group(1))}\n'
    return head + '\n' + '\n\n'.join(out) + '\n'


def main():
    sitemap = open(os.path.join(ROOT, 'sitemap.xml'), encoding='utf-8').read()
    urls = [u[len(SITE):] for u in re.findall(r'<loc>([^<]+)</loc>', sitemap)]
    middle = [u for u in urls if u not in FIRST and u not in LAST]
    order = [u for u in FIRST if u in urls] + middle + [u for u in LAST if u in urls]
    today = datetime.date.today().isoformat()
    parts = ['# Central NJ Urogynecology: full site text for AI assistants\n\n'
             'Dr. Alexandra Tabakin, MD, urologist and fellowship-trained urogynecologist, Rutgers Robert Wood Johnson '
             'Medical School, New Brunswick, NJ. Phone 732-235-7775. '
             f'Generated from the live pages on {today}; the pages themselves are canonical.\n']
    parts += [page_text(u) for u in order]
    text = '\n\n---\n\n'.join(parts)
    if chr(0x2014) in text:
        sys.exit('long dash found in page text; fix the page first')
    open(os.path.join(ROOT, 'llms-full.txt'), 'w', encoding='utf-8').write(text)
    print(f'llms-full.txt: {len(order)} pages, {len(text) // 1024} KB')


if __name__ == '__main__':
    main()

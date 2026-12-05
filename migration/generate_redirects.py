#!/usr/bin/env python3
"""Prepare GitHub Pages HTML redirects; this script never publishes anything.

Run --verify-targets before applying an overlay to an old site's built artifact.
GitHub Pages serves these as HTML redirects, not HTTP 301 responses.
"""
import argparse
import concurrent.futures
import csv
import html
import json
from pathlib import Path
import subprocess
from urllib.parse import unquote, urlsplit

LOCAL_DATA_PREFIXES = ('/instructor/sessioni/', '/instructor/importa/', '/instructor/revisione/', '/instructor/ai/', '/instructor/professional-suite/')

def needs_local_data_access(repo, relative):
    return repo in ('oiko', 'restaurant-manager') or (repo == 'risto-lab' and
        (relative == 'instructor/' or any(('/' + relative).startswith(prefix) for prefix in LOCAL_DATA_PREFIXES)))

def document(target):
    safe = html.escape(target, quote=True)
    js = json.dumps(target).replace('<', '\\u003c')
    return ('<!doctype html><html lang="it"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>MarceloJFC · Nuovo indirizzo</title>'
        '<link rel="canonical" href="' + safe + '">'
        '<meta http-equiv="refresh" content="0;url=' + safe + '">'
        '</head><body><main><h1>Il sito si è trasferito</h1>'
        '<p><a href="' + safe + '">Continua sul nuovo sito MarceloJFC</a></p>'
        '</main><script>const destination=new URL(' + js + ');'
        'destination.search=location.search;destination.hash=location.hash;'
        'location.replace(destination.href);</script></body></html>')

def load_rows(path):
    with path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    if not rows or len({r['old_url'] for r in rows}) != len(rows):
        raise ValueError('Missing or duplicated source URLs')
    for row in rows:
        old, new = urlsplit(row['old_url']), urlsplit(row['new_url'])
        if old.netloc != 'manzo8b.github.io' or new.netloc != 'marcelojfc.github.io' or new.scheme != 'https':
            raise ValueError('Unexpected URL scope')
    return rows

def verify(row):
    result = subprocess.run(['curl', '-sS', '-L', '--max-time', '20', '-o', '/dev/null',
        '-w', '%{http_code}\t%{url_effective}', row['new_url']], capture_output=True, text=True)
    return row['new_url'], result.returncode == 0 and result.stdout == '200\t' + row['new_url']

def generate(rows, output):
    written, held = [], []
    for row in rows:
        old = urlsplit(row['old_url'])
        old_repo, _, relative = old.path.lstrip('/').partition('/')
        if needs_local_data_access(old_repo, relative):
            held.append(row)
            continue
        relative = unquote(relative)
        if '..' in Path(relative).parts or Path(relative).is_absolute():
            raise ValueError('Unsafe output path')
        filename = relative if relative.endswith('.html') else relative.rstrip('/') + '/index.html'
        target = output / old_repo / filename.lstrip('/')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(document(row['new_url']), encoding='utf-8')
        written.append(row)
    (output / 'redirect-manifest.json').write_text(json.dumps({
        'prepared_only': True, 'http_301': False,
        'html_redirect_count': len(written), 'held_for_local_data_backup': held,
        'warning': 'Overlay only after all new targets are live. Preserve old assets and local-data app entrypoints.'
    }, ensure_ascii=False, indent=2))
    return len(written), len(held)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--map', type=Path, default=Path(__file__).with_name('redirect-map.csv'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify-targets', action='store_true')
    args = parser.parse_args()
    rows = load_rows(args.map)
    if args.verify_targets:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            failures = [url for url, ok in pool.map(verify, rows) if not ok]
        if failures:
            raise SystemExit('Activation blocked: ' + str(len(failures)) + ' targets are not ready')
    count, held = generate(rows, args.output)
    print(json.dumps({'prepared_html_redirects': count, 'held_for_local_data': held,
        'targets_verified': args.verify_targets, 'published': False}))

if __name__ == '__main__':
    main()

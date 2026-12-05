#!/usr/bin/env python3
"""Apply reviewed redirects only to a freshly built legacy site. Keep local apps."""
import argparse
import concurrent.futures
import html
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from generate_redirects import document, load_rows, needs_local_data_access, verify

DATA_ROUTES = (
    'instructor/sessioni/', 'instructor/importa/', 'instructor/revisione/',
    'instructor/ai/', 'instructor/aula/', 'instructor/professional-suite/',
    'instructor/recipe-manager/', 'instructor/food-cost-calculator/',
    'instructor/supplier-manager/', 'instructor/menu-engineering-dashboard/',
    'instructor/menu-engineering/matrice-allergeni/',
)

def notice(text, target):
    safe = html.escape(target, quote=True)
    banner = ('<aside data-migration-notice="marcelojfc" role="note" '
        'style="position:relative;z-index:5;display:block;padding:18px 24px;'
        'background:#eef6ff;color:#172a42;border-bottom:1px solid #b7cce3;'
        'font:15px/1.6 system-ui,sans-serif">'
        '<strong>Nuovo indirizzo: marcelojfc.</strong> '
        'Questa versione resta disponibile per recuperare i dati salvati in questo browser. '
        'Prima di cambiare indirizzo, usa le funzioni Esporta / Importa disponibili nell’app. '
        'I dati locali non vengono trasferiti automaticamente. '
        '<a style="color:#174b94;text-decoration:underline" href="' + safe + '">Apri la nuova versione ↗</a></aside>')
    text = re.sub(r'<link\b(?=[^>]*\brel=["\']canonical["\'])[^>]*>', '', text, flags=re.I)
    text = re.sub(r'<meta\b(?=[^>]*\bname=["\']robots["\'])[^>]*>', '', text, flags=re.I)
    text = re.sub(r'</head>', '<link rel="canonical" href="' + safe + '"><meta name="robots" content="noindex,follow"></head>', text, count=1, flags=re.I)
    return re.sub(r'(<body\b[^>]*>)', lambda m: m.group(1) + banner, text, count=1, flags=re.I)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--map', type=Path, default=Path(__file__).with_name('redirect-map.csv'))
    parser.add_argument('--verify-targets', action='store_true')
    args = parser.parse_args()
    site = args.site.resolve()
    if not (site / 'index.html').is_file():
        raise SystemExit('Missing complete original website; overlay refused')
    rows = [r for r in load_rows(args.map) if urlsplit(r['old_url']).path.split('/')[1] == args.repository]
    if not rows:
        raise SystemExit('Repository is outside the reviewed migration map')
    if args.verify_targets:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            failures = [url for url, ok in pool.map(verify, rows) if not ok]
        if failures:
            raise SystemExit('Targets not ready: ' + json.dumps(failures))
    redirected, retained = [], []
    for row in rows:
        relative = unquote(urlsplit(row['old_url']).path.lstrip('/').partition('/')[2])
        filename = relative if relative.endswith('.html') else relative.rstrip('/') + '/index.html'
        path = (site / filename.lstrip('/')).resolve()
        if not path.is_relative_to(site) or not path.is_file():
            raise SystemExit('Original route is missing or unsafe: ' + relative)
        if needs_local_data_access(args.repository, relative):
            path.write_text(notice(path.read_text(), row['new_url']))
            retained.append(relative)
        else:
            path.write_text(document(row['new_url']))
            redirected.append(relative)
    if args.repository == 'risto-lab':
        for path in (site / 'instructor').rglob('*.html'):
            relative = path.relative_to(site).as_posix().removesuffix('index.html')
            if any(relative.startswith(prefix) for prefix in DATA_ROUTES) and relative not in retained:
                original = path.read_text()
                if 'location.replace(destination.href)' not in original:
                    path.write_text(notice(original, 'https://marcelojfc.github.io/risto-lab/' + relative))
                    retained.append(relative)
    result = {'repository': args.repository, 'html_redirects': len(redirected),
        'retained_local_app_routes': retained, 'http_301': False,
        'target_verification': args.verify_targets, 'assets_preserved': True}
    (site / 'migration-status.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))

if __name__ == '__main__':
    main()

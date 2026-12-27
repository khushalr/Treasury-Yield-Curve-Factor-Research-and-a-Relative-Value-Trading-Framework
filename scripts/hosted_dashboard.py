"""Build a static Tenor site with an embedded fallback and a public JSON feed."""
import argparse
import json
from pathlib import Path

from scripts.public_snapshot import public_data
from src.desk.feeds import latest
from src.desk.report import HERE


def build_site(folder, output):
    data = public_data(folder)
    html = (HERE / 'index.html').read_text(encoding='utf-8')
    html = html.replace("default-src 'none';", "default-src 'none'; connect-src https://raw.githubusercontent.com;")
    html = html.replace('<div id="controls">', '<p id="sync" class="notice" role="status">Checking for updated market data…</p><div id="controls">')
    html = html.replace("/*desk.js*/", (HERE / 'hosted.js').read_text(encoding='utf-8'))
    for filename in ('desk.css', 'desk.js'):
        html = html.replace('/*'+filename+'*/', (HERE / filename).read_text(encoding='utf-8'))
    html = html.replace('This portable file stays fixed until you rebuild and reopen it.',
                        'Reload to retrieve the latest validated public snapshot. Imported quotes stay in this tab.')
    html = html.replace('/*DATA*/', json.dumps(data, separators=(',', ':'), allow_nan=False).replace('<', r'\u003c'))
    output.mkdir(parents=True, exist_ok=True)
    (output / 'index.html').write_text(html, encoding='utf-8')


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path('market'))
    p.add_argument('--output', type=Path, default=Path('reports/hosted'))
    args = p.parse_args()
    build_site(latest(args.root), args.output)

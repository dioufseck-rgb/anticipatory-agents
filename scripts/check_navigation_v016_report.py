"""Check standalone report structure and identity with the exercised replay."""
from __future__ import annotations
import base64
import argparse
from collections import Counter
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


class Inspect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
        self.images = []
        self.network_assets = []
        self.tables = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.append(a['id'])
        if tag == 'a':
            self.links.append(a.get('href', ''))
        if tag == 'img':
            self.images.append(a)
        if tag == 'table':
            self.tables += 1
        if tag in ('script', 'img', 'iframe', 'link'):
            src = a.get('src', a.get('href', ''))
            if src and not src.startswith('data:'):
                self.network_assets.append(src)


def check(inline_path=Path('/workspace/anticipation-replay.html')):
    path = ROOT / 'results/v016/navigation-v0.16-report.html'
    source = path.read_text()
    parsed = Inspect()
    parsed.feed(source)
    duplicates = [key for key, count in Counter(parsed.ids).items() if count > 1]
    assert not duplicates, duplicates
    assert not parsed.network_assets, parsed.network_assets
    assert all(href.startswith('#') and href[1:] in parsed.ids for href in parsed.links)
    assert len(parsed.images) == 3
    expected = ['fee-gap', 'regime-bounds', 'stakes-choices']
    for img, name in zip(parsed.images, expected):
        assert img.get('alt')
        assert img['src'].startswith('data:image/png;base64,')
        actual = base64.b64decode(img['src'].split(',', 1)[1], validate=True)
        assert actual == (ROOT / f'results/v016/navigation-v0.16-{name}.png').read_bytes()
    scripts = re.findall(r'<script>([\s\S]*?)</script>', source)
    inline = Path(inline_path).read_text()
    assert scripts == re.findall(r'<script>([\s\S]*?)</script>', inline)
    assert len(scripts) == 1 and '__RESOURCE_DATA__' not in source and '[[' not in (ROOT / 'FINDINGS-v0.16.md').read_text()
    exercised = json.loads((ROOT / 'validation/v016-inline-presentation.json').read_text())
    assert len(exercised['terminals']) == 40
    assert sum(row['frames'] for row in exercised['terminals']) == 290
    assert exercised['checked_states'] == 1740
    for title in ['All 37 v0.15 decisions', 'All 32 projector ladder predictions', 'All six gap 9 live episodes',
                  'All 30 stakes episodes', 'All 672 fee-by-gap rollouts', 'All 110 controls on the new scored worlds']:
        assert title in source, title
    result = {'status': 'passed', 'bytes': path.stat().st_size,
              'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'embedded_figures': 3,
              'figure_bytes_match_visually_inspected_sources': True, 'tables': parsed.tables,
              'duplicate_ids': duplicates, 'network_assets': parsed.network_assets,
              'replay_script_identical_to_exercised_inline': True, 'live_episodes': 40, 'frames': 290,
              'exercised_frame_width_truth_combinations': exercised['checked_states'],
              'scope': 'HTML structure, embedded-source identity and the same minimal-DOM replay checks. No browser screenshot or font-layout verification.'}
    (ROOT / 'validation/v016-standalone-presentation.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inline', type=Path, default=Path('/workspace/anticipation-replay.html'))
    args = parser.parse_args()
    print(json.dumps(check(args.inline), indent=2))

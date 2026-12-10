"""Optional: cache the credited campus photographs for an offline presentation."""
import json, urllib.request
from pathlib import Path
root = Path(__file__).resolve().parents[1]
target = root / 'static/images/campus'
target.mkdir(exist_ok=True)
for ident, name, category, description, url, source, credit, ext in json.loads((root / 'data' / 'campus_photos.json').read_text(encoding='utf-8')):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': source})
        with urllib.request.urlopen(req, timeout=15) as response:
            if not response.headers.get_content_type().startswith('image/'):
                raise ValueError('Not an image response')
            content = response.read(15000001)
        if len(content) > 15000000 or not content:
            raise ValueError('Unexpected image size')
        (target / f'{ident}.{ext}').write_bytes(content)
        print('Saved:', name)
    except Exception as exc:
        print('Unavailable:', name, '—', exc)

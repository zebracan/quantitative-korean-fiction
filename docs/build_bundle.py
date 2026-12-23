# -*- coding: utf-8 -*-
"""docs/build_bundle.py: archive.json과 stories/*.txt를 로컬 file:/// 미리보기용 archive-data.js로 동기화한다."""
from __future__ import annotations

import json
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent


def main() -> None:
    archive_path = DOCS_DIR / 'archive.json'
    data = json.loads(archive_path.read_text(encoding='utf-8-sig'))
    stories_map: dict[str, str] = {}
    for post in data.get('posts', []):
        sp = DOCS_DIR / post['file']
        if not sp.is_file():
            raise FileNotFoundError(f'Missing story file: {sp}')
        stories_map[post['id']] = sp.read_text(encoding='utf-8-sig').replace('\r\n', '\n').strip()

    bundle = {'archive': data, 'stories': stories_map}
    js = '// Auto-generated offline fallback for file:/// preview. Run docs/build_bundle.py after edits.\n'
    js += 'window.ARCHIVE_BUNDLE = ' + json.dumps(bundle, ensure_ascii=False) + ';\n'
    (DOCS_DIR / 'archive-data.js').write_text(js, encoding='utf-8', newline='\n')
    print(f'BUNDLE_OK: boards={len(data.get("boards", []))}, posts={len(data.get("posts", []))}')


if __name__ == '__main__':
    main()

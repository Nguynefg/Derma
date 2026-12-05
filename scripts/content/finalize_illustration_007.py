"""Finish the reviewed seventh batch after a local execution-host interruption."""
import hashlib
import json
import runpy
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    from PIL import Image
    manifest = ROOT / 'storage/imports/illustration-batches/illustrations-missing-20261115-007.json'
    sys.argv = ['install_illustration_batch.py', str(manifest)]
    runpy.run_path(str(ROOT / 'scripts/content/install_illustration_batch.py'), run_name='__main__')
    entry = next(row for row in json.loads(manifest.read_text(encoding='utf-8')) if row['disease_id'] == '12850')
    source = Path(entry['source_file'])
    destination = ROOT / 'frontend/public/assets/library/illustrations'
    target = destination / 'disease-12850-v2.webp'
    if not target.exists():
        with Image.open(source) as picture:
            picture = picture.convert('RGB')
            picture.thumbnail((1280, 720), Image.Resampling.LANCZOS)
            picture.save(target, 'WEBP', quality=88, method=6)
    registry = ROOT / 'frontend/src/shared/data/diseaseCovers.json'
    credits = ROOT / 'frontend/public/assets/library/diseases/credits.json'
    covers = json.loads(registry.read_text(encoding='utf-8'))
    cover = next(row for row in covers if '12850' in row.get('diseaseIds', []))
    asset = '/assets/library/illustrations/' + target.name
    if cover['src'] != asset:
        backup = ROOT / 'storage/backups/illustration-replacement' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backup.mkdir(parents=True)
        for path in (registry, credits):
            shutil.copy2(path, backup / path.name)
        cover['src'] = asset
        for path in (registry, credits):
            temporary = path.with_suffix('.json.tmp')
            temporary.write_text(json.dumps(covers, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            temporary.replace(path)
    provenance = destination / (manifest.stem + '-provenance.json')
    rows = json.loads(provenance.read_text(encoding='utf-8')) if provenance.exists() else []
    rows = [row for row in rows if row['disease_id'] != '12850']
    rows.append({k: v for k, v in entry.items() if k != 'source_file'} | {'source_filename': source.name, 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'asset': target.name, 'replaced_after_visual_review': True})
    provenance.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'status': 'finalized', 'corrected_disease_id': '12850'}))


if __name__ == '__main__':
    main()

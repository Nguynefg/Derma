"""Install reviewed generated assets by disease ID. No network calls or SQL writes."""
import argparse
import csv
import hashlib
import json
import shutil
from cover_registry import write_frontend_indexes
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    from PIL import Image
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    entries = json.loads(args.manifest.read_text(encoding='utf-8'))
    inventory = ROOT / 'storage/exports/library-image-audit-20261115/all-records.csv'
    with inventory.open(encoding='utf-8-sig', newline='') as stream:
        records = {str(row['disease_id']): row for row in csv.DictReader(stream)}
    registry = ROOT / 'frontend/src/shared/data/diseaseCovers.json'
    credits = ROOT / 'frontend/public/assets/library/diseases/credits.json'
    covers = json.loads(registry.read_text(encoding='utf-8'))
    normalize = lambda value: ' '.join((value or '').lower().split())
    by_id = {str(value): cover for cover in covers for value in cover.get('diseaseIds', [])}
    by_name = {normalize(name): cover for cover in covers if not cover.get('diseaseIds') for name in cover['names']}
    destination = ROOT / 'frontend/public/assets/library/illustrations'
    destination.mkdir(parents=True, exist_ok=True)
    planned, skipped, digests = [], [], set()
    for entry in entries:
        identity = str(entry['disease_id'])
        if not identity.isascii() or not identity.isdecimal() or identity not in records:
            raise ValueError('Unknown or invalid disease ID')
        row = records[identity]
        existing = by_id.get(identity) or by_name.get(normalize(row['english_name'])) or by_name.get(normalize(row['name']))
        if existing:
            skipped.append(identity)
            continue
        target = destination / f'disease-{identity}.webp'
        if target.exists() or any(item[0] == identity for item in planned):
            raise ValueError('Duplicate target; existing assets are never overwritten')
        source = Path(entry['source_file'])
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if digest in digests:
            raise ValueError('Duplicate generated image in batch')
        digests.add(digest)
        with Image.open(source) as picture:
            picture.verify()
        planned.append((identity, row, entry, source, target, digest))
    if not planned:
        write_frontend_indexes(covers, ROOT)
        print(json.dumps({'installed': 0, 'disease_ids': [], 'skipped_existing': skipped, 'backup': None}))
        return
    backup = ROOT / 'storage/backups/illustration-replacement' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup.mkdir(parents=True)
    for path in (registry, credits):
        shutil.copy2(path, backup / path.name)
    provenance = []
    for identity, row, entry, source, target, digest in planned:
        with Image.open(source) as picture:
            picture = picture.convert('RGB')
            picture.thumbnail((1280, 720), Image.Resampling.LANCZOS)
            picture.save(target, 'WEBP', quality=88, method=6)
        covers.append({'key': f'disease-{identity}', 'diseaseIds': [identity],
                       'names': [row['english_name'], row['name']],
                       'src': f'/assets/library/illustrations/{target.name}', 'sourceUrl': '',
                       'creator': 'AI-generated illustration', 'license': 'AI-generated; conceptual educational illustration',
                       'licenseUrl': '', 'assetType': 'illustration',
                       'caption': 'Minh họa khái niệm, không phải ảnh lâm sàng.'})
        provenance.append({k: v for k, v in entry.items() if k != 'source_file'} | {'source_filename': source.name, 'source_sha256': digest, 'asset': target.name})
    for path in (registry, credits):
        temporary = path.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(covers, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        temporary.replace(path)
    write_frontend_indexes(covers, ROOT)
    (destination / (args.manifest.stem + '-provenance.json')).write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'installed': len(planned), 'disease_ids': [item[0] for item in planned], 'skipped_existing': skipped, 'backup': str(backup)}))


if __name__ == '__main__':
    main()

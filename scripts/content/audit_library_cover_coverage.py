"""Read library identifiers and verify card-cover assets; write reports only, never database rows."""
import csv
import argparse
import json
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))


def read_records():
    errors = []
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
        from app.database.connection import engine
        from sqlalchemy import text
        with engine.connect() as connection:
            rows = [dict(r) for r in connection.execute(text(
                'SELECT disease_id, slug, name, english_name FROM tbldiseases'
            )).mappings()]
        return rows, {'source': 'live_database', 'backend': engine.dialect.name}
    except Exception as error:
        errors.append({'source': 'database', 'error_type': type(error).__name__})
    for port in (8000, 8080):
        base = f'http://127.0.0.1:{port}'
        try:
            with urllib.request.urlopen(base + '/api/v1/health', timeout=2) as response:
                if json.load(response).get('status') != 'ok':
                    continue
            from read_website_library import read_live_records
            return read_live_records(base), {'source': 'live_website', 'base_url': base, 'read_failures': errors}
        except Exception as error:
            errors.append({'source': base, 'error_type': type(error).__name__})
    snapshot = ROOT / 'storage/exports/generated-illustrations/replacement-queue.json'
    previous = json.loads(snapshot.read_text(encoding='utf-8'))
    return previous['items'], {'source': 'previous_inventory_snapshot',
        'source_created_at': previous.get('source_created_at') or previous.get('created_at'),
        'read_failures': errors}


def main():
    from PIL import Image
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from-csv', type=Path, help='Recheck assets against an explicit previously exported library list')
    args = parser.parse_args()
    if args.from_csv:
        with args.from_csv.open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.DictReader(stream))
        source = {'source': 'previous_inventory_snapshot', 'inventory_file': str(args.from_csv)}
        summary_file = args.from_csv.parent / 'summary.json'
        if summary_file.exists():
            previous = json.loads(summary_file.read_text(encoding='utf-8'))
            source['source_created_at'] = previous.get('source_created_at') or previous.get('checked_at')
    else:
        rows, source = read_records()
    covers = json.loads((ROOT / 'frontend/src/shared/data/diseaseCovers.json').read_text(encoding='utf-8'))
    normalize = lambda value: ' '.join((value or '').strip().lower().split())
    by_id = {str(value): cover for cover in covers for value in cover.get('diseaseIds', [])}
    lookup = {normalize(name): cover for cover in covers if not cover.get('diseaseIds') for name in cover['names']}
    public = (ROOT / 'frontend/public').resolve()
    cache = {}
    records = []
    for row in rows:
        cover = by_id.get(str(row.get('disease_id'))) or lookup.get(normalize(row.get('english_name'))) or lookup.get(normalize(row.get('name')))
        asset = cover['src'] if cover else ''
        if asset and asset not in cache:
            path = (public / asset.lstrip('/')).resolve()
            status = 'missing_file'
            if not path.is_relative_to(public):
                status = 'invalid_path'
            elif path.is_file():
                try:
                    with Image.open(path) as picture:
                        picture.verify()
                    status = 'has_image'
                except Exception:
                    status = 'invalid_image'
            cache[asset] = status
        records.append({**{k: row.get(k, '') for k in ('disease_id', 'slug', 'name', 'english_name')},
                        'status': cache[asset] if asset else 'no_mapping',
                        'image_type': 'illustration' if asset.startswith('/assets/library/illustrations/') else 'photo' if asset else '',
                        'asset': asset, 'in_build': bool(asset and (ROOT / 'frontend/dist' / asset.lstrip('/')).is_file())})
    records.sort(key=lambda row: (str(row['name']).lower(), str(row['disease_id'])))
    counts = dict(Counter(row['status'] for row in records))
    have = [row for row in records if row['status'] == 'has_image']
    missing = [row for row in records if row['status'] != 'has_image']
    output = ROOT / 'storage/exports/library-image-audit-20261115'
    output.mkdir(parents=True, exist_ok=True)
    fields = list(records[0]) if records else ['disease_id', 'name', 'status', 'asset']
    for filename, data in [('all-records.csv', records), ('with-images.csv', have), ('without-images.csv', missing)]:
        with (output / filename).open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in data:
                safe = {k: "'" + value if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')) else value for k, value in row.items()}
                writer.writerow(safe)
    summary = {**source, 'checked_at': datetime.now(timezone.utc).isoformat(), 'total_records': len(records),
               'status_counts': counts, 'image_type_counts': dict(Counter(row['image_type'] for row in have)),
               'unique_assets_used': len({row['asset'] for row in have}),
               'with_image_but_missing_from_build': sum(not row['in_build'] for row in have),
               'registry_entries': len(covers), 'output': str(output)}
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    escape = lambda value: str(value).replace('|', '\\|').replace('\n', ' ')
    lines = ['# Danh sách thư viện có ảnh', '',
             'Ảnh đã được đối chiếu theo tên với cấu hình giao diện và mở kiểm tra file thực tế.',
             f"Nguồn danh sách: `{source['source']}`. Tổng: {len(records)}; có ảnh: {len(have)}; chưa có ảnh hợp lệ: {len(missing)}.", '']
    if source['source'] == 'previous_inventory_snapshot':
        lines += ['**Chưa đọc được dữ liệu trực tiếp. Danh sách bệnh dùng bản kiểm kê trước; file ảnh được kiểm tra ở thời điểm chạy báo cáo.**', '']
    lines += ['| ID | Tên tiếng Việt | Tên tiếng Anh | Loại ảnh |', '|---|---|---|---|']
    lines += [f"| {row['disease_id']} | {escape(row['name'])} | {escape(row['english_name'])} | {'Minh họa' if row['image_type']=='illustration' else 'Ảnh'} |" for row in have]
    (output / 'with-images.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
    print('FIRST_30_WITH_IMAGES')
    for row in have[:30]:
        print(json.dumps({k: row[k] for k in ('disease_id', 'name', 'image_type')}, ensure_ascii=False))


if __name__ == '__main__':
    main()

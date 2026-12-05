"""Prepare/resume library illustrations through the unmodified imagegen skill CLI.

prepare: rebuild missing-only jobs without spending money.
run: generate a bounded pilot (50 by default); never publish unreviewed images.
status: report files on disk; review: record an inspected ID list and install it.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / 'storage/exports/library-image-audit-20261115/all-records.csv'
WORK = ROOT / 'storage/exports/bulk-illustrations'
OUTPUT = ROOT / 'output/imagegen/library'
REGISTRY = ROOT / 'frontend/src/shared/data/diseaseCovers.json'
STYLE = ('Use case: stylized-concept. Create one distinct landscape educational health-library cover. '
         'Premium sculpted-paper gentle 3D editorial, ivory and pale lavender, violet #7450b8 accents, '
         'muted coral, soft studio light, generous crop-safe margins. No text, numbers, logo, watermark, '
         'gore or clinical photograph. This is conceptual illustration, not diagnostic evidence. ')


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def prepare():
    covers = json.loads(REGISTRY.read_text(encoding='utf-8'))
    normal = lambda s: ' '.join((s or '').lower().split())
    ids = {str(i) for c in covers for i in c.get('diseaseIds', [])}
    names = {normal(n) for c in covers if not c.get('diseaseIds') for n in c['names']}
    with INVENTORY.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    # Preserve previously hand-authored prompts where available, including interrupted batches.
    custom = {}
    for path in sorted((ROOT / 'storage/imports/illustration-batches').glob('illustrations-missing-*.json')):
        for item in json.loads(path.read_text(encoding='utf-8')):
            custom[str(item['disease_id'])] = item['prompt']
    jobs = []
    for row in rows:
        identity = str(row['disease_id'])
        if not identity.isascii() or not identity.isdecimal():
            raise ValueError('Invalid library ID')
        if identity in ids or normal(row['name']) in names or normal(row['english_name']) in names:
            continue
        title = row['english_name'] or row['name']
        prompt = STYLE + (
            f'Topic: {title}. Create an illustration relevant to this health topic. '
            'Prefer a simple organ teaching model when relevant and well established. '
            'For rare, uncertain, unspecified, genetic or postoperative conditions, show a calm '
            'specialist consultation instead of inventing precise pathological anatomy. '
            'For intimate or reproductive topics show fully clothed adult consultation only, no '
            'intimate anatomy or examination. Children are fully clothed or completely swaddled '
            'with caregiver present. No inferred cause, severity, treatment, fertility outcome '
            'or inheritance diagram. Dignified, inclusive, non-stigmatizing. '
            f'Composition: {int(identity) % 4 + 1} of four variations: frontal, side, '
            'three-quarter, or overhead. Use a fresh composition for this topic.')
        jobs.append({'disease_id': identity, 'name': title,
                     'prompt': custom.get(identity, prompt), 'reference': '',
                     'source_file': str(OUTPUT / f'disease-{identity}.png')})
    write_json(WORK / 'queue.json', jobs)
    write_json(WORK / 'inventory-source.json', {'inventory': str(INVENTORY),
               'sha256': hashlib.sha256(INVENTORY.read_bytes()).hexdigest(),
               'note': 'Previous exported inventory; not a fresh SQL snapshot.'})
    return jobs


def inspect(jobs):
    from PIL import Image
    ready, pending, invalid = [], [], []
    for job in jobs:
        source = Path(job['source_file'])
        if not source.exists():
            pending.append(job)
            continue
        try:
            with Image.open(source) as picture:
                if min(picture.size) < 256:
                    raise ValueError('Image too small')
                picture.verify()
            ready.append(job)
        except Exception:
            invalid.append(job['disease_id'])
    write_json(WORK / 'ready-for-review.json', ready)
    summary = {'remaining_library_records': len(jobs), 'generated_awaiting_review': len(ready),
               'pending_generation': len(pending), 'invalid_files': invalid,
               'checked_at': datetime.now(timezone.utc).isoformat()}
    write_json(WORK / 'status.json', summary)
    print(json.dumps(summary))
    return ready, pending, invalid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'status', 'run', 'review'])
    parser.add_argument('--limit', type=int, default=50, help='Maximum new requests for this invocation')
    parser.add_argument('--concurrency', type=int, default=3, choices=range(1, 26))
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--reviewed-ids', help='Comma-separated IDs visually inspected and approved')
    args = parser.parse_args()
    if args.limit < 1:
        parser.error('--limit must be positive')
    jobs = prepare()
    ready, pending, invalid = inspect(jobs)
    if args.action in ('prepare', 'status'):
        return 0
    if args.action == 'review':
        if not args.reviewed_ids:
            parser.error('Provide --reviewed-ids after inspecting the generated files')
        ids = set(args.reviewed_ids.split(','))
        approved = [j for j in ready if j['disease_id'] in ids]
        if {j['disease_id'] for j in approved} != ids:
            parser.error('All reviewed IDs must have valid generated files and still need covers')
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        manifest = WORK / f'reviewed-{stamp}.json'
        write_json(manifest, approved)
        return subprocess.call([sys.executable, str(ROOT / 'scripts/content/install_illustration_batch.py'),
                                str(manifest)], cwd=ROOT)
    if invalid:
        parser.error('Invalid existing images require inspection; files will not be overwritten')
    selected = pending[:args.limit]
    if not selected:
        print('No pending generation. Review existing outputs before installation.')
        return 0
    cli = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))) / 'skills/.system/imagegen/scripts/image_gen.py'
    if not cli.is_file():
        parser.error('Install the imagegen skill CLI; its source will not be modified')
    if not args.dry_run:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env', override=False)
        if not os.getenv('OPENAI_API_KEY', '').strip():
            print('OPENAI_API_KEY is missing. Set it locally in .env; never paste it in chat.', file=sys.stderr)
            return 2
        if importlib.util.find_spec('openai') is None:
            print('Install scripts/content/requirements-illustrations.txt in this Python environment.', file=sys.stderr)
            return 2
    lock = WORK / 'running.lock'
    try:
        handle = lock.open('x', encoding='utf-8')
    except FileExistsError:
        parser.error('A run lock exists. Check for an active process before removing a stale lock')
    try:
        with handle:
            handle.write(str(os.getpid()))
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        batch = WORK / f'requests-{stamp}.jsonl'
        batch.write_text(''.join(json.dumps({'prompt': j['prompt'],
                         'out': Path(j['source_file']).name}, ensure_ascii=False) + '\n'
                         for j in selected), encoding='utf-8')
        write_json(WORK / f'selection-{stamp}.json', selected)
        print(f'New requests: {len(selected)}; concurrency: {args.concurrency}; model: gpt-image-2', flush=True)
        if args.dry_run:
            # Validate with the bundled CLI's actual validators without starting
            # its Windows async loop (which needs sockets even in dry-run mode).
            spec = importlib.util.spec_from_file_location('imagegen_cli_validation', cli)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            for job in selected:
                module._validate_generate_payload({'model': 'gpt-image-2', 'n': 1,
                    'size': '1536x1024', 'quality': 'medium', 'prompt': job['prompt']})
            print(f'Validated {len(selected)} requests; no API calls made.')
            return 0
        command = [sys.executable, str(cli), 'generate-batch', '--input', str(batch),
                   '--out-dir', str(OUTPUT), '--model', 'gpt-image-2', '--size', '1536x1024',
                   '--quality', 'medium', '--output-format', 'png', '--no-augment',
                   '--concurrency', str(args.concurrency), '--max-attempts', '3', '--fail-fast']
        # The bundled CLI accepts up to 500 jobs per batch. Keep one resumable
        # file per chunk; successful outputs survive later errors or interruption.
        for offset in range(0, len(selected), 500):
            chunk = batch.with_name(f'{batch.stem}-{offset // 500 + 1}.jsonl')
            chunk.write_text(''.join(json.dumps({'prompt': j['prompt'],
                'out': Path(j['source_file']).name}, ensure_ascii=False) + '\n'
                for j in selected[offset:offset + 500]), encoding='utf-8')
            command[command.index('--input') + 1] = str(chunk)
            result = subprocess.call(command, cwd=ROOT)
            if result:
                return result
            complete, _, broken = inspect(selected[offset:offset + 500])
            if broken or len(complete) != len(selected[offset:offset + 500]):
                print('Chunk incomplete; stopped. Existing images are preserved. Run again to resume.', file=sys.stderr)
                return 1
        return 0
    finally:
        lock.unlink(missing_ok=True)
        inspect(jobs)


if __name__ == '__main__':
    raise SystemExit(main())

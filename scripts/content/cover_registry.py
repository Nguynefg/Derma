"""Write compact frontend indexes while retaining complete provenance separately."""
import json
from pathlib import Path


def write_frontend_indexes(covers: list[dict], root: Path) -> None:
    legacy, identities, overrides, photos = [], set(), {}, []
    for cover in covers:
        # Specialty covers are used by navigation, never as individual disease images.
        if cover.get('assetType') == 'group-illustration':
            continue
        ids = [str(value) for value in cover.get('diseaseIds', [])]
        if ids:
            for identity in ids:
                identities.add(identity)
                expected = f'/assets/library/illustrations/disease-{identity}.webp'
                if cover['src'] != expected:
                    overrides[identity] = cover['src']
        else:
            legacy.append({'names': cover['names'], 'src': cover['src']})
        if not cover['src'].startswith('/assets/library/illustrations/'):
            photos.append({key: cover.get(key, '') for key in
                           ('key', 'names', 'creator', 'sourceUrl', 'license', 'licenseUrl')})
    folder = root / 'frontend/src/shared/data'
    outputs = {
        'diseaseCoverIndex.json': {'legacy': legacy, 'diseaseIds': sorted(identities, key=int),
                                  'overrides': overrides},
        'diseasePhotoCredits.json': photos,
    }
    for filename, data in outputs.items():
        target = folder / filename
        temporary = target.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n',
                             encoding='utf-8')
        temporary.replace(target)


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    registry = project / 'frontend/src/shared/data/diseaseCovers.json'
    write_frontend_indexes(json.loads(registry.read_text(encoding='utf-8')), project)

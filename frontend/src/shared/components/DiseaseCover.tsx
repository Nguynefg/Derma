import { useState } from 'react';
import covers from '../data/diseaseCoverIndex.json';
import credits from '../data/diseasePhotoCredits.json';

const normalize = (value: string) => value.trim().toLocaleLowerCase('en').replace(/\s+/g, ' ');
const overrides: Record<string, string> = covers.overrides;
const coverById = new Map(
  covers.diseaseIds.map((id) => [
    id,
    {
      src: overrides[id] ?? `/assets/library/illustrations/disease-${id}.webp`,
    },
  ]),
);
const coverByName = new Map(
  covers.legacy.flatMap((cover) => cover.names.map((name) => [normalize(name), cover] as const)),
);
/** Ảnh lâm sàng thật (theo tên bệnh) được ưu tiên hơn tranh minh họa theo mã bài. */
export function findDiseaseCover(englishName?: string, name?: string, diseaseId?: string) {
  return (
    (englishName ? coverByName.get(normalize(englishName)) : undefined) ??
    (name ? coverByName.get(normalize(name)) : undefined) ??
    (diseaseId ? coverById.get(String(diseaseId)) : undefined)
  );
}

export function DiseaseCover({
  name,
  englishName,
  diseaseId,
  veil = true,
}: {
  name: string;
  englishName?: string;
  diseaseId?: string;
  /** Che mờ ảnh thật cho tới khi bấm xem: dành cho ảnh tổn thương da, không cần cho ảnh khác. */
  veil?: boolean;
}) {
  const cover = findDiseaseCover(englishName, name, diseaseId);
  const [failedSource, setFailedSource] = useState('');
  // Ảnh lâm sàng có thể gây khó chịu: che mờ cho tới khi người đọc chủ động xem.
  const [revealedSource, setRevealedSource] = useState('');
  // Shared specialty artwork is navigation decoration, never a disease-specific image.
  if (!cover || cover.src.includes('/illustrations/groups/') || failedSource === cover.src)
    return null;
  const illustration = cover.src.startsWith('/assets/library/illustrations/');
  const veiled = veil && !illustration && revealedSource !== cover.src;
  const credit = illustration
    ? undefined
    : credits.find((item) =>
        item.names.some(
          (value) =>
            normalize(value) === normalize(englishName || '') ||
            normalize(value) === normalize(name),
        ),
      );
  return (
    <figure className="disease-cover disease-detail-figure">
      <div className={'clinical-photo-frame' + (veiled ? ' veiled' : '')}>
        <img
          src={cover.src}
          alt={illustration ? `${name} — minh họa khái niệm` : name}
          loading="lazy"
          decoding="async"
          width={960}
          height={540}
          onError={() => setFailedSource(cover.src)}
        />
        {veiled && (
          <button
            type="button"
            className="clinical-photo-reveal"
            onClick={() => setRevealedSource(cover.src)}
          >
            <strong>Xem ảnh lâm sàng</strong>
            <small>Ảnh thật về tổn thương da, có thể gây khó chịu.</small>
          </button>
        )}
      </div>
      <figcaption>
        <span>
          {illustration
            ? 'Minh họa khái niệm bằng AI, không phải ảnh lâm sàng.'
            : `Ảnh tham khảo: ${name}.`}
        </span>
        {credit && (
          <span>
            {credit.creator}
            {' · '}
            <a href={credit.sourceUrl} target="_blank" rel="noreferrer">
              Nguồn ảnh
            </a>
            {credit.license && (
              <>
                {' '}
                ·{' '}
                <a href={credit.licenseUrl || credit.sourceUrl} target="_blank" rel="noreferrer">
                  {credit.license}
                </a>
              </>
            )}
          </span>
        )}
      </figcaption>
    </figure>
  );
}

import { useState } from 'react';
import covers from '../data/diseaseCoverIndex.json';
import credits from '../data/diseasePhotoCredits.json';

const normalize = (value: string) => value.trim().toLocaleLowerCase('en').replace(/\s+/g, ' ');
const ILLUSTRATIONS = '/assets/library/illustrations/';
const overrides: Record<string, string> = covers.overrides;
const coverById = new Map(
  covers.diseaseIds.map((id) => [
    id,
    {
      src: overrides[id] ?? `${ILLUSTRATIONS}disease-${id}.webp`,
    },
  ]),
);
const coverByName = new Map(
  covers.legacy.flatMap((cover) => cover.names.map((name) => [normalize(name), cover] as const)),
);
/** Bài có tranh minh họa dễ hiểu hơn ảnh chuyên môn (ảnh chụp CT, mô phổi dưới kính hiển vi). */
const PREFERRED: Record<string, string> = {
  asthma: ILLUSTRATIONS + 'asthma.webp',
  obesity: ILLUSTRATIONS + 'disease-120.webp',
};
/** Ảnh hiển vi, nội soi, X-quang, mẫu mô: người đọc phổ thông không hiểu được nên không hiện trong bài. */
const TECHNICAL = new Set([
  'coeliac disease',
  'coronary heart disease',
  'peripheral neuropathy',
  'chronic kidney disease',
  'influenza',
  'overactive thyroid',
  'underactive thyroid',
  'stomach ulcer',
  'kidney infection',
  'gastro-oesophageal reflux disease',
  'cystitis',
]);
/** Ảnh lâm sàng thật (theo tên bệnh) được ưu tiên hơn tranh minh họa theo mã bài. */
function findDiseaseCover(englishName = '', name = '', diseaseId = '') {
  const key = normalize(englishName);
  if (PREFERRED[key]) return { src: PREFERRED[key] };
  if (TECHNICAL.has(key)) return undefined;
  return coverByName.get(key) ?? coverByName.get(normalize(name)) ?? coverById.get(diseaseId);
}
export const hasDiseaseCover = (englishName?: string, name?: string, diseaseId?: string) =>
  Boolean(findDiseaseCover(englishName, name, diseaseId));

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
  const [loadedSource, setLoadedSource] = useState('');
  // Shared specialty artwork is navigation decoration, never a disease-specific image.
  if (!cover || cover.src.includes('/illustrations/groups/') || failedSource === cover.src)
    return null;
  const illustration = cover.src.startsWith(ILLUSTRATIONS);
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
      <div
        className={
          'clinical-photo-frame' +
          (veiled ? ' veiled' : loadedSource === cover.src ? '' : ' pending')
        }
      >
        <img
          src={cover.src}
          // Mỗi tranh có bản rộng 640px trong w640/ (scripts/content/make_thumbs.py), nhẹ bằng một phần năm.
          srcSet={
            illustration
              ? `${cover.src.replace(ILLUSTRATIONS, ILLUSTRATIONS + 'w640/')} 640w, ${cover.src} 1672w`
              : undefined
          }
          sizes="(max-width: 1080px) 100vw, 380px"
          alt={illustration ? `${name} — minh họa khái niệm` : name}
          loading="lazy"
          decoding="async"
          width={960}
          height={540}
          onLoad={() => setLoadedSource(cover.src)}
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

import { ArrowRight, ArrowUpRight } from 'lucide-react';
import type { Disease } from '../../../shared/types/index';
import { specialtyArtworkSrc } from '../../../shared/utils/specialtyArtwork';

// Ô Da liễu dùng tranh riêng để không lặp tranh da chung của các thẻ bài bên dưới.
const tileArtwork = (name: string) =>
  name === 'Da liễu' ? '/assets/library/illustrations/melasma.webp' : specialtyArtworkSrc(name);

type Props = {
  diseases: Disease[];
  /** [tên chuyên khoa, số bài], nhiều bài trước. */
  specialties: [string, number][];
  browse: (specialty: string) => void;
  openLibrary: () => void;
};

/** Danh sách chuyên khoa dạng chữ lớn ở trang chủ. */
export function SpecialtyIndex({ diseases, specialties, browse, openLibrary }: Props) {
  if (!specialties.length) return null;
  return (
    <section className="home4-band" aria-labelledby="home-specialties">
      <div className="home4-wrap">
        <div className="home4-head">
          <h2 id="home-specialties">
            {specialties.length} chuyên khoa,
            <br />
            một chỗ tra cứu.
          </h2>
          <button className="home4-link" onClick={openLibrary}>
            Mở thư viện <ArrowRight size={16} aria-hidden="true" />
          </button>
        </div>
        <div
          className="home4-specs"
          style={
            {
              '--rest': Math.min(Math.max(specialties.length - 5, 1), 5),
            } as React.CSSProperties
          }
        >
          {specialties.map(([name, count], i) => {
            const examples = diseases.filter((d) => d.specialty === name).slice(0, i === 0 ? 4 : 2);
            return (
              <button
                key={name}
                className={'home4-spec' + (i === 0 ? ' lead' : '')}
                onClick={() => browse(name)}
                aria-label={`${name}, ${count} bài`}
              >
                <span className="home4-spec-media" aria-hidden="true">
                  <img src={tileArtwork(name)} alt="" loading="lazy" decoding="async" />
                </span>
                <span className="home4-spec-body">
                  <span className="home4-spec-top">
                    <span className="home4-spec-num">{String(i + 1).padStart(2, '0')}</span>
                    <span className="home4-spec-count">{count} bài</span>
                  </span>
                  <strong>{name}</strong>
                  {examples.length > 0 && (
                    <span className="home4-spec-tags" aria-hidden="true">
                      {examples.map((d) => (
                        <i key={d.id}>{d.name}</i>
                      ))}
                    </span>
                  )}
                  <span className="home4-spec-go" aria-hidden="true">
                    <ArrowUpRight size={18} />
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}

import { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { useGSAP } from '@gsap/react';
import {
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  Check,
  ImagePlus,
  MessageSquareText,
  ScanLine,
  Search,
} from 'lucide-react';
import type { Disease } from '../../shared/types/index';
import { findDiseaseCover } from '../../shared/components/DiseaseCover';
import { cardImageProps, coverFor } from '../../shared/utils/specialtyArtwork';

import { SignsTile } from './components/SignsTile';
import { SpecialtyIndex } from './components/SpecialtyIndex';
import { FeaturedArticles } from './components/FeaturedArticles';

gsap.registerPlugin(useGSAP);

type Destination = 'questions' | 'symptoms' | 'images' | 'sources' | 'library';
type Props = {
  diseases: Disease[];
  symptomCount?: number;
  browse: (specialty: string) => void;
  search: (query: string) => void;
  navigate: (page: Destination) => void;
  findSymptoms: (ids: string[]) => void;
  open: (disease: Disease) => void;
  loading?: boolean;
  loadError?: string;
  retry?: () => void;
};

const FEATURED = [
  'atopic-dermatitis',
  'vitiligo',
  'hand-foot-and-mouth-disease',
  'psoriasis',
  'asthma',
  'type-2-diabetes',
];
const MODES = [
  { label: 'Tên bệnh', hint: 'Tên bệnh, ví dụ: viêm da cơ địa' },
  { label: 'Triệu chứng', hint: 'Chọn các dấu hiệu bạn đang gặp' },
  { label: 'Hình ảnh', hint: 'Tải ảnh vùng da cần xem' },
] as const;

function Counter({ value }: { value: number }) {
  return (
    <span className="home4-count" data-value={value}>
      {value}
    </span>
  );
}

export function HomePage({
  diseases,
  symptomCount,
  search,
  browse,
  navigate,
  findSymptoms,
  open,
  loading,
  loadError,
  retry,
}: Props) {
  const [query, setQuery] = useState('');
  const [mode, setMode] = useState(0);
  const root = useRef<HTMLDivElement>(null);

  // Đầu trang trong suốt trên nền tối chỉ ở trang chủ.
  useEffect(() => {
    document.body.dataset.page = 'home';
    return () => {
      delete document.body.dataset.page;
    };
  }, []);

  const counts = new Map<string, number>();
  for (const d of diseases)
    if (d.specialty) counts.set(d.specialty, (counts.get(d.specialty) || 0) + 1);
  const specialties = [...counts.entries()].sort((a, b) => b[1] - a[1]);
  const featured = FEATURED.map((slug) => diseases.find((d) => d.slug === slug))
    .filter((d): d is Disease => Boolean(d))
    .slice(0, 3);
  const topics = featured.length === 3 ? featured : diseases.slice(0, 3);
  const sample = featured[0] || diseases[0];
  // Ba bài ở phần đầu lấy từ ba chuyên khoa khác nhau để thấy thư viện không chỉ có da liễu.
  const heroPicks = ['atopic-dermatitis', 'asthma', 'type-2-diabetes']
    .map((slug) => diseases.find((d) => d.slug === slug))
    .filter((d): d is Disease => Boolean(d));
  const heroDocs = heroPicks.length === 3 ? heroPicks : topics;
  // Gợi ý "Hay được tìm": các bài nổi bật có sẵn trong thư viện, ưu tiên nhiều chuyên khoa khác nhau.
  const POPULAR = [
    'psoriasis',
    'acne',
    'atopic-dermatitis',
    'type-2-diabetes',
    'asthma',
    'gout',
    'migraine',
    'hypertension',
  ];
  const popular = POPULAR.map((slug) => diseases.find((d) => d.slug === slug))
    .filter((d): d is Disease => Boolean(d))
    .slice(0, 6);
  const scanSample = diseases.find((d) => d.slug === 'psoriasis') || sample;
  const shortPublisher = (d: Disease) =>
    (d.references?.[0]?.publisher || 'Thư viện Derma').split(' · ')[0];

  useGSAP(
    () => {
      const mm = gsap.matchMedia();
      mm.add('(prefers-reduced-motion: no-preference)', () => {
        const tl = gsap.timeline({ defaults: { ease: 'power3.out' } });
        tl.from('[data-enter]', { y: 32, autoAlpha: 0, duration: 0.9, stagger: 0.08 }).from(
          '.home4-show-card',
          { y: 60, autoAlpha: 0, duration: 1, stagger: 0.12 },
          '-=0.5',
        );
      });
    },
    { scope: root },
  );

  useGSAP(
    () => {
      if (!diseases.length) return;
      const mm = gsap.matchMedia();
      mm.add('(prefers-reduced-motion: no-preference)', () => {
        gsap.utils.toArray<HTMLElement>('.home4-count').forEach((el) => {
          const target = Number(el.dataset.value || 0);
          const box = { n: 0 };
          gsap.to(box, {
            n: target,
            duration: 1.6,
            ease: 'power3.out',
            onUpdate: () => {
              el.textContent = String(Math.round(box.n));
            },
            onComplete: () => {
              el.textContent = String(target);
            },
          });
        });
      });
    },
    {
      scope: root,
      dependencies: [diseases.length, symptomCount, specialties.length],
      revertOnUpdate: true,
    },
  );

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (mode === 0) search(query.trim());
    else navigate(mode === 1 ? 'symptoms' : 'images');
  };

  return (
    <div className="home4" ref={root}>
      {/* ---------- Phần đầu: chữ lớn ở giữa, giao diện thật của Derma bên dưới ---------- */}
      <section className="home4-hero">
        <div className="home4-glow" aria-hidden="true" />
        <div className="home4-wrap home4-hero-copy">
          <p className="home4-badge" data-enter>
            <span aria-hidden="true" />
            Thư viện sức khỏe tiếng Việt, có dẫn nguồn
          </p>
          <h1 data-enter>
            Hiểu cơ thể mình,
            <br />
            <em>từ một câu hỏi.</em>
          </h1>
          <p className="home4-lead" data-enter>
            Tra bệnh theo tên, theo dấu hiệu hoặc từ một bức ảnh. Mỗi câu trả lời dẫn về tài liệu
            gốc để bạn tự đối chiếu.
          </p>

          <div className="home4-finder" data-enter>
            <div className="home4-modes" role="tablist" aria-label="Cách tra cứu">
              <span
                className="home4-mode-pill"
                aria-hidden="true"
                style={{ transform: `translateX(${mode * 100}%)` }}
              />
              {MODES.map((m, i) => (
                <button
                  key={m.label}
                  type="button"
                  role="tab"
                  aria-selected={mode === i}
                  className={mode === i ? 'active' : ''}
                  onClick={() => setMode(i)}
                >
                  {m.label}
                </button>
              ))}
            </div>
            <form className="home4-search" role="search" onSubmit={submit}>
              {mode === 2 ? (
                <ImagePlus size={22} aria-hidden="true" />
              ) : (
                <Search size={22} aria-hidden="true" />
              )}
              {mode === 0 ? (
                <>
                  <label className="visually-hidden" htmlFor="home-search">
                    Tìm bệnh
                  </label>
                  <input
                    id="home-search"
                    value={query}
                    maxLength={300}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder={MODES[0].hint}
                  />
                </>
              ) : (
                <span className="home4-search-hint">{MODES[mode].hint}</span>
              )}
              <button className="home4-search-button">
                {mode === 0 ? 'Tìm' : mode === 1 ? 'Chọn dấu hiệu' : 'Mở kiểm tra ảnh'}
                <ArrowRight size={18} aria-hidden="true" />
              </button>
            </form>
          </div>

          {popular.length > 0 && (
            <div className="home4-popular" data-enter>
              <span>Hay được tìm:</span>
              {popular.map((d) => (
                <button key={d.id} type="button" onClick={() => open(d)}>
                  {d.name}
                </button>
              ))}
            </div>
          )}

          {diseases.length > 0 && (
            <p className="home4-stats-line" data-enter>
              <strong>
                <Counter value={diseases.length} />
              </strong>{' '}
              bài có nguồn
              {symptomCount ? (
                <>
                  <i aria-hidden="true">·</i>
                  <strong>
                    <Counter value={symptomCount} />
                  </strong>{' '}
                  dấu hiệu
                </>
              ) : null}
              <i aria-hidden="true">·</i>
              <strong>
                <Counter value={specialties.length} />
              </strong>{' '}
              chuyên khoa
            </p>
          )}
        </div>

        {heroDocs.length > 0 && (
          <div className="home4-wrap home4-show home4-docs">
            {heroDocs.map((d, i) => (
              <button
                key={d.id}
                type="button"
                className={'home4-show-card home4-doc' + (i === 0 ? ' lead' : '')}
                onClick={() => open(d)}
              >
                <img
                  {...cardImageProps(
                    coverFor(findDiseaseCover, d),
                    i === 0 ? '(min-width: 1360px) 300px, 420px' : '320px',
                  )}
                  alt=""
                  width={960}
                  height={540}
                  loading={i === 0 ? 'eager' : 'lazy'}
                  fetchPriority={i === 0 ? 'high' : 'auto'}
                  decoding="async"
                />
                <span className="home4-doc-body">
                  <span className="home4-tag">{(d.specialty || d.category).toUpperCase()}</span>
                  <strong>{d.name}</strong>
                  <small>{d.english_name}</small>
                  {i === 0 && (
                    <span className="home4-doc-sum">
                      {d.summary.length > 120 ? d.summary.slice(0, 118).trimEnd() + '…' : d.summary}
                    </span>
                  )}
                  <span className="home4-doc-meta">
                    <span>
                      <BookOpen size={13} aria-hidden="true" /> {d.references?.length || 1} nguồn ·{' '}
                      {shortPublisher(d)}
                    </span>
                    {i === 0 && <span>{d.symptoms?.length || 0} dấu hiệu</span>}
                  </span>
                </span>
              </button>
            ))}
          </div>
        )}
      </section>

      {/* ---------- Hai dải chạy ngược chiều: chuyên khoa và bài viết ---------- */}
      {specialties.length > 0 && (
        <section className="home4-ribbon" aria-label="Khám phá nhanh">
          <div className="home4-ribbon-row">
            <div className="home4-ribbon-track">
              {[0, 1].map((copy) => (
                <div className="home4-ribbon-set" key={copy} aria-hidden={copy === 1}>
                  {specialties.map(([name, count]) => (
                    <button
                      key={name}
                      tabIndex={copy === 1 ? -1 : 0}
                      className="home4-pill spec"
                      onClick={() => browse(name)}
                    >
                      <i aria-hidden="true" />
                      {name}
                      <small>{count} bài</small>
                    </button>
                  ))}
                </div>
              ))}
            </div>
          </div>
          <div className="home4-ribbon-row reverse">
            <div className="home4-ribbon-track">
              {[0, 1].map((copy) => (
                <div className="home4-ribbon-set" key={copy} aria-hidden={copy === 1}>
                  {diseases.slice(0, 16).map((d) => (
                    <button
                      key={d.id}
                      tabIndex={copy === 1 ? -1 : 0}
                      className="home4-pill"
                      onClick={() => open(d)}
                    >
                      {d.name}
                      <ArrowUpRight size={15} aria-hidden="true" />
                    </button>
                  ))}
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* ---------- Ba lối vào dạng ô bento ---------- */}
      <section className="home4-band" aria-labelledby="home-paths">
        <div className="home4-wrap">
          <div className="home4-head">
            <h2 id="home-paths">
              Ba lối vào,
              <br />
              một thư viện có nguồn.
            </h2>
            <p>Bắt đầu từ thứ bạn đang có: một cái tên, vài dấu hiệu, hay một bức ảnh.</p>
          </div>
          <div className="home4-bento">
            <SignsTile
              diseases={diseases}
              findSymptoms={findSymptoms}
              open={open}
              navigate={navigate}
            />
            <button className="home4-tile home4-tile-chat" onClick={() => navigate('questions')}>
              <span className="home4-tile-icon">
                <MessageSquareText size={22} aria-hidden="true" />
              </span>
              <span className="home4-bubbles" aria-hidden="true">
                <span className="me">Nấm da có lây không?</span>
                <span className="bot">
                  Có thể lây qua tiếp xúc trực tiếp… <sup>[1]</sup>
                </span>
              </span>
              <span className="home4-fake-input" aria-hidden="true">
                <span>Hỏi về một bệnh, ví dụ: chàm có tái phát không?</span>
                <i>
                  <ArrowUp size={16} />
                </i>
              </span>
              <span className="home4-tile-text">
                <strong>Hỏi trợ lý AI</strong>
                <small>Câu trả lời trích từ thư viện, đánh số nguồn.</small>
              </span>
            </button>
            <button className="home4-tile home4-tile-scan" onClick={() => navigate('images')}>
              <span className="home4-tile-icon">
                <ScanLine size={22} aria-hidden="true" />
              </span>
              <span className="home4-scanbox" aria-hidden="true">
                {scanSample && (
                  <img
                    {...cardImageProps(coverFor(findDiseaseCover, scanSample), '480px')}
                    alt=""
                    loading="lazy"
                    decoding="async"
                  />
                )}
                <i />
                <b>
                  <Check size={14} /> Gợi ý: nhóm bệnh vảy
                </b>
              </span>
              <span className="home4-tile-text">
                <strong>Kiểm tra ảnh da</strong>
                <small>Tham khảo nhóm bệnh từ ảnh, không thay chẩn đoán.</small>
              </span>
            </button>
          </div>
        </div>
      </section>

      {/* ---------- Chuyên khoa dạng danh sách chữ lớn ---------- */}
      <SpecialtyIndex
        diseases={diseases}
        specialties={specialties}
        browse={browse}
        openLibrary={() => search('')}
      />

      <FeaturedArticles
        topics={topics}
        loading={loading}
        loadError={loadError}
        retry={retry}
        open={open}
        openLibrary={() => search('')}
      />
    </div>
  );
}

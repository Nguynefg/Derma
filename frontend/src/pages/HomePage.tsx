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
  Stethoscope,
  X,
} from 'lucide-react';
import type { Disease, Symptom } from '../shared/types/index';
import { LoadingSkeleton } from '../shared/components/Visuals';
import { findDiseaseCover } from '../shared/components/DiseaseCover';
import { coverFor, specialtyArtworkSrc } from '../shared/utils/specialtyArtwork';
import './HomePage.css';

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

/* Mười dấu hiệu cho ô "Tra theo dấu hiệu": mỗi chuyên khoa góp dấu hiệu hay gặp nhất của nó,
   phần còn lại lấy các dấu hiệu xuất hiện nhiều nhất trong thư viện. */
function pickSigns(diseases: Disease[], limit = 10): Symptom[] {
  const freq = new Map<string, { s: Symptom; n: number }>();
  const bySpec = new Map<string, Map<string, number>>();
  for (const d of diseases) {
    for (const s of d.symptoms || []) {
      const f = freq.get(s.id) || { s, n: 0 };
      f.n += 1;
      freq.set(s.id, f);
      if (d.specialty) {
        const m = bySpec.get(d.specialty) || new Map<string, number>();
        m.set(s.id, (m.get(s.id) || 0) + 1);
        bySpec.set(d.specialty, m);
      }
    }
  }
  const picked: string[] = [];
  const specs = [...bySpec.entries()].sort((a, b) => b[1].size - a[1].size);
  for (const [, m] of specs) {
    const top = [...m.entries()].sort((a, b) => b[1] - a[1]).find(([id]) => !picked.includes(id));
    if (top && picked.length < limit) picked.push(top[0]);
  }
  for (const { s } of [...freq.values()].sort((a, b) => b.n - a.n)) {
    if (picked.length >= limit) break;
    if (!picked.includes(s.id)) picked.push(s.id);
  }
  return picked.map((id) => freq.get(id)!.s);
}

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
  const [picked, setPicked] = useState<string[]>([]);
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
  const related = featured.slice(1, 3);
  const scanSample = diseases.find((d) => d.slug === 'psoriasis') || sample;
  const signs = pickSigns(diseases);
  const hasAll = (d: Disease) => picked.every((id) => d.symptoms?.some((s) => s.id === id));
  const hasAny = (d: Disease) => picked.some((id) => d.symptoms?.some((s) => s.id === id));
  const allCount = picked.length ? diseases.filter(hasAll).length : 0;
  const anyCount = picked.length ? diseases.filter(hasAny).length : 0;
  const togglePick = (id: string) =>
    setPicked((v) => (v.includes(id) ? v.filter((x) => x !== id) : [...v, id]));
  const pickedNames = signs.filter((x) => picked.includes(x.id)).map((x) => x.name);
  // Gợi ý thử nhanh khi chưa chọn gì: chỉ dùng các cặp mà cả hai dấu hiệu đều có trong danh sách chip.
  const COMBOS = [
    ['Ngứa', 'Đau da'],
    ['Sốt', 'Ho'],
    ['Đau đầu', 'Mệt mỏi'],
    ['Đau bụng', 'Buồn nôn / nôn'],
  ];
  const byName = new Map(signs.map((x) => [x.name, x.id]));
  const combos = COMBOS.filter((names) => names.every((n) => byName.has(n)))
    .map((names) => ({ ids: names.map((n) => byName.get(n)!), label: names.join(' + ') }))
    .slice(0, 3);
  const matchOf = (d: Disease) =>
    picked.filter((id) => d.symptoms?.some((s) => s.id === id)).length;
  const previews = picked.length
    ? diseases
        .map((d) => ({ d, n: matchOf(d) }))
        .filter((x) => x.n > 0)
        .sort((a, b) => b.n - a.n || a.d.name.localeCompare(b.d.name, 'vi'))
        .slice(0, 4)
    : [];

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

          {diseases.length > 0 && (
            <dl className="home4-stats" data-enter>
              <div>
                <dt>
                  <Counter value={diseases.length} />
                </dt>
                <dd>bài có nguồn</dd>
              </div>
              {symptomCount ? (
                <div>
                  <dt>
                    <Counter value={symptomCount} />
                  </dt>
                  <dd>dấu hiệu</dd>
                </div>
              ) : null}
              <div>
                <dt>
                  <Counter value={specialties.length} />
                </dt>
                <dd>chuyên khoa</dd>
              </div>
            </dl>
          )}
        </div>

        {sample && (
          <div className="home4-wrap home4-show" aria-hidden="true">
            <div className="home4-show-card home4-show-chat">
              <div className="home4-show-top">
                <MessageSquareText size={16} /> Trợ lý AI
              </div>
              <p className="home4-q">{sample.name} là gì?</p>
              <p className="home4-a">
                {sample.summary.slice(0, 150)}
                {sample.summary.length > 150 ? '…' : ''} <sup>[1]</sup>
              </p>
              <div className="home4-src">
                <BookOpen size={14} /> [1] {sample.name} · Thư viện Derma
              </div>
            </div>
            <div className="home4-show-card home4-show-article">
              <img src={coverFor(findDiseaseCover, sample)} alt="" width={960} height={540} />
              <div>
                <span className="home4-tag">
                  {(sample.specialty || sample.category).toUpperCase()}
                </span>
                <strong>{sample.name}</strong>
                <small>{sample.english_name}</small>
              </div>
            </div>
            <div className="home4-show-card home4-show-scan">
              <div className="home4-show-top">
                <ScanLine size={16} /> Kiểm tra ảnh
              </div>
              <ol className="home4-steps">
                <li className="done">
                  <Check size={14} /> Đối chiếu ảnh tham chiếu
                </li>
                <li className="done">
                  <Check size={14} /> Mô hình ResNet-18
                </li>
                <li className="now">Gợi ý nhóm và bài liên quan</li>
              </ol>
              {related.map((d) => (
                <span key={d.id} className="home4-related">
                  {d.name} <ArrowUpRight size={14} />
                </span>
              ))}
            </div>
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
            <div className="home4-tile home4-tile-signs">
              <div className="home4-signs-head">
                <span className="home4-tile-icon">
                  <Stethoscope size={22} aria-hidden="true" />
                </span>
                <span className="home4-tile-text">
                  <strong>Tra theo dấu hiệu</strong>
                  <small>
                    Chọn một hoặc nhiều dấu hiệu bạn đang gặp, xem ngay có bao nhiêu bài liên quan.
                  </small>
                </span>
              </div>
              <div
                className={'home4-chips' + (picked.length ? '' : ' idle')}
                role="group"
                aria-label="Chọn dấu hiệu"
              >
                {signs.map((s, i) => (
                  <button
                    key={s.id}
                    type="button"
                    aria-pressed={picked.includes(s.id)}
                    className={picked.includes(s.id) ? 'on' : ''}
                    style={{ animationDelay: `${(i * 0.5) % 5}s` }}
                    onClick={() => togglePick(s.id)}
                  >
                    {picked.includes(s.id) && <Check size={15} aria-hidden="true" />}
                    {s.name}
                  </button>
                ))}
              </div>
              <div className="home4-signs-preview">
                {previews.length ? (
                  <ul>
                    {previews.map(({ d, n }) => (
                      <li key={d.id}>
                        <button type="button" onClick={() => open(d)}>
                          <span>
                            <strong>{d.name}</strong>
                            <small>{d.specialty}</small>
                          </span>
                          <em>
                            {n}/{picked.length}
                            <span className="home4-hide-m"> dấu hiệu</span>
                          </em>
                          <ArrowUpRight size={17} aria-hidden="true" />
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <div className="home4-signs-empty">
                    <p>Chưa biết bắt đầu từ đâu? Thử một cặp dấu hiệu hay gặp:</p>
                    <div>
                      {combos.map((c) => (
                        <button key={c.label} type="button" onClick={() => setPicked(c.ids)}>
                          {c.label} <ArrowRight size={15} aria-hidden="true" />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
              <div className="home4-signs-foot">
                <p className="home4-signs-result" aria-live="polite">
                  {picked.length === 0 ? (
                    'Chưa chọn dấu hiệu nào.'
                  ) : allCount > 0 ? (
                    <>
                      <b>{allCount} bài</b> có {picked.length > 1 ? 'đủ các' : ''} dấu hiệu:{' '}
                      {pickedNames.join(' + ')}
                    </>
                  ) : (
                    <>
                      Không bài nào có đủ cả {picked.length} dấu hiệu, <b>{anyCount} bài</b> có ít
                      nhất một.
                    </>
                  )}
                </p>
                <div className="home4-signs-actions">
                  {picked.length > 0 && (
                    <button
                      type="button"
                      className="home4-signs-clear"
                      onClick={() => setPicked([])}
                    >
                      <X size={15} aria-hidden="true" /> Bỏ chọn
                    </button>
                  )}
                  <button
                    type="button"
                    className="home4-signs-go"
                    onClick={() => (picked.length ? findSymptoms(picked) : navigate('symptoms'))}
                  >
                    {picked.length ? 'Xem kết quả' : 'Mở trang triệu chứng'}{' '}
                    <ArrowRight size={17} aria-hidden="true" />
                  </button>
                </div>
              </div>
            </div>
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
                    src={coverFor(findDiseaseCover, scanSample)}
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
      {specialties.length > 0 && (
        <section className="home4-band" aria-labelledby="home-specialties">
          <div className="home4-wrap">
            <div className="home4-head">
              <h2 id="home-specialties">
                {specialties.length} chuyên khoa,
                <br />
                một chỗ tra cứu.
              </h2>
              <button className="home4-link" onClick={() => search('')}>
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
                const examples = diseases
                  .filter((d) => d.specialty === name)
                  .slice(0, i === 0 ? 4 : 2);
                return (
                  <button
                    key={name}
                    className={'home4-spec' + (i === 0 ? ' lead' : '')}
                    onClick={() => browse(name)}
                    aria-label={`${name}, ${count} bài`}
                  >
                    <span className="home4-spec-media" aria-hidden="true">
                      <img src={specialtyArtworkSrc(name)} alt="" loading="lazy" decoding="async" />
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
      )}

      <section className="home4-band" aria-labelledby="home-featured">
        <div className="home4-wrap">
          <div className="home4-head">
            <h2 id="home-featured">Bài nổi bật</h2>
            <button className="home4-link" onClick={() => search('')}>
              Xem tất cả <ArrowRight size={16} aria-hidden="true" />
            </button>
          </div>
          {loading ? (
            <LoadingSkeleton />
          ) : loadError ? (
            <div className="empty" role="status">
              <p>{loadError}</p>
              <button className="button secondary" onClick={retry}>
                Tải lại bài viết
              </button>
            </div>
          ) : (
            <div className="home4-featured">
              {topics.map((d, i) => (
                <button
                  key={d.id}
                  className={'home4-article' + (i === 0 ? ' big' : '')}
                  onClick={() => open(d)}
                >
                  <span className="home4-article-media">
                    <img
                      src={coverFor(findDiseaseCover, d)}
                      alt=""
                      loading="lazy"
                      decoding="async"
                      width={960}
                      height={540}
                    />
                  </span>
                  <span className="home4-article-body">
                    <span className="home4-tag">{(d.specialty || d.category).toUpperCase()}</span>
                    <strong>{d.name}</strong>
                    <small>{d.summary}</small>
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

import { useEffect, useRef, useState } from 'react';
import { ArrowRight, LoaderCircle, Search, SlidersHorizontal } from 'lucide-react';
import { cachedGet, cachedValue, prefetch } from '../../shared/api/cached';
import { libraryPresentation } from '../../shared/utils/libraryPresentation';
import { libraryArtwork } from '../../shared/utils/libraryArtwork';
import type { Disease, User } from '../../shared/types/index';
import { PageHeading } from '../../shared/components/Decor';
import { LibraryPagination } from './components/LibraryPagination';
import { SpecialtyIcon } from '../../shared/components/SpecialtyIcon';
import { SaveButton } from '../profile/components/SaveButton';
import { libraryPath, PAGE_SIZE, type LibraryResults } from './librarySearch';

const scrollMode = (): ScrollBehavior =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';

/** Vị trí trên cơ thể (khớp SITES ở backend/app/data/article_guides.py). */
const BODY_SITES = [
  ['mat', 'Mặt'],
  ['da-dau', 'Da đầu, tóc'],
  ['mieng', 'Môi, miệng'],
  ['mong', 'Móng'],
  ['tay-chan', 'Bàn tay, bàn chân'],
  ['chi', 'Tay, chân'],
  ['than', 'Thân mình'],
  ['nep-gap', 'Nếp gấp, vùng kín'],
  ['toan-than', 'Toàn thân'],
] as const;

/** Chữ cái mục lục: bỏ dấu (Á → A) nhưng giữ Đ riêng, như backend. */
const firstLetter = (name: string) => {
  const head = name.trim().charAt(0).toUpperCase().normalize('NFD').charAt(0);
  return /\p{L}/u.test(head) ? head : '#';
};

export function LibraryPage({
  initialQuery,
  initialSpecialty = '',
  all,
  open,
  openEntry,
  user,
  auth,
  toast,
}: {
  initialQuery: string;
  initialSpecialty?: string;
  all: Disease[];
  open: (d: Disease) => void;
  openEntry: (id: string) => void;
  user: User | null;
  auth: () => void;
  toast: (s: string) => void;
}) {
  const [filtersOpen, setFiltersOpen] = useState(
    () => typeof window === 'undefined' || window.matchMedia('(min-width: 761px)').matches,
  );
  const [q, setQ] = useState(initialQuery),
    [submitted, setSubmitted] = useState(initialQuery.trim());
  const [specialty, setSpecialty] = useState(initialSpecialty),
    [site, setSite] = useState(''),
    [letter, setLetter] = useState(''),
    [sort, setSort] = useState('name');
  const [page, setPage] = useState(1),
    [retry, setRetry] = useState(0),
    [error, setError] = useState('');
  const path = libraryPath({ q: submitted, specialty, site, letter, sort, page });
  const ready = cachedValue<LibraryResults>(path);
  // Đổi bộ lọc hay sang trang: giữ danh sách cũ (mờ đi) cho tới khi có kết quả, không chớp khung chờ.
  const [previous, setPrevious] = useState<LibraryResults>();
  const data = ready ?? previous;
  const busy = !ready && !error;
  const resultRef = useRef<HTMLDivElement>(null);
  // Bộ lọc có thể nằm thấp hơn kết quả: chọn xong mà đầu danh sách đã trôi lên trên thì cuộn về đó,
  // nếu không người dùng tưởng bộ lọc không có tác dụng.
  const filterKey = [specialty, site, sort].join('|');
  const lastFilter = useRef(filterKey);
  useEffect(() => {
    if (lastFilter.current === filterKey) return;
    lastFilter.current = filterKey;
    const top = resultRef.current?.getBoundingClientRect().top ?? 0;
    if (top < 72) window.scrollBy({ top: top - 96, behavior: scrollMode() });
  }, [filterKey]);
  // Ngừng gõ một chút mới tìm. Từ khóa chưa đổi thì không làm gì: hẹn giờ lúc mới mở trang từng kéo
  // người vừa bấm sang trang 2 về lại trang 1.
  useEffect(() => {
    if (q.trim() === submitted) return;
    const timer = window.setTimeout(() => {
      setSubmitted(q.trim());
      setPage(1);
    }, 350);
    return () => window.clearTimeout(timer);
  }, [q, submitted]);
  const specialties = [...new Set(all.map((d) => d.specialty).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b, 'vi'),
  );
  const letters = [...new Set(all.map((d) => firstLetter(d.name)))].sort((a, b) =>
    a.localeCompare(b, 'vi'),
  );
  useEffect(() => {
    let active = true;
    setError('');
    cachedGet<LibraryResults>(path)
      .then((results) => {
        if (!active) return;
        setPrevious(results);
        if (page * PAGE_SIZE < results.total)
          prefetch(libraryPath({ q: submitted, specialty, site, letter, sort, page: page + 1 }));
      })
      .catch((e) => {
        if (active) setError((e as Error).message);
      });
    return () => {
      active = false;
    };
    // path đã gồm từ khóa, bộ lọc và số trang.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, retry]);
  const siteLabel = BODY_SITES.find(([key]) => key === site)?.[1] ?? '';
  const savedQuery = [submitted, specialty, siteLabel, letter].filter(Boolean).join(' · ');
  const reset = () => {
    setQ('');
    setSubmitted('');
    setSpecialty('');
    setSite('');
    setLetter('');
    setSort('name');
    setPage(1);
  };
  const turn = (next: number) => {
    setPage(next);
    resultRef.current?.scrollIntoView({
      block: 'start',
      behavior: scrollMode(),
    });
  };
  return (
    <section className="catalog-library">
      <PageHeading
        variant="library"
        title="Thư viện bệnh lý"
        description="Tìm theo tên bệnh, chuyên khoa hoặc vị trí trên cơ thể."
      />
      <form
        className="library-search"
        onSubmit={(e) => {
          e.preventDefault();
          setSubmitted(q.trim());
          setPage(1);
          setRetry((n) => n + 1);
        }}
      >
        <Search />
        <input
          aria-label="Tìm trong thư viện"
          placeholder="Tên bệnh tiếng Việt, tiếng Anh hoặc mã tra cứu…"
          maxLength={300}
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <button className="button primary">
          Tìm kiếm <ArrowRight size={16} />
        </button>
      </form>
      <div className="catalog-layout">
        <aside className="catalog-filters" aria-label="Bộ lọc thư viện">
          <details open={filtersOpen} onToggle={(e) => setFiltersOpen(e.currentTarget.open)}>
            <summary>
              <SlidersHorizontal size={17} /> Bộ lọc thư viện
            </summary>
            <p className="catalog-filter-caption">CHUYÊN KHOA</p>
            <div className="filter-row">
              {['', ...specialties].map((s) => (
                <button
                  key={s}
                  className={'filter-chip ' + (specialty === s ? 'selected' : '')}
                  aria-pressed={specialty === s}
                  onClick={() => {
                    setSpecialty(s);
                    // Vị trí trên cơ thể chỉ hiện với Da liễu: bỏ chọn khi nó bị ẩn đi.
                    if (s !== 'Da liễu') setSite('');
                    setPage(1);
                  }}
                >
                  {s || 'Tất cả chuyên khoa'}
                </button>
              ))}
            </div>
            {specialty === 'Da liễu' && (
              <>
                <p className="catalog-filter-caption">VỊ TRÍ TRÊN CƠ THỂ</p>
                <div className="filter-row">
                  {BODY_SITES.map(([key, label]) => (
                    <button
                      key={key}
                      className={'filter-chip ' + (site === key ? 'selected' : '')}
                      aria-pressed={site === key}
                      onClick={() => {
                        setSite(site === key ? '' : key);
                        setPage(1);
                      }}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </>
            )}
            {savedQuery && (
              <button className="text-button" onClick={reset}>
                Xóa bộ lọc
              </button>
            )}
          </details>
        </aside>
        <section className="catalog-results" aria-label="Nội dung thư viện">
          <div
            className="results-heading library-result-heading"
            ref={resultRef}
            role="status"
            aria-live="polite"
            aria-atomic="true"
          >
            <p>
              {error ? (
                'Tra cứu chưa hoàn tất'
              ) : !data ? (
                'Đang tìm…'
              ) : (
                <>
                  <strong>{data.total.toLocaleString('vi-VN')}</strong>{' '}
                  {data.searchable_icd ? 'bài viết' : 'nội dung trong thư viện'}
                  {data.total > 0 && (
                    <small className="range-label">
                      {' '}
                      · Hiển thị {(page - 1) * PAGE_SIZE + 1}–
                      {Math.min(page * PAGE_SIZE, data.total)}
                    </small>
                  )}
                </>
              )}
              {!error && data?.searchable_icd ? (
                <small className="library-icd-hint">
                  Tìm theo tên bệnh để tra thêm {data.searchable_icd.toLocaleString('vi-VN')} mục
                  theo danh mục ICD-11.
                </small>
              ) : null}
            </p>
            <label className="library-sort">
              Sắp xếp
              <select
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value);
                  setPage(1);
                }}
              >
                <option value="name">Tên A–Z</option>
                <option value="updated">Mới cập nhật</option>
              </select>
            </label>
          </div>
          <nav className="library-letters" aria-label="Mục lục bài viết theo chữ cái">
            {letters.map((l) => (
              <button
                key={l}
                aria-pressed={letter === l}
                onClick={() => {
                  setLetter(letter === l ? '' : l);
                  setPage(1);
                }}
              >
                {l}
              </button>
            ))}
          </nav>
          {error ? (
            <div className="inline-note error">
              {error}
              <button className="button secondary" onClick={() => setRetry((n) => n + 1)}>
                Thử lại
              </button>
            </div>
          ) : !data ? (
            <div className="loading-state">
              <LoaderCircle className="spin" />
              Đang tìm trong thư viện…
            </div>
          ) : data.items.length ? (
            <>
              <div className="unified-library-grid" aria-busy={busy}>
                {data.items.map((d) => {
                  const presentation = libraryPresentation(d);
                  const artwork = libraryArtwork(d, presentation.category);
                  return (
                    <article
                      className={`unified-library-card library-card-${artwork.theme}`}
                      key={d.id}
                      aria-labelledby={`library-title-${d.id}`}
                    >
                      <SpecialtyIcon name={artwork.label} />
                      <div className="library-card-body">
                        <span className="library-card-group" title={artwork.groupTitle}>
                          {presentation.supplemental ? presentation.label : artwork.label}
                        </span>
                        {presentation.scientificName && (
                          <small className="muted">Tên theo danh pháp quốc tế</small>
                        )}
                        <button
                          className={`unified-card-title${d.title.split(/\s+/).some((word) => word.length > 32) ? ' library-card-long-title' : ''}`}
                          id={`library-title-${d.id}`}
                          title={presentation.title}
                          onClick={() => (d.article ? open(d.article) : openEntry(d.id))}
                        >
                          {presentation.title}
                        </button>
                        <p
                          className={
                            presentation.summaryPending ? 'library-card-pending' : undefined
                          }
                        >
                          {presentation.summary}
                        </p>
                        {presentation.summaryPending && !presentation.supplemental && (
                          <small className="muted">Chưa có bài tổng quan</small>
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>
              {/* Lưu tra cứu: chỉ khi có từ khóa hoặc bộ lọc, đặt sau kết quả để không lẫn với nút đổi kiểu xem. */}
              {savedQuery && (
                <div className="library-save-row">
                  <p>Muốn xem lại sau? Lưu tra cứu này vào lịch sử của bạn.</p>
                  <SaveButton
                    user={user}
                    auth={auth}
                    toast={toast}
                    mode="keyword"
                    query={savedQuery}
                    items={data.items
                      .filter((item) => item.type === 'article')
                      .map((item) => ({ id: item.id }))}
                  />
                </div>
              )}
              <LibraryPagination
                page={page}
                pageSize={PAGE_SIZE}
                total={data.total}
                onChange={turn}
              />
            </>
          ) : (
            <div className="empty">
              <Search size={32} />
              <h2>Chưa có kết quả phù hợp</h2>
              <p>
                Thử tên tiếng Việt, tiếng Anh hoặc mã phân loại. Bộ lọc dấu hiệu chỉ trả nội dung đã
                có liên kết triệu chứng.
              </p>
              <button className="button secondary" onClick={reset}>
                Xem toàn bộ thư viện
              </button>
            </div>
          )}
        </section>
      </div>
    </section>
  );
}

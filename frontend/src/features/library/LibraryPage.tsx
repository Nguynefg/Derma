import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  LoaderCircle,
  Search,
  LayoutGrid,
  List,
  SlidersHorizontal,
} from 'lucide-react';
import { api } from '../../shared/api/api';
import { libraryPresentation } from '../../shared/utils/libraryPresentation';
import { libraryArtwork } from '../../shared/utils/libraryArtwork';
import type { Disease, User } from '../../shared/types/index';
import { Heading } from '../../shared/components/Heading';
import { LibraryPagination } from './components/LibraryPagination';
import { SaveButton } from '../profile/components/SaveButton';
import { findDiseaseCover } from '../../shared/components/DiseaseCover';
import { cardImageProps, coverFor } from '../../shared/utils/specialtyArtwork';

const PHOTOS = '/assets/library/diseases/';

/**
 * Ảnh đại diện thẻ: bài biên soạn dùng ảnh thật (thư mục diseases/) nếu có, ảnh da liễu được
 * làm mờ nhẹ vì là ảnh lâm sàng. Mục tra cứu ICD và bài chưa có ảnh thật dùng tranh minh họa.
 */
const cardThumbnail = (d: { type: string; title: string; article?: Disease }) => {
  const article = { ...d.article, name: d.article?.name || d.title };
  const photo =
    d.type === 'article'
      ? findDiseaseCover(
          article.english_name,
          article.name,
          article.id ? String(article.id) : undefined,
        )
      : undefined;
  if (photo?.src.startsWith(PHOTOS))
    return { src: photo.src, clinical: article.specialty === 'Da liễu' };
  return { src: coverFor(findDiseaseCover, article), clinical: false };
};

const PAGE_SIZE = 12;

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

type Entry = {
  id: string;
  type: 'article' | 'icd';
  title: string;
  code: string | null;
  category: string;
  summary: string;
  article?: Disease;
  icd?: { chapter?: string; chapter_title?: string; group_name?: string; original_title?: string };
};
type Results = {
  items: Entry[];
  total: number;
  article_count: number;
  icd_count: number;
  /** Chỉ có khi danh sách mặc định gồm bài viết: số mục tra cứu tìm/lọc được thêm. */
  searchable_icd?: number | null;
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
    [submitted, setSubmitted] = useState(initialQuery);
  const [specialty, setSpecialty] = useState(initialSpecialty),
    [category, setCategory] = useState(''),
    [symptom, setSymptom] = useState(''),
    [site, setSite] = useState(''),
    [letter, setLetter] = useState(''),
    [sort, setSort] = useState('name');
  // Máy tính: lưới thẻ có ảnh; điện thoại: danh sách có ảnh nhỏ.
  const [view, setView] = useState<'cards' | 'list'>(() =>
    typeof window !== 'undefined' && window.matchMedia('(min-width: 761px)').matches
      ? 'cards'
      : 'list',
  );
  const [page, setPage] = useState(1),
    [retry, setRetry] = useState(0),
    [busy, setBusy] = useState(true),
    [error, setError] = useState('');
  const [data, setData] = useState<Results>({
    items: [],
    total: 0,
    article_count: 0,
    icd_count: 0,
  });
  const [chapters, setChapters] = useState<{ code: string; title: string }[]>([]);
  const resultRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    setQ(initialQuery);
    setSubmitted(initialQuery.trim());
    setPage(1);
  }, [initialQuery]);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSubmitted(q.trim());
      setPage(1);
    }, 350);
    return () => window.clearTimeout(timer);
  }, [q]);
  const chapter = category.startsWith('chapter:')
    ? category.slice('chapter:'.length)
    : symptom === 'chapter:21'
      ? '21'
      : '';
  const categoryFilter = category.startsWith('chapter:') ? '' : category;
  const symptomFilter = symptom.startsWith('chapter:') ? '' : symptom;
  const specialties = [...new Set(all.map((d) => d.specialty).filter(Boolean))].sort((a, b) =>
    a.localeCompare(b, 'vi'),
  );
  const categories = [
    ...new Set(all.filter((d) => !specialty || d.specialty === specialty).map((d) => d.category)),
  ].sort((a, b) => a.localeCompare(b, 'vi'));
  const letters = [...new Set(all.map((d) => firstLetter(d.name)))].sort((a, b) =>
    a.localeCompare(b, 'vi'),
  );
  const symptoms = [...new Map(all.flatMap((d) => d.symptoms).map((s) => [s.id, s])).values()].sort(
    (a, b) => a.name.localeCompare(b.name, 'vi'),
  );
  useEffect(() => {
    const c = new AbortController();
    api<{ chapters: { code: string; title: string }[] }>('/icd/summary', { signal: c.signal })
      .then((r) => {
        if (!c.signal.aborted) setChapters(r.chapters);
      })
      .catch(() => {});
    return () => c.abort();
  }, []);
  useEffect(() => {
    const c = new AbortController();
    setBusy(true);
    setError('');
    api<Results>(
      '/library/search?' +
        new URLSearchParams({
          q: submitted,
          content_type: 'all',
          specialty,
          category: categoryFilter,
          symptom: symptomFilter,
          chapter,
          site,
          letter,
          sort,
          page: String(page),
          page_size: String(PAGE_SIZE),
        }),
      { signal: c.signal },
    )
      .then((r) => {
        if (!c.signal.aborted) setData(r);
      })
      .catch((e) => {
        if (!c.signal.aborted)
          setError(
            e.message === 'Not Found'
              ? 'Máy chủ chưa tải thư viện mới. Vui lòng khởi động lại web.'
              : e.message,
          );
      })
      .finally(() => {
        if (!c.signal.aborted) setBusy(false);
      });
    return () => c.abort();
  }, [
    submitted,
    specialty,
    categoryFilter,
    symptomFilter,
    chapter,
    site,
    letter,
    sort,
    page,
    retry,
  ]);
  const siteLabel = BODY_SITES.find(([key]) => key === site)?.[1] ?? '';
  const savedQuery = [submitted, specialty, category, symptom, siteLabel, letter]
    .filter(Boolean)
    .join(' · ');
  const reset = () => {
    setQ('');
    setSubmitted('');
    setSpecialty('');
    setCategory('');
    setSymptom('');
    setSite('');
    setLetter('');
    setSort('name');
    setPage(1);
  };
  const turn = (next: number) => {
    setPage(next);
    resultRef.current?.scrollIntoView({
      block: 'start',
      behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
        ? 'instant'
        : 'smooth',
    });
  };
  return (
    <section className="catalog-library">
      <Heading
        eyebrow="THƯ VIỆN SỨC KHỎE"
        title="Thư viện bệnh lý"
        description="Thông tin sức khỏe, được trình bày rõ ràng. Tra cứu theo tên, chuyên khoa hoặc dấu hiệu bạn quan tâm."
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
                    setCategory('');
                    setSymptom('');
                    // Bộ lọc vị trí chỉ hiện với Da liễu: bỏ chọn khi nó bị ẩn đi.
                    if (s && s !== 'Da liễu') setSite('');
                    setPage(1);
                  }}
                >
                  {s || 'Tất cả chuyên khoa'}
                </button>
              ))}
            </div>
            {(!specialty || specialty === 'Da liễu') && (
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
            <div className="management-toolbar library-tools">
              <label>
                Nhóm bệnh
                <select
                  value={category.startsWith('chapter:') ? '' : category}
                  onChange={(e) => {
                    setCategory(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">Tất cả nhóm</option>
                  {categories.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Chương ICD-11
                <select
                  value={category.startsWith('chapter:') ? category : ''}
                  onChange={(e) => {
                    setCategory(e.target.value);
                    if (symptom === 'chapter:21') setSymptom('');
                    setPage(1);
                  }}
                >
                  <option value="">Tất cả chương</option>
                  {chapters
                    .filter((c) => c.code !== '21')
                    .map((c) => (
                      <option key={c.code} value={'chapter:' + c.code}>
                        {c.title}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Dấu hiệu được đề cập
                <select
                  value={symptom}
                  onChange={(e) => {
                    setSymptom(e.target.value);
                    if (e.target.value === 'chapter:21') setCategory('');
                    setPage(1);
                  }}
                >
                  <option value="">Tất cả dấu hiệu</option>
                  {chapters.some((c) => c.code === '21') && (
                    <option value="chapter:21">
                      {chapters.find((c) => c.code === '21')?.title}
                    </option>
                  )}
                  {symptoms.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Sắp xếp
                <select
                  value={sort}
                  onChange={(e) => {
                    setSort(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="name">Tên A–Z</option>
                  <option value="updated">Cập nhật gần nhất</option>
                </select>
              </label>
              <button className="text-button" onClick={reset}>
                Xóa bộ lọc
              </button>
            </div>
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
              {busy ? (
                'Đang tìm…'
              ) : error ? (
                'Tra cứu chưa hoàn tất'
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
              {!busy && !error && data.searchable_icd ? (
                <small className="library-icd-hint">
                  Tìm tên bệnh hoặc chọn bộ lọc để tra thêm{' '}
                  {data.searchable_icd.toLocaleString('vi-VN')} mục theo danh mục ICD-11.
                </small>
              ) : null}
            </p>
            <div className="catalog-view-switch" role="group" aria-label="Cách hiển thị thư viện">
              <button
                aria-label="Hiển thị dạng thẻ"
                aria-pressed={view === 'cards'}
                onClick={() => setView('cards')}
              >
                <LayoutGrid size={18} />
              </button>
              <button
                aria-label="Hiển thị dạng danh sách"
                aria-pressed={view === 'list'}
                onClick={() => setView('list')}
              >
                <List size={18} />
              </button>
            </div>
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
          ) : busy ? (
            <div className="loading-state">
              <LoaderCircle className="spin" />
              Đang tìm trong thư viện…
            </div>
          ) : data.items.length ? (
            <>
              <div className={'unified-library-grid catalog-view-' + view}>
                {data.items.map((d) => {
                  const presentation = libraryPresentation(d);
                  const artwork = libraryArtwork(d, presentation.category);
                  const thumb = cardThumbnail(d);
                  return (
                    <article
                      className={`unified-library-card library-card-${artwork.theme}`}
                      key={d.id}
                      aria-labelledby={`library-title-${d.id}`}
                    >
                      <img
                        className={'library-card-thumb' + (thumb.clinical ? ' is-clinical' : '')}
                        {...cardImageProps(thumb.src, '360px')}
                        alt=""
                        loading="lazy"
                        decoding="async"
                        width={480}
                        height={270}
                      />
                      <span className="catalog-entry-icon" aria-hidden="true">
                        <BookOpen size={22} strokeWidth={1.6} />
                      </span>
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
                        <button
                          className="library-card-link"
                          onClick={() => (d.article ? open(d.article) : openEntry(d.id))}
                        >
                          Xem thông tin <ArrowRight size={16} />
                        </button>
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

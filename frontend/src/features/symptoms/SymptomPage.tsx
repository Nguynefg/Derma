import { createPortal } from 'react-dom';
import { useEffect, useRef, useState } from 'react';
import { ChevronDown, LoaderCircle, Search, X } from 'lucide-react';
import { api } from '../../shared/api/api';
import type { Disease, Symptom, User, SearchResult } from '../../shared/types/index';
import { SaveButton } from '../profile/components/SaveButton';
import { TopicCard } from '../library/components/TopicCard';

const PAGE = 12;
/** Số dấu hiệu hiện sẵn; phần còn lại nằm sau nút "Xem tất cả". */
const COMMON = 18;

export function SymptomPage({
  symptoms,
  diseases,
  open,
  user,
  auth,
  toast,
  initialChosen = [],
}: {
  initialChosen?: string[];
  symptoms: Symptom[];
  diseases: Disease[];
  open: (d: Disease) => void;
  user: User | null;
  auth: () => void;
  toast: (s: string) => void;
}) {
  const [chosen, setChosen] = useState<string[]>(initialChosen),
    [items, setItems] = useState<Disease[] | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    [lastQuery, setLastQuery] = useState('');
  // Vài dấu hiệu phổ biến có thể ra hơn 60 bài: hiện từng đợt, bài trùng nhiều dấu hiệu đứng trước.
  const [shown, setShown] = useState(PAGE);
  const [specialty, setSpecialty] = useState('');
  const [filter, setFilter] = useState('');
  const specialties = [...new Set(symptoms.flatMap((s) => s.specialties || []))].sort((a, b) =>
    a.localeCompare(b, 'vi'),
  );
  const norm = (s: string) =>
    s
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/đ/g, 'd');
  const matching = symptoms.filter(
    (s) =>
      (!specialty || s.specialties?.includes(specialty)) && norm(s.name).includes(norm(filter)),
  );
  // Mặc định chỉ hiện các dấu hiệu được nhiều bài nhắc tới nhất (và những cái đã chọn).
  const [showAll, setShowAll] = useState(false);
  const mentions = new Map<string, number>();
  for (const d of diseases)
    for (const s of d.symptoms) mentions.set(s.id, (mentions.get(s.id) ?? 0) + 1);
  const common = new Set(
    [...symptoms]
      .sort((a, b) => (mentions.get(b.id) ?? 0) - (mentions.get(a.id) ?? 0))
      .slice(0, COMMON)
      .map((s) => s.id),
  );
  const collapsed = !showAll && !specialty && !filter.trim() && matching.length > COMMON;
  const visibleSymptoms = collapsed
    ? matching.filter((s) => common.has(s.id) || chosen.includes(s.id))
    : matching;
  const selectSpecialty = (value: string) => {
    setSpecialty(value);
    setItems(null);
    setError('');
  };
  const toggle = (id: string) => {
    setChosen((v) => (v.includes(id) ? v.filter((i) => i !== id) : [...v, id]));
    setItems(null);
    setError('');
  };
  const submit = async () => {
    setBusy(true);
    setError('');
    try {
      const r = await api<SearchResult>('/search/symptoms', {
        method: 'POST',
        body: JSON.stringify({
          symptoms: chosen.map((id) => ({ id, presence: 'present' })),
          specialty,
        }),
      });
      setItems(r.items);
      setShown(PAGE);
      setLastQuery(
        symptoms
          .filter((s) => chosen.includes(s.id))
          .map((s) => s.name)
          .join(', '),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  // Thanh ghim đáy (điện thoại) ẩn đi khi nút tìm chính đang hiện trên màn hình.
  // Thanh được gắn vào <body> vì khung trang có hiệu ứng chuyển động làm hỏng position: fixed.
  const searchButtonRef = useRef<HTMLButtonElement>(null);
  const [searchButtonVisible, setSearchButtonVisible] = useState(false);
  useEffect(() => {
    const el = searchButtonRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(([entry]) =>
      setSearchButtonVisible(entry.isIntersecting),
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  // Tìm rồi cuộn tới phần kết quả (trên điện thoại kết quả nằm dưới cả danh sách dấu hiệu).
  const searchAndShow = () =>
    submit().then(() => {
      window.setTimeout(() => {
        const target =
          document.querySelector('.results-section') || document.getElementById('symptom-explorer');
        target?.scrollIntoView({
          behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
            ? 'instant'
            : 'smooth',
          block: 'start',
        });
      }, 60);
    });
  // Mở từ trang chủ với dấu hiệu chọn sẵn: tìm ngay và cuộn tới phần kết quả.
  const autoRan = useRef(false);
  useEffect(() => {
    if (autoRan.current || !initialChosen.length) return;
    autoRan.current = true;
    void searchAndShow();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <>
      <section className="symptom-studio-hero">
        <div className="symptom-hero-copy">
          <h1>Bạn đang có dấu hiệu gì?</h1>
          <p>Chọn những dấu hiệu đang có, Derma tìm các bài viết nhắc tới chúng.</p>
        </div>
      </section>
      <div className="symptom-layout symptom-workspace">
        <section className="panel symptom-picker" id="symptom-explorer">
          <div className="symptom-filters">
            <label className="symptom-search-field">
              <Search size={20} aria-hidden="true" />
              <input
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
                placeholder="Tìm nhanh: đau đầu, ho, ngứa…"
                aria-label="Tìm dấu hiệu"
              />
              {filter && (
                <button onClick={() => setFilter('')} aria-label="Xóa từ tìm kiếm">
                  <X size={16} />
                </button>
              )}
            </label>
          </div>
          <div className="symptom-specialty-tabs" role="group" aria-label="Lọc theo chuyên khoa">
            <button
              disabled={busy}
              aria-pressed={!specialty}
              className={!specialty ? 'active' : ''}
              onClick={() => selectSpecialty('')}
            >
              Tất cả <span>{symptoms.length}</span>
            </button>
            {specialties.map((s) => (
              <button
                key={s}
                disabled={busy}
                aria-pressed={specialty === s}
                className={specialty === s ? 'active' : ''}
                onClick={() => selectSpecialty(s)}
              >
                {s}
              </button>
            ))}
          </div>
          <div className="symptom-choices" role="group" aria-label="Chọn các triệu chứng đang có">
            {visibleSymptoms.map((s) => (
              <button
                disabled={busy || (!chosen.includes(s.id) && chosen.length >= 30)}
                key={s.id}
                className={'symptom-option ' + (chosen.includes(s.id) ? 'checked' : '')}
                aria-pressed={chosen.includes(s.id)}
                onClick={() => toggle(s.id)}
              >
                <span className="symptom-choice-copy">
                  <strong>{s.name}</strong>
                </span>
              </button>
            ))}
          </div>
          {!visibleSymptoms.length && <p className="muted">Không có dấu hiệu phù hợp bộ lọc.</p>}
          {collapsed && (
            <button className="symptom-show-all" onClick={() => setShowAll(true)}>
              Xem tất cả {symptoms.length} dấu hiệu <ChevronDown size={18} aria-hidden="true" />
            </button>
          )}
          {chosen.length >= 30 && <p className="muted">Bạn đã chọn tối đa 30 dấu hiệu.</p>}
        </section>
        <aside className="symptom-summary panel" aria-label="Dấu hiệu đã chọn">
          <div className="symptom-selected-list" aria-live="polite">
            {chosen.length ? (
              <>
                {symptoms
                  .filter((s) => chosen.includes(s.id))
                  .map((s) => (
                    <button
                      key={s.id}
                      disabled={busy}
                      onClick={() => toggle(s.id)}
                      aria-label={'Bỏ chọn ' + s.name}
                    >
                      {s.name}
                      <X size={15} aria-hidden="true" />
                    </button>
                  ))}
                {chosen.length > 1 && (
                  <button
                    className="symptom-clear"
                    disabled={busy}
                    onClick={() => {
                      setChosen([]);
                      setItems(null);
                      setError('');
                    }}
                  >
                    Bỏ chọn tất cả
                  </button>
                )}
              </>
            ) : (
              <p>Chọn ít nhất một dấu hiệu.</p>
            )}
          </div>
          <button
            ref={searchButtonRef}
            className="button primary symptom-search-button"
            disabled={!chosen.length || busy}
            onClick={() => void searchAndShow()}
          >
            {busy ? <LoaderCircle className="spin" size={18} /> : <Search size={18} />}
            {busy ? 'Đang tìm kiếm…' : 'Tìm bài viết liên quan'}
          </button>
          {error && (
            <p className="error-text" role="alert">
              {error}
            </p>
          )}
        </aside>
      </div>
      {/* Điện thoại: danh sách dấu hiệu dài, nên số đã chọn và nút tìm luôn nằm sát đáy màn hình. */}
      {chosen.length > 0 &&
        !items &&
        !searchButtonVisible &&
        createPortal(
          <div className="symptom-mobile-bar">
            <span aria-live="polite">
              <strong>{chosen.length}</strong> dấu hiệu đã chọn
            </span>
            <button className="button primary" disabled={busy} onClick={() => void searchAndShow()}>
              {busy ? <LoaderCircle className="spin" size={18} /> : <Search size={18} />}
              {busy ? 'Đang tìm…' : 'Tìm bài viết'}
            </button>
          </div>,
          document.body,
        )}
      {items && (
        <section className="results-section">
          <div className="results-heading">
            <div>
              <h2>{items.length} chủ đề liên quan</h2>
              <p className="muted">
                Các bài có nhắc tới dấu hiệu bạn chọn, không phải kết luận chẩn đoán.
              </p>
            </div>
            <SaveButton
              user={user}
              auth={auth}
              toast={toast}
              mode="symptom"
              query={lastQuery}
              items={items}
            />
          </div>
          {items.length ? (
            <>
              <div className="disease-grid">
                {items.slice(0, shown).map((d) => (
                  <TopicCard key={d.id} disease={d} open={() => open(d)} />
                ))}
              </div>
              {items.length > shown && (
                <div className="symptom-more">
                  <button className="button secondary" onClick={() => setShown((n) => n + PAGE)}>
                    Xem thêm {Math.min(PAGE, items.length - shown)} bài (còn {items.length - shown})
                  </button>
                </div>
              )}
            </>
          ) : (
            <div className="empty">
              <p>Kho dữ liệu hiện tại chưa có chủ đề khớp.</p>
            </div>
          )}
        </section>
      )}
    </>
  );
}

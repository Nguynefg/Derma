import {
  ArrowRight,
  Bookmark,
  Camera,
  ExternalLink,
  Info,
  ListChecks,
  ShieldCheck,
  Stethoscope,
} from 'lucide-react';
import type { Disease } from '../../../shared/types/index';
import { useEffect } from 'react';
import { DiseaseCover } from '../../../shared/components/DiseaseCover';
import { hasLibraryContent } from '../../../shared/utils/libraryPresentation';
import { openAtSection, takePendingSection } from '../../../shared/utils/pendingSection';
import { ArticleShell, type ArticleSection } from './ArticleShell';

type Props = {
  disease: Disease;
  all: Disease[];
  saved: boolean;
  bookmarkBusy: boolean;
  toggleBookmark: () => void;
  open: (disease: Disease) => void;
  back: () => void;
  checkSymptoms: (ids: string[]) => void;
  checkImage: () => void;
};

const baseSections: ArticleSection[] = [
  { id: 'overview', label: 'Tổng quan' },
  { id: 'symptoms', label: 'Dấu hiệu' },
  { id: 'risk', label: 'Yếu tố liên quan' },
  { id: 'care', label: 'Phòng ngừa & chăm sóc' },
  { id: 'sources', label: 'Nguồn tham khảo' },
];
const guideSections: ArticleSection[] = [
  { id: 'doctor', label: 'Khi nào cần đi khám' },
  { id: 'contagion', label: 'Có lây không' },
  { id: 'confused', label: 'Dễ nhầm với' },
  { id: 'handling', label: 'Hướng xử trí thường gặp' },
];

/** "bạch biến trắng hẳn" dưới tiêu đề "Bạch biến" → "Trắng hẳn". */
// Bỏ phần tên bệnh lặp ở đầu chú thích, kể cả tên rút gọn (các chữ theo đúng thứ tự trong tên):
// "nấm chân ở kẽ ngón" (Nấm bàn chân) → "Ở kẽ ngón".
const withoutName = (hint: string, name: string) => {
  const words = hint.split(' ');
  const nameWords = name.toLowerCase().replace(/[()]/g, ' ').split(/\s+/).filter(Boolean);
  let n = 0;
  let pos = 0;
  while (n < words.length - 1) {
    const at = nameWords.indexOf(words[n].toLowerCase(), pos);
    if (at < 0) break;
    pos = at + 1;
    n++;
  }
  const rest = words.slice(n).join(' ');
  return rest.charAt(0).toUpperCase() + rest.slice(1);
};

const dateFormat = new Intl.DateTimeFormat('vi-VN', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
});

/** Trang đọc một bài bệnh lý biên soạn: /thu-vien/<tên-bài>. */
export function DiseaseArticle({
  disease,
  all,
  saved,
  bookmarkBusy,
  toggleBookmark,
  open,
  back,
  checkSymptoms,
  checkImage,
}: Props) {
  const guide = disease.guide;
  // Đến từ kết quả Kiểm tra ảnh ("So sánh trong bài"): cuộn tới phần được yêu cầu.
  useEffect(() => {
    const id = takePendingSection();
    if (!id) return;
    let done = false;
    const timer = window.setTimeout(() => {
      done = true;
      document.getElementById('article-' + id)?.scrollIntoView({ block: 'start' });
    }, 300);
    return () => {
      window.clearTimeout(timer);
      // Bài được dựng lại (đổi từ mã số sang tên bài) trước khi kịp cuộn: giữ yêu cầu cho lần sau.
      if (!done) openAtSection(id);
    };
  }, []);
  // Mục nào biên tập viên để trống thì không hiện, cả trong bài lẫn mục lục.
  const filled: Record<string, boolean> = {
    doctor: Boolean(guide?.doctor),
    contagion: Boolean(guide?.contagion),
    confused: Boolean(guide?.confused.length),
    handling: Boolean(guide?.care),
    symptoms: disease.symptoms.length > 0,
    // Câu giữ chỗ của các bài chưa biên soạn phần này.
    care:
      hasLibraryContent(disease.prevention) &&
      !disease.prevention.includes('chưa cung cấp hướng dẫn phòng ngừa'),
  };
  const sections = [
    baseSections[0],
    ...guideSections.filter((s) => filled[s.id]),
    ...baseSections.slice(1).filter((s) => filled[s.id] ?? true),
  ];
  const lookalikes = (guide?.confused ?? []).map((c) => {
    const target = all.find((d) => d.english_name === c.english_name);
    return { ...c, target, hint: target ? withoutName(c.hint, target.name) : c.hint };
  });
  const aka = (guide?.aka ?? []).filter((a) => a.toLowerCase() !== disease.name.toLowerCase());
  const publishers = [...new Set(disease.references.map((r) => r.publisher).filter(Boolean))];
  const updated = new Date(disease.updated_at);
  const related = all
    .filter((d) => d.id !== disease.id)
    .map((d) => ({
      d,
      score:
        (d.category === disease.category ? 3 : 0) +
        d.symptoms.filter((s) => disease.symptoms.some((t) => t.id === s.id)).length,
    }))
    .filter((x) => x.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 4)
    .map(({ d }) => d);

  return (
    <ArticleShell
      back={back}
      kicker={[disease.specialty, disease.category].filter(Boolean)}
      title={disease.name}
      subtitle={
        aka.length ? `${disease.english_name} · còn gọi: ${aka.join(', ')}` : disease.english_name
      }
      meta={
        <>
          {!Number.isNaN(updated.getTime()) && <span>Cập nhật {dateFormat.format(updated)}</span>}
          <span>
            {disease.review_status === 'editor_reviewed'
              ? 'Đã được biên tập'
              : 'Tóm tắt từ tài liệu nguồn'}
          </span>
          {publishers.length > 0 && <span>Nguồn: {publishers.join(', ')}</span>}
        </>
      }
      sections={sections}
      actions={
        <>
          <button
            className="button secondary article-save"
            disabled={bookmarkBusy}
            onClick={toggleBookmark}
            aria-pressed={saved}
          >
            <Bookmark size={18} fill={saved ? 'currentColor' : 'none'} />
            {bookmarkBusy ? 'Đang lưu…' : saved ? 'Đã lưu · Bỏ lưu' : 'Lưu bài viết'}
          </button>
          {disease.symptoms.length > 0 && (
            <button
              className="button secondary"
              onClick={() => checkSymptoms(disease.symptoms.map((s) => s.id))}
            >
              <ListChecks size={18} aria-hidden="true" /> Kiểm tra triệu chứng này
            </button>
          )}
          {disease.photo_supported && (
            <button className="button secondary" onClick={checkImage}>
              <Camera size={18} aria-hidden="true" /> Kiểm tra ảnh của bạn
            </button>
          )}
        </>
      }
      related={related.map((d) => ({
        key: d.id,
        title: d.name,
        caption: d.category,
        open: () => open(d),
      }))}
    >
      <DiseaseCover
        name={disease.name}
        englishName={disease.english_name}
        diseaseId={disease.id}
        veil={disease.specialty === 'Da liễu'}
      />
      <p className="article-summary">{disease.summary}</p>
      <div className="inline-note">
        <Info size={18} aria-hidden="true" />
        <span>Bản tóm tắt tham khảo, chưa thẩm định lâm sàng. Không dùng để tự chẩn đoán.</span>
      </div>
      <section className="article-section" id="article-overview">
        <h2>Tổng quan</h2>
        <p>{disease.details}</p>
        {guide && guide.sites.length > 0 && (
          <p className="article-sites">
            <span>Hay gặp ở:</span>
            {guide.sites.map((s) => (
              <span key={s.key} className="chip">
                {s.label}
              </span>
            ))}
          </p>
        )}
        {disease.icd && (
          <dl className="icd-detail-facts">
            <div>
              <dt>Nhóm bệnh</dt>
              <dd>{disease.category}</dd>
            </div>
            <div>
              <dt>Tên trong nguồn tham khảo</dt>
              <dd>{disease.icd.original_title || disease.icd.title}</dd>
            </div>
          </dl>
        )}
      </section>
      {guide && (
        <>
          {filled.doctor && (
            <section className="article-section article-warning" id="article-doctor">
              <h2>
                <Stethoscope size={19} aria-hidden="true" />
                Khi nào cần đi khám
              </h2>
              <p>{guide.doctor}</p>
            </section>
          )}
          {filled.contagion && (
            <section className="article-section" id="article-contagion">
              <h2>Có lây không</h2>
              <p>{guide.contagion}</p>
            </section>
          )}
          {filled.confused && (
            <section className="article-section" id="article-confused">
              <h2>Dễ nhầm với</h2>
              <div className="lookalike-grid">
                {lookalikes.map((c) =>
                  c.target ? (
                    <button key={c.english_name} onClick={() => open(c.target!)}>
                      <strong>{c.target.name}</strong>
                      <span>{c.hint}</span>
                      <ArrowRight size={15} aria-hidden="true" />
                    </button>
                  ) : (
                    <div key={c.english_name}>
                      <strong>{c.english_name}</strong>
                      <span>{c.hint}</span>
                    </div>
                  ),
                )}
              </div>
            </section>
          )}
          {filled.handling && (
            <section className="article-section" id="article-handling">
              <h2>Hướng xử trí thường gặp</h2>
              <p>{guide.care}</p>
              <small className="muted">
                Thông tin chung, không thay thế chỉ định của bác sĩ. Không tự dùng thuốc kê đơn.
              </small>
            </section>
          )}
        </>
      )}
      {filled.symptoms && (
        <section className="article-section" id="article-symptoms">
          <h2>Dấu hiệu được đề cập</h2>
          <div className="chips">
            {disease.symptoms.map((s) => (
              <span key={s.id} className="chip">
                {s.name}
              </span>
            ))}
          </div>
        </section>
      )}
      <section className="article-section" id="article-risk">
        <h2>Yếu tố liên quan</h2>
        <p>{disease.risk_factors}</p>
      </section>
      {filled.care && (
        <section className="article-section" id="article-care">
          <h2>Phòng ngừa & chăm sóc</h2>
          <p>{disease.prevention}</p>
        </section>
      )}
      <section className="article-section sources-box" id="article-sources">
        <h2>
          <ShieldCheck size={18} aria-hidden="true" />
          Nguồn tham khảo
        </h2>
        {disease.references.map((r) => (
          <a key={r.id} href={r.url} target="_blank" rel="noreferrer">
            <span>
              <strong>{r.title}</strong>
              <small>
                {r.publisher} · Truy cập {r.accessed_at}
              </small>
            </span>
            <ExternalLink size={17} aria-hidden="true" />
          </a>
        ))}
        {disease.icd && (
          <a href={disease.icd.source_url} target="_blank" rel="noreferrer">
            <span>
              <strong>{disease.icd.original_title || disease.icd.title}</strong>
              <small>World Health Organization · Tài liệu nguồn</small>
            </span>
            <ExternalLink size={17} aria-hidden="true" />
          </a>
        )}
      </section>
      <small className="muted article-version">Phiên bản nội dung {disease.version}</small>
    </ArticleShell>
  );
}

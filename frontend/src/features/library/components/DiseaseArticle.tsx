import {
  Activity,
  ArrowRight,
  Bookmark,
  Camera,
  ExternalLink,
  Layers,
  ListChecks,
  MapPin,
  UsersRound,
} from 'lucide-react';
import { publisherVi } from '../../../shared/utils/publisher';
import type { Disease } from '../../../shared/types/index';
import { useEffect } from 'react';
import { DiseaseCover, hasDiseaseCover } from '../../../shared/components/DiseaseCover';
import { hasLibraryContent, isGenericText } from '../../../shared/utils/libraryPresentation';
import { openAtSection, takePendingSection } from '../../../shared/utils/pendingSection';
import { ArticleShell, type ArticleSection, type Fact } from './ArticleShell';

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
  // Mục để trống, hoặc chỉ có câu chung lặp lại ở hàng loạt bài, thì không hiện.
  const care =
    hasLibraryContent(disease.prevention) && !isGenericText(disease.prevention)
      ? disease.prevention
      : '';
  const risk = isGenericText(disease.risk_factors) ? '' : disease.risk_factors;
  const sections = [
    guide?.doctor && { id: 'doctor', label: 'Khi nào cần đi khám' },
    { id: 'overview', label: 'Tổng quan' },
    guide?.confused.length && { id: 'confused', label: 'Dễ nhầm với' },
    guide?.care && { id: 'handling', label: 'Hướng xử trí thường gặp' },
    risk && { id: 'risk', label: 'Yếu tố liên quan' },
    care && { id: 'care', label: 'Phòng ngừa & chăm sóc' },
    { id: 'sources', label: 'Nguồn tham khảo' },
  ].filter(Boolean) as ArticleSection[];
  const facts = [
    disease.symptoms.length > 0 && {
      id: 'symptoms',
      icon: Activity,
      label: 'Dấu hiệu',
      value: disease.symptoms.map((s) => s.name).join(', '),
    },
    guide?.sites.length && {
      id: 'sites',
      icon: MapPin,
      label: 'Hay gặp ở',
      value: guide.sites.map((s) => s.label).join('; '),
    },
    guide?.contagion && {
      id: 'contagion',
      icon: UsersRound,
      label: 'Có lây không',
      value: guide.contagion,
    },
    { id: 'group', icon: Layers, label: 'Nhóm bệnh', value: disease.category },
  ].filter(Boolean) as Fact[];
  const lookalikes = (guide?.confused ?? []).map((c) => {
    const target = all.find((d) => d.english_name === c.english_name);
    return { ...c, target, hint: target ? withoutName(c.hint, target.name) : c.hint };
  });
  const plain = (name: string) => name.toLowerCase().replace(/^bệnh /, '');
  const aka = (guide?.aka ?? []).filter((a) => plain(a) !== plain(disease.name));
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
      title={disease.name}
      subtitle={
        aka.length ? `${disease.english_name} · còn gọi: ${aka.join(', ')}` : disease.english_name
      }
      summary={disease.summary}
      meta={
        <>
          {publishers.length > 0 && <span>Nguồn: {publishers.map(publisherVi).join(', ')}</span>}
          {!Number.isNaN(updated.getTime()) && <span>Cập nhật {dateFormat.format(updated)}</span>}
          <span>Chưa thẩm định lâm sàng, không dùng để tự chẩn đoán</span>
        </>
      }
      save={
        <button
          className="button article-save"
          disabled={bookmarkBusy}
          onClick={toggleBookmark}
          aria-pressed={saved}
        >
          <Bookmark size={18} fill={saved ? 'currentColor' : 'none'} aria-hidden="true" />
          {bookmarkBusy ? 'Đang lưu…' : saved ? 'Đã lưu · Bỏ lưu' : 'Lưu bài viết'}
        </button>
      }
      facts={facts}
      cover={
        hasDiseaseCover(disease.english_name, disease.name, disease.id) && (
          <DiseaseCover
            name={disease.name}
            englishName={disease.english_name}
            diseaseId={disease.id}
            veil={disease.specialty === 'Da liễu'}
          />
        )
      }
      sections={sections}
      actions={
        (disease.symptoms.length > 0 || disease.photo_supported) && (
          <>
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
        )
      }
      related={related.map((d) => ({
        key: d.id,
        title: d.name,
        caption: d.category,
        open: () => open(d),
      }))}
    >
      {guide?.doctor && (
        <section className="article-section article-warning" id="article-doctor">
          <h2>Khi nào cần đi khám</h2>
          <p>{guide.doctor}</p>
        </section>
      )}
      <section className="article-section" id="article-overview">
        <h2>Tổng quan</h2>
        <p>{disease.details}</p>
      </section>
      {guide && (
        <>
          {guide.confused.length > 0 && (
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
          {guide.care && (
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
      {risk && (
        <section className="article-section" id="article-risk">
          <h2>Yếu tố liên quan</h2>
          <p>{risk}</p>
        </section>
      )}
      {care && (
        <section className="article-section" id="article-care">
          <h2>Phòng ngừa & chăm sóc</h2>
          <p>{care}</p>
        </section>
      )}
      <section className="article-section sources-box" id="article-sources">
        <h2>Nguồn tham khảo</h2>
        {disease.references.map((r) => (
          <a key={r.id} href={r.url} target="_blank" rel="noreferrer">
            <span>
              <strong>{r.title}</strong>
              <small>
                {publisherVi(r.publisher)} · Truy cập {r.accessed_at.split('-').reverse().join('/')}
              </small>
            </span>
            <ExternalLink size={17} aria-hidden="true" />
          </a>
        ))}
        {disease.icd && (
          <a href={disease.icd.source_url} target="_blank" rel="noreferrer">
            <span>
              <strong>{disease.icd.original_title || disease.icd.title}</strong>
              <small>Tổ chức Y tế Thế giới · Mục trong danh mục ICD-11</small>
            </span>
            <ExternalLink size={17} aria-hidden="true" />
          </a>
        )}
      </section>
      <small className="muted article-version">
        {disease.review_status === 'editor_reviewed'
          ? 'Bài đã được biên tập'
          : 'Tóm tắt từ tài liệu nguồn'}{' '}
        · Phiên bản {disease.version}
      </small>
    </ArticleShell>
  );
}

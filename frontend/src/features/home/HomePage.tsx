import { useState, type FormEvent } from 'react';
import {
  ArrowRight,
  BookOpen,
  Camera,
  ListChecks,
  MessageCircle,
  Search,
  type LucideIcon,
} from 'lucide-react';
import type { Disease } from '../../shared/types/index';
import { SpecialtyIcon } from '../../shared/components/SpecialtyIcon';

/** Bài gợi ý ở trang chủ kèm ảnh chụp thật (nguồn ảnh: public/assets/photos/CREDITS.md). */
const PICKS = [
  ['Atopic dermatitis', 'baby'],
  ['Asthma', 'inhaler'],
  ['High blood pressure', 'pressure'],
  ['Migraine', 'pill'],
] as const;

type Destination = 'symptoms' | 'images' | 'questions' | 'library';
const TOOLS: [Destination, LucideIcon, string, string][] = [
  ['symptoms', ListChecks, 'Tra theo dấu hiệu', 'Chọn dấu hiệu, tìm bài liên quan'],
  ['images', Camera, 'Kiểm tra ảnh da', 'Gợi ý ba nhóm bệnh để đọc thêm'],
  ['questions', MessageCircle, 'Hỏi trợ lý', 'Trả lời theo bài, có nguồn'],
  ['library', BookOpen, 'Thư viện', 'Bài viết và danh mục ICD-11'],
];

type Props = {
  diseases: Disease[];
  browse: (specialty: string) => void;
  search: (query: string) => void;
  navigate: (page: Destination) => void;
  open: (disease: Disease) => void;
  loadError?: string;
  retry?: () => void;
};

export function HomePage({ diseases, browse, search, navigate, open, loadError, retry }: Props) {
  const [query, setQuery] = useState('');
  const picks = PICKS.flatMap(([name, photo]) => {
    const disease = diseases.find((d) => d.english_name === name);
    return disease ? [{ disease, photo }] : [];
  });
  const counts = new Map<string, number>();
  for (const d of diseases)
    if (d.specialty) counts.set(d.specialty, (counts.get(d.specialty) || 0) + 1);
  const specialties = [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'vi'));

  const submit = (e: FormEvent) => {
    e.preventDefault();
    search(query.trim());
  };

  return (
    <div className="home" aria-busy={!diseases.length && !loadError}>
      <section className="home-top">
        <img
          src="/assets/photos/street.webp"
          width={1200}
          height={800}
          alt="Người đội nón lá gánh hàng dưới nắng"
          fetchPriority="high"
        />
        <div className="home-lead">
          <h1>Tra cứu bệnh dễ hiểu, có nguồn rõ ràng</h1>
          <p>
            {diseases.length > 0 ? `${diseases.length} bài tiếng Việt` : 'Bài tiếng Việt'}, tóm tắt
            từ tài liệu y tế của Anh, Mỹ và New Zealand.
          </p>
          <form role="search" onSubmit={submit}>
            <Search size={21} aria-hidden="true" />
            <input
              aria-label="Tên bệnh"
              value={query}
              maxLength={300}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Nhập tên bệnh, ví dụ: viêm da cơ địa"
            />
            <button>Tìm</button>
          </form>
          {loadError && (
            <p className="home-error" role="alert">
              Chưa tải được thư viện. {loadError} <button onClick={retry}>Thử lại</button>
            </p>
          )}
        </div>
      </section>

      <nav className="home-tools" aria-label="Cách tra cứu">
        {TOOLS.map(([page, Icon, title, note]) => (
          <button key={page} onClick={() => navigate(page)}>
            <span className="home-tool-icon">
              <Icon size={25} strokeWidth={1.8} aria-hidden="true" />
            </span>
            <strong>{title}</strong>
            <small>{note}</small>
          </button>
        ))}
      </nav>

      <section className="home-section">
        <h2>Chuyên khoa</h2>
        <div className="home-specialties">
          {specialties.map(([name, n]) => (
            <button key={name} onClick={() => browse(name)}>
              <SpecialtyIcon name={name} size={28} />
              <strong>{name}</strong>
              <small>{n} bài</small>
            </button>
          ))}
        </div>
      </section>

      {picks.length > 0 && (
        <section className="home-section">
          <div className="home-heading">
            <h2>Bài nên đọc</h2>
            <button onClick={() => navigate('library')}>
              Xem tất cả <ArrowRight size={18} aria-hidden="true" />
            </button>
          </div>
          <div className="home-picks">
            {picks.map(({ disease, photo }) => (
              <article key={disease.id}>
                <img
                  src={`/assets/photos/${photo}.webp`}
                  width={720}
                  height={480}
                  alt=""
                  loading="lazy"
                  decoding="async"
                />
                <div>
                  <small>{disease.specialty}</small>
                  <h3>
                    <button onClick={() => open(disease)}>{disease.name}</button>
                  </h3>
                  <p>{disease.summary}</p>
                </div>
              </article>
            ))}
          </div>
          <p className="home-credit">Ảnh chụp: René DeAnda (Unsplash), rawpixel (CC0).</p>
        </section>
      )}
    </div>
  );
}

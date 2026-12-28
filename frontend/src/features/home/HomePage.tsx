import { useState, type FormEvent } from 'react';
import type { Disease } from '../../shared/types/index';

/** Bài nổi bật ở trang chủ. */
const FEATURED = 'psoriasis';

// Gợi ý phân biệt trong dữ liệu mở đầu bằng tên bệnh; ở đây tên đã đứng trước nên bỏ phần lặp.
const hintOnly = (hint: string, name: string) => {
  const short = name.replace(/\s*\(.*\)/, '').toLowerCase();
  const text = hint.toLowerCase().startsWith(short) ? hint.slice(short.length).trim() : hint;
  return text.charAt(0).toUpperCase() + text.slice(1) + (text.endsWith('.') ? '' : '.');
};

/** Nhãn lây / không lây, chỉ khi câu trong bài nói rõ; các câu lưng chừng thì không gắn nhãn. */
const contagionLabel = (text = '') =>
  /^(lây|có thể lây)/i.test(text) ? 'Có lây' : /^không lây từ/i.test(text) ? 'Không lây' : '';

type Props = {
  diseases: Disease[];
  browse: (specialty: string) => void;
  search: (query: string) => void;
  navigate: (page: 'symptoms' | 'images') => void;
  open: (disease: Disease) => void;
  loadError?: string;
  retry?: () => void;
};

export function HomePage({ diseases, browse, search, navigate, open, loadError, retry }: Props) {
  const [query, setQuery] = useState('');
  const featured = diseases.find((d) => d.slug === FEATURED);
  const similar = (featured?.guide?.confused ?? []).flatMap((c) => {
    const disease = diseases.find((d) => d.english_name === c.english_name);
    if (!disease) return [];
    const contagion = disease.guide?.contagion;
    const label = contagionLabel(contagion);
    const hint = hintOnly(c.hint, disease.name);
    return [{ disease, label, text: label === 'Có lây' ? `${hint} ${contagion}` : hint }];
  });
  // Bệnh dễ nhầm mà có lây thì xếp trước.
  similar.sort((a, b) => Number(b.label === 'Có lây') - Number(a.label === 'Có lây'));

  const counts = new Map<string, number>();
  for (const d of diseases)
    if (d.specialty) counts.set(d.specialty, (counts.get(d.specialty) || 0) + 1);
  const specialties = [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'vi'));

  const submit = (e: FormEvent) => {
    e.preventDefault();
    search(query.trim());
  };

  return (
    <div className="home">
      <section className="home-top">
        <img
          src="/assets/photos/street.webp"
          width={1200}
          height={800}
          alt="Người đội nón lá gánh hàng dưới nắng"
          fetchPriority="high"
        />
        <div className="home-lead">
          <h1>Tra bệnh bằng tiếng Việt, có nguồn để đối chiếu</h1>
          <p>
            {diseases.length > 0 ? `${diseases.length} bài tóm tắt` : 'Tóm tắt'} từ tài liệu y tế
            của Anh, Mỹ và New Zealand.
          </p>
          <form role="search" onSubmit={submit}>
            <input
              aria-label="Tên bệnh"
              value={query}
              maxLength={300}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Nhập tên bệnh, ví dụ: viêm da cơ địa"
            />
            <button>Tìm bệnh</button>
          </form>
          {loadError && (
            <p className="home-error" role="alert">
              Chưa tải được thư viện. {loadError} <button onClick={retry}>Thử lại</button>
            </p>
          )}
        </div>
      </section>

      {featured && (
        <section className="home-feature">
          <article>
            <img
              src="/assets/photos/hands-1200.webp"
              srcSet="/assets/photos/hands-720.webp 720w, /assets/photos/hands-1200.webp 1200w"
              sizes="(max-width: 900px) 100vw, 710px"
              width={1200}
              height={1800}
              decoding="async"
              alt="Đôi bàn tay lớn tuổi xòe ra dưới ánh sáng"
            />
            <h2>{featured.name} có lây không?</h2>
            <p>
              {featured.guide?.contagion} {featured.summary}
            </p>
            <button className="home-link" onClick={() => open(featured)}>
              Đọc bài {featured.name}
            </button>
          </article>
          {similar.length > 0 && (
            <div className="home-similar">
              <h2>Dễ nhầm với {featured.name.toLowerCase()}</h2>
              <ul>
                {similar.map(({ disease, label, text }) => (
                  <li key={disease.id}>
                    {label && (
                      <small className={label === 'Có lây' ? 'spreads' : ''}>{label}</small>
                    )}
                    <h3>
                      <button onClick={() => open(disease)}>{disease.name}</button>
                    </h3>
                    <p>{text}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      <section className="home-ways" aria-label="Cách tra cứu khác">
        <div>
          <img src="/assets/photos/palm.webp" alt="" loading="lazy" decoding="async" />
          <div>
            <h3>Tra theo dấu hiệu</h3>
            <p>Chọn dấu hiệu đang có, tìm bài nhắc tới chúng.</p>
            <button className="home-link" onClick={() => navigate('symptoms')}>
              Chọn dấu hiệu
            </button>
          </div>
        </div>
        <div>
          <img src="/assets/photos/freckles.webp" alt="" loading="lazy" decoding="async" />
          <div>
            <h3>Kiểm tra ảnh vùng da</h3>
            <p>Gửi ảnh, nhận ba nhóm bệnh có thể phù hợp để đọc thêm.</p>
            <button className="home-link" onClick={() => navigate('images')}>
              Gửi ảnh
            </button>
          </div>
        </div>
      </section>

      <section className="home-all">
        <h2>Tất cả chuyên khoa</h2>
        <ul>
          {specialties.map(([name, n]) => (
            <li key={name}>
              <button onClick={() => browse(name)}>
                <span>{name}</span>
                <small>{n} bài</small>
              </button>
            </li>
          ))}
        </ul>
        <p>Ảnh chụp: René DeAnda, A. C., Di Nè!, Olga Thelavart (Unsplash).</p>
      </section>
    </div>
  );
}

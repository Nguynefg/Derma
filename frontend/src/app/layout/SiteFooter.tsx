import { ArrowRight } from 'lucide-react';
import type { Disease, Page, User } from '../../shared/types/index';

type Props = {
  /** Trang đang xem: không hiện nút dẫn về chính trang đó. */
  current: Page | null;
  diseases: Disease[];
  user: User | null;
  isAdmin: boolean;
  openPage: (page: Page) => void;
  openLibrary: () => void;
  browseSpecialty: (name: string) => void;
};

/** Chân trang: lời mời hỏi trợ lý, liên kết, lưu ý y tế và thông tin đồ án. */
export function SiteFooter({
  current,
  diseases,
  user,
  isAdmin,
  openPage,
  openLibrary,
  browseSpecialty,
}: Props) {
  // Năm chuyên khoa có nhiều bài nhất.
  const specialties = (() => {
    const map = new Map<string, number>();
    for (const d of diseases)
      if (d.specialty) map.set(d.specialty, (map.get(d.specialty) || 0) + 1);
    return [...map.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5);
  })();

  return (
    <footer className="site-footer derma-footer">
      {/* Đang ở trang Trợ lý thì lời mời "hỏi trợ lý" là thừa. */}
      {current !== 'questions' && (
        <div className="footer-cta">
          <p>
            <strong>Còn thắc mắc về sức khỏe?</strong> Hỏi trợ lý, câu trả lời có dẫn nguồn từ thư
            viện.
          </p>
          <div className="footer-cta-actions">
            <button className="footer-cta-main" onClick={() => openPage('questions')}>
              Hỏi trợ lý AI <ArrowRight size={17} aria-hidden="true" />
            </button>
            {current !== 'library' && (
              <button className="footer-cta-ghost" onClick={() => openLibrary()}>
                Mở thư viện
              </button>
            )}
          </div>
        </div>
      )}
      <div className="footer-inner">
        <div className="footer-intro">
          <button className="footer-brand" onClick={() => openPage('home')}>
            derma<span>.</span>
          </button>
          <p>
            Thư viện thông tin bệnh lý tiếng Việt có dẫn nguồn, kèm tra cứu theo dấu hiệu, trợ lý
            hỏi đáp và gợi ý nhóm bệnh da từ ảnh.
          </p>
        </div>
        <nav className="footer-links" aria-label="Khám phá">
          <h3>Khám phá</h3>
          <button onClick={() => openLibrary()}>Thư viện bệnh lý</button>
          <button onClick={() => openPage('symptoms')}>Tra cứu triệu chứng</button>
          <button onClick={() => openPage('questions')}>Trợ lý AI</button>
          <button onClick={() => openPage('images')}>Kiểm tra hình ảnh</button>
        </nav>
        <nav className="footer-links" aria-label="Chuyên khoa">
          <h3>Chuyên khoa</h3>
          {specialties.map(([name]) => (
            <button key={name} onClick={() => browseSpecialty(name)}>
              {name}
            </button>
          ))}
        </nav>
        <nav className="footer-links" aria-label="Về dự án">
          <h3>Về dự án</h3>
          <button onClick={() => openPage('sources')}>Nguồn tham khảo</button>
          <button onClick={() => openPage('sources')}>Cách AI hoạt động</button>
          <button onClick={() => openPage('sources')}>Miễn trừ trách nhiệm y tế</button>
          <button onClick={() => openPage('history')}>Lịch sử tra cứu</button>
          {user && <button onClick={() => openPage('profile')}>Tài khoản cá nhân</button>}
          {isAdmin && <button onClick={() => openPage('admin')}>Quản trị nội dung</button>}
        </nav>
      </div>
      <div className="footer-notice" role="note">
        <strong>Lưu ý y tế</strong>
        <div>
          <p>Thông tin trên Derma chỉ để tham khảo, không thay thế việc khám bệnh.</p>
          <p className="footer-emergency">
            Nếu khó thở, đau ngực hoặc có dấu hiệu nguy hiểm khác, hãy gọi <b>115</b> hoặc đến cơ sở
            y tế gần nhất ngay.
          </p>
        </div>
      </div>
      <div className="footer-bottom">
        <span>© {__BUILD_MONTH__.split('/')[1]} Derma</span>
        <span>Cập nhật tháng {__BUILD_MONTH__}</span>
      </div>
    </footer>
  );
}

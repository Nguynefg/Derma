import type { Page } from '../../shared/types/index';

/** Chân trang ngắn: liên kết không có ở menu chính, lưu ý y tế và bản quyền. */
export function SiteFooter({ openPage }: { openPage: (page: Page) => void }) {
  return (
    <footer className="foot">
      <div className="foot-row">
        <button className="foot-brand" onClick={() => openPage('home')}>
          derma<span>.</span>
        </button>
        <nav aria-label="Về dự án">
          <button onClick={() => openPage('sources')}>Nguồn tham khảo</button>
          <button onClick={() => openPage('sources')}>Cách AI hoạt động</button>
          <button onClick={() => openPage('sources')}>Miễn trừ trách nhiệm y tế</button>
          <button onClick={() => openPage('history')}>Lịch sử tra cứu</button>
        </nav>
      </div>
      <div className="foot-row foot-note">
        <p role="note">
          Thông tin chỉ để tham khảo, không thay thế việc khám bệnh. Nếu khó thở, đau ngực hoặc có
          dấu hiệu nguy hiểm khác, hãy gọi <strong>115</strong> hoặc đến cơ sở y tế gần nhất ngay.
        </p>
        <small>© {__BUILD_MONTH__.split('/')[1]} Derma</small>
      </div>
    </footer>
  );
}

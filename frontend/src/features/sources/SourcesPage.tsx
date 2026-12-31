import covers from '../../shared/data/diseasePhotoCredits.json';
import { ShieldCheck } from 'lucide-react';
import { PageHeading } from '../../shared/components/Decor';
import { DocumentSources } from '../library/components/DocumentSources';

export function SourcesPage() {
  return (
    <>
      <PageHeading
        variant="sources"
        title="Nguồn tham khảo"
        description="Đọc bản tóm tắt, kiểm tra tài liệu gốc và nhận biết giới hạn của thông tin."
      />
      <div className="source-intro panel">
        <ShieldCheck size={34} />
        <div>
          <h2>Thư viện có dẫn nguồn</h2>
          <p>
            Nội dung thư viện được tóm tắt từ NHS của Anh, DermNet và NIAMS thuộc Viện Y tế Quốc gia
            Hoa Kỳ (NIH). Các bản tiếng Việt chưa được chuyên gia y tế thẩm định. Kho tài liệu có
            phiên bản để truy vết đoạn nội dung được dùng.
          </p>
        </div>
      </div>
      <DocumentSources />
      <section className="panel image-source-list" aria-labelledby="image-source-title">
        <h2 id="image-source-title">Nguồn hình ảnh thư viện</h2>
        <p>
          Ảnh đã được đổi kích thước và chuyển sang WebP. Giấy phép của từng ảnh được ghi bên dưới.
        </p>
        <p>
          Thư viện cũng sử dụng ảnh minh họa tạo bằng AI; đây là hình minh họa khái niệm, không phải
          ảnh lâm sàng.
        </p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Ảnh</th>
                <th>Tác giả</th>
                <th>Nguồn</th>
                <th>Giấy phép</th>
              </tr>
            </thead>
            <tbody>
              {covers.map((cover) => (
                <tr key={cover.key}>
                  <td>{cover.names.join(' / ')}</td>
                  <td>{cover.creator}</td>
                  <td>
                    <a href={cover.sourceUrl} target="_blank" rel="noreferrer">
                      Bản gốc
                    </a>
                  </td>
                  <td>
                    <a href={cover.licenseUrl} target="_blank" rel="noreferrer">
                      {cover.license}
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <div className="panel use-guide">
        <h2>Sử dụng thư viện như thế nào?</h2>
        <div>
          <p>
            <strong>01 · Tìm chủ đề</strong>Nhập câu hỏi hoặc chọn dấu hiệu bạn quan tâm.
          </p>
          <p>
            <strong>02 · Đọc cùng nguồn</strong>Xem đoạn nội dung và mở tài liệu gốc để đối chiếu.
          </p>
          <p>
            <strong>03 · Trao đổi khi cần</strong>Thông tin tham khảo không xác nhận tình trạng sức
            khỏe của bạn.
          </p>
          <p>
            <strong>04 · Khi nào dùng Gemini</strong>Câu hỏi và nội dung trò chuyện chỉ được gửi tới
            Google Gemini khi thư viện chưa có câu trả lời. Ảnh chỉ được gửi khi bạn cho phép.
          </p>
        </div>
      </div>
    </>
  );
}

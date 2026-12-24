import { openAtSection } from '../../../shared/utils/pendingSection';
import { useEffect, useState } from 'react';
import { ArrowRight, Camera, Crop, Info, Sparkles, Stethoscope } from 'lucide-react';
import { Reply, type ImageChatContext } from '../../assistant/components/AssistantChat';
import type { User } from '../../../shared/types/index';
import { SaveButton } from '../../profile/components/SaveButton';
import { formatImageReport } from '../../../shared/utils/imageReport';
import { WebSources } from '../../../shared/components/WebSources';
import type { Result } from '../types';
import { TopGroups } from './TopGroups';

type Props = {
  result: Result;
  busy: boolean;
  user: User | null;
  auth: () => void;
  open: (id: string) => void;
  discuss: (context: ImageChatContext) => void;
  symptoms: () => void;
  /** Mở hộp chọn ảnh khác. */
  chooseAnother: () => void;
  /** Bật khung cắt trên ảnh đang chọn. */
  cropImage: () => void;
  /** Gửi ảnh đang xem tới Gemini để nhận xét thêm; chỉ gọi khi người dùng bấm nút. */
  askGemini: () => void;
};

/** Phần kết quả phân tích ảnh: nhóm gợi ý, bài liên quan, nhận xét bổ sung và nút lưu. */
export function ImageResult({
  result,
  busy,
  user,
  auth,
  open,
  discuss,
  symptoms,
  chooseAnother,
  cropImage,
  askGemini,
}: Props) {
  const [saveNotice, setSaveNotice] = useState('');
  useEffect(() => setSaveNotice(''), [result]);
  const hasFindings = Boolean(
    result && (result.group || result.observations || result.candidates?.length),
  );
  const hasSupplement = Boolean(result?.external_result?.reply?.trim());
  const resultHeading =
    result?.reason === 'model_unavailable'
      ? 'Mô hình phân tích hiện chưa sẵn sàng'
      : (
          {
            insufficient_confidence: result?.top_groups?.length
              ? 'Chưa đủ chắc chắn để chọn một nhóm'
              : 'Chưa đủ độ tin cậy để gợi ý nhóm bệnh',
            quality_review_required: 'Cần ảnh rõ hơn để tiếp tục',
            out_of_scope: 'Ảnh không phù hợp để phân tích',
            scope_unverified: 'Chưa thể kiểm tra nội dung ảnh',
            catalog_mismatch: 'Thư viện chưa có bài phù hợp với nhãn gợi ý',
          } as Record<string, string>
        )[result?.status || ''] || 'Chưa có kết quả đủ cơ sở';
  return (
    <section className="image-analysis-result" aria-live="polite">
      <div className="results-heading">
        <h2>Kết quả phân tích ảnh</h2>
        <span className="state-badge">
          {result.width} × {result.height} px {result.crop ? '· Vùng đã chọn' : ''}
        </span>
      </div>
      <p className="muted">
        {result.stored
          ? 'Đã lưu ảnh vào kho riêng; gợi ý AI chưa phải nhãn bệnh đã xác nhận.'
          : result.submitted_for_review
            ? 'Ảnh không lưu vào tài khoản; một bản đã gửi quản trị viên để duyệt nhãn mới và tự xóa sau 30 ngày nếu không được duyệt.'
            : result.storage_full
              ? 'Kho ảnh riêng đã đủ 50 ảnh nên ảnh này không được lưu. Xóa bớt ảnh cũ ở cuối trang nếu muốn lưu thêm.'
              : 'Ảnh không được lưu.'}
      </p>
      <div className="panel image-unified-report">
        {result.see_doctor && (
          <div className="image-see-doctor" role="alert">
            <Stethoscope size={24} aria-hidden="true" />
            <div>
              <h3>{result.see_doctor.title}</h3>
              <p>{result.see_doctor.message}</p>
            </div>
          </div>
        )}
        {result.disease_proposal?.status === 'pending_review' && (
          <p className="inline-note">
            Đã gửi chủ đề “{result.disease_proposal.name}” vào hàng chờ biên tập
            {result.disease_proposal.image_labeled
              ? ' cùng ảnh của bạn để quản trị viên duyệt'
              : ''}
            . Đây là gợi ý chưa xác minh, không phải kết luận bệnh.
          </p>
        )}
        {result.disease_proposal?.status === 'already_exists' && (
          <p className="inline-note">
            Chủ đề “{result.disease_proposal.name}” đã có trong thư viện
            {result.disease_proposal.image_labeled
              ? '; ảnh được gắn nhãn gợi ý, chờ quản trị viên xác nhận'
              : ''}
            .{' '}
            {!result.disease_proposal.pending_review && result.disease_proposal.disease_id && (
              <button
                className="text-button"
                onClick={() => open(String(result.disease_proposal?.disease_id))}
              >
                Xem bài viết
              </button>
            )}
          </p>
        )}
        {result.disease_proposal?.status === 'not_saved' && (
          <p className="muted">
            Chưa lưu được đề xuất vào hàng chờ. Kết quả phân tích vẫn được giữ ở đây.
          </p>
        )}
        {!hasFindings && !hasSupplement && (
          <div className="image-inconclusive">
            <div className="image-inconclusive-heading">
              <Info size={24} aria-hidden="true" />
              <div>
                <span className="section-kicker">TRẠNG THÁI PHÂN TÍCH</span>
                <h3>{resultHeading}</h3>
              </div>
            </div>
            <p>
              {result.fallback?.status === 'unavailable'
                ? 'Hiện chưa thể hoàn tất phân tích ảnh. Vui lòng thử lại sau hoặc tra cứu bằng triệu chứng.'
                : result.message}
            </p>
            {result.status === 'insufficient_confidence' && (
              <p className="muted">
                Kết quả này không khẳng định có hay không có bệnh.{' '}
                {result.crop
                  ? 'Hãy thử chụp lại gần hơn, đủ sáng và lấy nét rõ vùng da.'
                  : 'Nếu ảnh chụp từ xa, hãy cắt sát vùng da cần xem hoặc chụp lại gần hơn, đủ sáng và rõ nét.'}
              </p>
            )}
            {result.status === 'insufficient_confidence' && (
              <TopGroups groups={result.top_groups} open={open} />
            )}
            {!!result.quality.issues.length && (
              <ul>
                {result.quality.issues.map((issue) => (
                  <li key={issue.code}>{issue.message}</li>
                ))}
              </ul>
            )}
            <div className="image-inconclusive-actions">
              {!result.crop && (
                <button className="button primary" disabled={busy} onClick={cropImage}>
                  <Crop size={18} aria-hidden="true" /> Cắt sát vùng da
                </button>
              )}
              <button
                className={'button ' + (result.crop ? 'primary' : 'secondary')}
                disabled={busy}
                onClick={chooseAnother}
              >
                <Camera size={18} aria-hidden="true" /> Chọn ảnh khác
              </button>
              <button className="button secondary" onClick={symptoms}>
                Tra cứu bằng triệu chứng <ArrowRight size={17} />
              </button>
            </div>
          </div>
        )}
        {result.group && !hasSupplement && (
          <div>
            <span className="section-kicker">GỢI Ý THAM KHẢO</span>
            <h3>Các nhóm bệnh có thể phù hợp</h3>
            {result.external_sources?.length ? (
              <Reply text={result.message} sources={result.external_sources} />
            ) : (
              <p>{result.message}</p>
            )}
            <TopGroups groups={result.top_groups} open={open} />
          </div>
        )}
        {hasSupplement && result.external_result && (
          <article className="image-report-observations">
            <span className="section-kicker">BÁO CÁO THAM KHẢO</span>
            <Reply text={formatImageReport(result.external_result.reply)} />
            {result.external_result.source_reply && (
              <details className="image-report-more">
                <summary>Thông tin tham khảo bổ sung</summary>
                <Reply
                  text={result.external_result.source_reply}
                  sources={result.external_result.external_sources}
                />
              </details>
            )}
            <WebSources
              sources={result.external_result.external_sources}
              suggestions={result.external_result.search_suggestions_html}
            />
          </article>
        )}
        {hasSupplement && result.status === 'insufficient_confidence' && (
          <TopGroups groups={result.top_groups} open={open} />
        )}
        <WebSources
          sources={result.external_sources}
          suggestions={result.search_suggestions_html}
        />
        {result.observations && !hasSupplement && (
          <article>
            <span className="section-kicker">NHẬN XÉT TỪ HỆ THỐNG</span>
            <h3>Dấu hiệu quan sát được</h3>
            <p style={{ whiteSpace: 'pre-wrap' }}>{result.observations}</p>
            {!!result.observation_labels?.length && (
              <div className="chips" aria-label="Nhãn hình thái AI gợi ý">
                {result.observation_labels.map((l) => (
                  <span className="chip" key={l.id}>
                    {l.name}
                  </span>
                ))}
              </div>
            )}
            <small className="muted">{result.usage_note}</small>
          </article>
        )}
        {result.fallback?.status === 'consent_required' && (
          <div className="image-ask-gemini">
            <button className="button secondary" disabled={busy} onClick={askGemini}>
              <Sparkles size={18} aria-hidden="true" />
              {busy ? 'Đang hỏi Gemini…' : 'Hỏi thêm Gemini'}
            </button>
            <small className="muted">
              Bấm nút là đồng ý gửi ảnh này tới Google. Nếu Gemini nêu được tên bệnh, quản trị viên
              nhận một bản ảnh để duyệt, tự xóa sau 30 ngày nếu không duyệt.
            </small>
          </div>
        )}
        {(hasFindings || hasSupplement) && (
          <p className="inline-note image-doctor-advice">
            Đây là gợi ý tham khảo, không phải chẩn đoán. Nên đi khám bác sĩ da liễu để được chẩn
            đoán và điều trị chính xác, nhất là khi tổn thương lan rộng, đau, chảy máu hoặc thay đổi
            nhanh.
          </p>
        )}
        {(hasFindings ||
          ['external_result', 'external_observation'].includes(
            result.external_result?.status || '',
          )) && (
          <button
            className="button primary explain-image-button"
            onClick={() =>
              discuss({
                observations: (
                  result.observations ||
                  result.top_groups?.map((g) => g.name).join('; ') ||
                  result.group?.name ||
                  ''
                ).slice(0, 2000),
                explanation: (result.external_result?.reply || result.message).slice(0, 3000),
                external:
                  ['external_result', 'external_observation'].includes(
                    result.external_result?.status || '',
                  ) || result.method?.endsWith('-web-fallback'),
                disease_ids: Array.from(
                  new Set([
                    ...(result.candidates || []).map((c) => c.disease_id),
                    ...(result.related_articles || []).map((c) => c.disease_id),
                  ]),
                ).slice(0, 3),
              })
            }
          >
            Trao đổi với AI về kết quả này <ArrowRight size={18} />
          </button>
        )}
        {hasFindings && !hasSupplement && (
          <div className="image-next-step">
            <div>
              <span className="section-kicker">BƯỚC TIẾP THEO</span>
              <h3>
                {result.status === 'research_result'
                  ? 'Bệnh lý tham khảo có trong thư viện'
                  : 'Tìm hiểu thêm từ dấu hiệu'}
              </h3>
              {result.external_sources?.length ? (
                <Reply text={result.message} sources={result.external_sources} />
              ) : (
                !result.group && <p>{result.message}</p>
              )}
            </div>
            {result.candidates && (
              <div className="image-candidates">
                {result.candidates.map((c) => (
                  <div key={c.disease_id} className="image-candidate">
                    <button onClick={() => open(c.disease_id)}>
                      <span>
                        {c.name}
                        <small>
                          {c.english_name} · {c.category} · Nội dung v{c.content_version}
                        </small>
                        <small>{c.summary}</small>
                        {c.photo_scope && (
                          <small>
                            <strong>{c.photo_scope.name}:</strong> {c.photo_scope.note}
                          </small>
                        )}
                        <small>
                          {result.method === 'exact-reference-v1'
                            ? 'Trùng điểm ảnh với ảnh mẫu'
                            : result.method === 'gemini-vision'
                              ? 'Gợi ý tham khảo từ AI'
                              : 'Điểm mô hình: ' + c.score.toFixed(3)}
                        </small>
                        <small>Đọc bài viết và nguồn tham khảo →</small>
                      </span>
                      <ArrowRight size={18} />
                    </button>
                    {c.lookalikes?.length ? (
                      <div className="image-lookalikes">
                        <span>Dễ nhầm với:</span>
                        {c.lookalikes.map((l) => (
                          <span key={l.name} className="chip" title={l.hint}>
                            {l.name}
                          </span>
                        ))}
                        <button
                          className="text-button"
                          onClick={() => {
                            openAtSection('confused');
                            open(c.slug || c.disease_id);
                          }}
                        >
                          So sánh trong bài <ArrowRight size={15} />
                        </button>
                      </div>
                    ) : null}
                  </div>
                ))}
                <small>{result.score_notice}</small>
                {result.usage_note && <small>{result.usage_note}</small>}
              </div>
            )}
            <button className="button secondary" onClick={symptoms}>
              Tra cứu bằng triệu chứng
              <ArrowRight size={17} />
            </button>
          </div>
        )}
        <SaveButton
          key={result.image_record_id || result.external_result?.reply || result.message}
          user={user}
          auth={auth}
          toast={setSaveNotice}
          mode="image"
          query={`Phân tích ảnh: ${(result.group && 'Có thể là ' + (result.top_groups?.map((g) => g.name).join('; ') || result.group.name)) || result.external_result?.reply || result.observations || result.message}`}
          items={[...(result.candidates || []), ...(result.related_articles || [])].map((item) => ({
            id: item.disease_id,
          }))}
        />
        <small className="muted">
          Lưu tóm tắt và bài liên quan vào lịch sử; không lưu ảnh gốc.
        </small>
        {saveNotice && <p role="status">{saveNotice}</p>}
      </div>
    </section>
  );
}

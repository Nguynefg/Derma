import { Modal } from '../../../shared/components/Modal';
import { Trash2, LoaderCircle, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../../../shared/api/api';
import type { Disease } from '../../../shared/types/index';

type ImageRecord = {
  id: string;
  image_url: string;
  image_type: string;
  is_reference: boolean;
  disease_id: string | null;
  disease_name: string | null;
  created_at: string;
  // Chỉ có trong danh sách của admin.
  disease_published?: boolean;
  disease_review_status?: string | null;
  disease_ai_draft?: boolean;
  owner?: 'user' | 'review';
};

// Ảnh chờ duyệt: đã có nhãn gợi ý (người dùng lưu hoặc hệ thống tự gửi) nhưng chưa là ảnh mẫu.
const isPending = (r: ImageRecord) => Boolean(r.disease_id) && !r.is_reference;

export function ImageArchive({
  admin = false,
  diseases = [],
  refreshKey = '',
  userId = '',
  onEditDisease,
}: {
  admin?: boolean;
  diseases?: Disease[];
  refreshKey?: string;
  userId?: string;
  // Admin: mở trình biên soạn cho chủ đề AI đề xuất trước khi duyệt ảnh.
  onEditDisease?: (diseaseId: string) => void;
}) {
  const [statusFilter, setStatusFilter] = useState(admin ? 'pending' : '');
  const [query, setQuery] = useState('');
  const [preview, setPreview] = useState<ImageRecord | null>(null);
  const [pendingDelete, setPendingDelete] = useState<ImageRecord | null>(null);
  const [deleteError, setDeleteError] = useState('');
  const [confirmAll, setConfirmAll] = useState(false);
  const [drafts, setDrafts] = useState<{ [key: string]: string }>({});
  const [items, setItems] = useState<ImageRecord[]>([]),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(''),
    [busy, setBusy] = useState('');
  const visible = items.filter(
    (r) =>
      (!statusFilter ||
        (statusFilter === 'pending' && isPending(r)) ||
        (statusFilter === 'approved' && r.is_reference)) &&
      `${r.disease_name || ''} ${r.id}`.toLowerCase().includes(query.toLowerCase()),
  );
  const load = async () => {
    try {
      setItems(await api<ImageRecord[]>(admin ? '/admin/image-records' : '/images/records'));
      setError('');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    void load();
  }, [admin, refreshKey, userId]);
  const pendingCount = items.filter(isPending).length;
  const photoTopics = diseases.filter((d) => d.photo_supported && d.published);
  const label = async (record: ImageRecord, diseaseId: string) => {
    setBusy(record.id);
    setError('');
    try {
      await api('/admin/image-records/' + record.id, {
        method: 'PUT',
        body: JSON.stringify({ disease_id: diseaseId || null, is_reference: Boolean(diseaseId) }),
      });
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
    }
  };
  // Admin: nhờ AI viết (lại) bài nháp cho chủ đề AI đề xuất; mất khoảng nửa phút.
  const writeDraft = async (diseaseId: string) => {
    setBusy('draft-' + diseaseId);
    setError('');
    try {
      await api(`/admin/diseases/${diseaseId}/ai-draft`, { method: 'POST' });
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy('');
    }
  };
  const remove = async (record: ImageRecord) => {
    if (busy) return;
    setBusy(record.id);
    setDeleteError('');
    try {
      await api('/images/records/' + record.id, { method: 'DELETE' });
      setItems((current) => current.filter((item) => item.id !== record.id));
      setPendingDelete(null);
      if (preview?.id === record.id) setPreview(null);
      await load();
    } catch (e) {
      setDeleteError((e as Error).message);
    } finally {
      setBusy('');
    }
  };
  // Người dùng: xóa toàn bộ ảnh của mình. Admin: xóa các ảnh đang hiện theo bộ lọc và từ khóa.
  const bulk = admin ? visible : items;
  const removeAll = async () => {
    if (busy) return;
    setBusy('all');
    setDeleteError('');
    try {
      if (admin) {
        await api('/admin/image-records/delete', {
          method: 'POST',
          body: JSON.stringify({ ids: bulk.slice(0, 500).map((r) => r.id) }),
        });
      } else {
        await api('/images/records', { method: 'DELETE' });
        setItems([]);
      }
      setPreview(null);
      setConfirmAll(false);
      await load();
    } catch (e) {
      setDeleteError((e as Error).message);
    } finally {
      setBusy('');
    }
  };
  const counts = {
    pending: pendingCount,
    approved: items.filter((r) => r.is_reference).length,
  };
  const approvable = new Set(photoTopics.map((d) => String(d.id)));
  // Nhãn đang chọn: bản nháp trong ô chọn, nếu không thì điền sẵn bệnh AI đã gắn cho ảnh.
  const chosen = (r: ImageRecord) => drafts[r.id] ?? r.disease_id ?? '';
  return (
    <section className="panel image-archive">
      <h2>
        {!admin ? 'Ảnh bạn đã lưu' : statusFilter === 'approved' ? 'Ảnh mẫu' : 'Ảnh chờ duyệt'}
        {admin && statusFilter === 'pending' && (
          <span className="state-badge draft">{pendingCount}</span>
        )}
      </h2>
      <p className="muted image-archive-intro">
        {admin
          ? statusFilter === 'approved'
            ? 'Có người gửi lại đúng ảnh ở đây thì web trả ngay tên bệnh đã gắn; đây là đối chiếu ảnh, không phải chẩn đoán. Ảnh không hiện công khai.'
            : 'Duyệt xong, ảnh chuyển sang mục Ảnh mẫu. Ảnh hệ thống tự gửi mà không duyệt sẽ tự xóa sau 30 ngày.'
          : 'Ảnh chưa được gắn nhãn sẽ không tự trở thành ảnh mẫu. Bạn có thể xóa ảnh đã lưu.'}
      </p>
      {!admin && items.length > 0 && (
        <div className="image-archive-actions">
          <button
            className="button secondary delete-all-images"
            type="button"
            disabled={Boolean(busy)}
            onClick={() => {
              setDeleteError('');
              setConfirmAll(true);
            }}
          >
            <Trash2 size={16} aria-hidden="true" /> Xóa tất cả ({items.length})
          </button>
        </div>
      )}
      {admin && (
        <div className="image-queue-toolbar">
          <div className="image-queue-filter" role="tablist" aria-label="Trạng thái duyệt ảnh">
            {(
              [
                ['pending', 'Chờ duyệt'],
                ['approved', 'Ảnh mẫu'],
              ] as const
            ).map(([value, text]) => (
              <button
                key={value}
                type="button"
                role="tab"
                aria-selected={statusFilter === value}
                className={statusFilter === value ? 'active' : ''}
                onClick={() => setStatusFilter(value)}
              >
                {text} <span>{counts[value]}</span>
              </button>
            ))}
          </div>
          <div className="image-queue-tools">
            <label className="image-queue-search">
              <Search size={16} aria-hidden="true" />
              <input
                aria-label="Tìm ảnh trong kho"
                placeholder="Tìm theo tên bệnh hoặc mã ảnh"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <button
              className="button secondary delete-all-images"
              type="button"
              disabled={Boolean(busy) || !visible.length}
              onClick={() => {
                setDeleteError('');
                setConfirmAll(true);
              }}
            >
              <Trash2 size={16} aria-hidden="true" /> Xóa tất cả ({visible.length})
            </button>
          </div>
        </div>
      )}
      {error && (
        <p className="error-text" role="alert">
          {error}
        </p>
      )}
      {!visible.length ? (
        <p className="muted image-archive-empty">
          {loading
            ? 'Đang tải ảnh…'
            : query
              ? 'Không có ảnh khớp với từ khóa.'
              : admin && statusFilter === 'pending'
                ? 'Không có ảnh nào chờ duyệt.'
                : admin && statusFilter === 'approved'
                  ? 'Chưa có ảnh mẫu nào.'
                  : 'Chưa có ảnh đã lưu.'}
        </p>
      ) : (
        <div className="image-archive-grid">
          {visible.map((record) => {
            const needsTopic = admin && isPending(record) && !record.disease_published;
            const value = chosen(record);
            // Bệnh AI gợi ý chưa xuất bản: vẫn hiện trong ô chọn. Chủ đề AI đề xuất duyệt được ngay;
            // ảnh mẫu chỉ được dùng đối chiếu khi bài được xuất bản.
            const suggestedOnly =
              record.disease_id && !approvable.has(record.disease_id) ? record.disease_id : '';
            const canApprove =
              approvable.has(value) ||
              (value === suggestedOnly && record.disease_review_status !== 'icd_classification');
            return (
              <article key={record.id} className="image-card">
                <button
                  className="image-preview-button"
                  aria-label={'Xem ảnh ' + record.id}
                  onClick={() => setPreview(record)}
                >
                  <img src={record.image_url} alt="Ảnh đã lưu để đối chiếu" loading="lazy" />
                  <span
                    className={
                      'image-card-status ' + (record.is_reference ? 'approved' : 'pending')
                    }
                  >
                    {record.is_reference
                      ? 'Ảnh mẫu'
                      : record.disease_id
                        ? 'Chờ duyệt'
                        : 'Chưa gắn nhãn'}
                  </span>
                </button>
                {admin && (
                  <button
                    className="image-card-delete-icon"
                    type="button"
                    aria-label={'Xóa ảnh ' + record.id}
                    title="Xóa ảnh"
                    disabled={busy === record.id}
                    onClick={() => {
                      setDeleteError('');
                      setPendingDelete(record);
                    }}
                  >
                    <Trash2 size={16} aria-hidden="true" />
                  </button>
                )}
                <div className="image-card-body">
                  {isPending(record) && <p className="image-card-eyebrow">AI gợi ý</p>}
                  <h3 className="image-card-title">{record.disease_name || 'Chưa rõ bệnh'}</h3>
                  <p className="image-card-meta">
                    {record.image_type === 'clinical' ? 'Ảnh thường' : 'Ảnh soi da'}
                    {admin && (
                      <>
                        {' · '}
                        {record.owner === 'review' ? 'Hệ thống gửi' : 'Người dùng lưu'}
                      </>
                    )}
                    {' · '}
                    {new Date(record.created_at).toLocaleDateString('vi-VN')}
                  </p>
                </div>
                {needsTopic && (
                  <div className="image-card-note">
                    <span>
                      {record.disease_review_status === 'icd_classification'
                        ? 'Mục ICD chưa có bài. Biên soạn trước, hoặc chọn bệnh khác.'
                        : record.disease_ai_draft
                          ? 'AI đã viết bài nháp từ nguồn web. Kiểm tra, sửa rồi xuất bản; ảnh mẫu chỉ dùng để đối chiếu khi bài được xuất bản.'
                          : record.disease_review_status === 'ai_proposed'
                            ? busy === 'draft-' + record.disease_id
                              ? 'AI đang tìm nguồn và viết bài nháp…'
                              : 'Chưa có bài nháp. AI thường tự viết sau vài phút; nếu chưa có, bấm viết lại.'
                            : 'Bài đã biên soạn nhưng chưa xuất bản. Duyệt được ngay; ảnh mẫu chỉ dùng để đối chiếu khi bài được xuất bản.'}
                    </span>
                    <span className="image-card-note-actions">
                      {record.disease_review_status === 'ai_proposed' &&
                        !record.disease_ai_draft && (
                          <button
                            className="text-button"
                            type="button"
                            disabled={Boolean(busy)}
                            onClick={() => void writeDraft(String(record.disease_id))}
                          >
                            Viết bài nháp bằng AI
                          </button>
                        )}
                      {onEditDisease && (
                        <button
                          className="text-button"
                          type="button"
                          onClick={() => onEditDisease(String(record.disease_id))}
                        >
                          {record.disease_ai_draft ? 'Mở bài nháp →' : 'Biên soạn →'}
                        </button>
                      )}
                    </span>
                  </div>
                )}
                {admin && (
                  <div className="image-card-review">
                    <select
                      aria-label={'Nhãn duyệt cho ảnh ' + record.id}
                      disabled={busy === record.id}
                      value={value}
                      onChange={(e) => setDrafts({ ...drafts, [record.id]: e.target.value })}
                    >
                      <option value="">Chọn bệnh để gắn nhãn…</option>
                      {suggestedOnly && (
                        <option value={suggestedOnly}>{record.disease_name} (chưa xuất bản)</option>
                      )}
                      {photoTopics.map((d) => (
                        <option value={String(d.id)} key={d.id}>
                          {d.name}
                        </option>
                      ))}
                    </select>
                    <div className="image-review-actions">
                      <button
                        className="button primary"
                        type="button"
                        disabled={busy === record.id || !canApprove}
                        title={
                          value && !canApprove
                            ? 'Chủ đề chưa xuất bản: biên soạn và xuất bản trước khi duyệt.'
                            : undefined
                        }
                        onClick={() => void label(record, value)}
                      >
                        {busy === record.id
                          ? 'Đang lưu…'
                          : record.is_reference
                            ? 'Cập nhật'
                            : 'Duyệt'}
                      </button>
                      {record.owner === 'review' ? (
                        <button
                          className="button secondary"
                          type="button"
                          disabled={busy === record.id}
                          onClick={() => {
                            setDeleteError('');
                            setPendingDelete(record);
                          }}
                        >
                          {record.is_reference ? 'Xóa ảnh' : 'Từ chối & xóa'}
                        </button>
                      ) : (
                        (isPending(record) || record.is_reference) && (
                          <button
                            className="button secondary"
                            type="button"
                            disabled={busy === record.id}
                            title="Bỏ nhãn; ảnh vẫn nằm trong kho riêng của người dùng."
                            onClick={() => void label(record, '')}
                          >
                            {record.is_reference ? 'Bỏ ảnh mẫu' : 'Từ chối'}
                          </button>
                        )
                      )}
                    </div>
                  </div>
                )}
                {!admin && (
                  <button
                    className="text-button danger image-card-delete"
                    type="button"
                    disabled={busy === record.id}
                    onClick={() => {
                      setDeleteError('');
                      setPendingDelete(record);
                    }}
                  >
                    <Trash2 size={14} aria-hidden="true" /> Xóa ảnh
                  </button>
                )}
              </article>
            );
          })}
        </div>
      )}
      {preview && (
        <Modal title="Kiểm tra ảnh trước khi duyệt" wide onClose={() => setPreview(null)}>
          <img className="review-image" src={preview.image_url} alt="Ảnh cần kiểm tra" />
          <p className="muted">
            Mã ảnh {preview.id} · {preview.disease_name || 'Chưa được gắn nhãn'}
          </p>
        </Modal>
      )}
      {pendingDelete && (
        <Modal
          title="Xác nhận xóa ảnh"
          onClose={() => {
            if (!busy) setPendingDelete(null);
          }}
        >
          <div className="delete-image-confirm">
            <span className="delete-confirm-icon">
              <Trash2 size={26} />
            </span>
            <h3>Bạn muốn xóa ảnh này?</h3>
            <img src={pendingDelete.image_url} alt="Ảnh đang chờ xác nhận xóa" />
            <p className="muted">
              Ảnh sẽ được xóa khỏi kho và không thể khôi phục.
              {pendingDelete.is_reference &&
                ' Ảnh mẫu này cũng sẽ không còn được dùng để đối chiếu.'}
            </p>
            {deleteError && (
              <p className="error-text" role="alert">
                {deleteError}
              </p>
            )}
            <div className="delete-confirm-actions">
              <button
                className="button secondary"
                type="button"
                disabled={Boolean(busy)}
                onClick={() => setPendingDelete(null)}
              >
                Hủy
              </button>
              <button
                className="button delete-confirm-button"
                type="button"
                disabled={Boolean(busy)}
                onClick={() => void remove(pendingDelete)}
              >
                {busy ? <LoaderCircle size={17} className="spin" /> : <Trash2 size={17} />}
                {busy ? 'Đang xóa…' : 'Xóa ảnh'}
              </button>
            </div>
          </div>
        </Modal>
      )}
      {confirmAll && (
        <Modal
          title="Xác nhận xóa tất cả ảnh"
          onClose={() => {
            if (!busy) setConfirmAll(false);
          }}
        >
          <div className="delete-image-confirm">
            <span className="delete-confirm-icon">
              <Trash2 size={26} />
            </span>
            <h3>
              {admin
                ? `Xóa ${bulk.length} ảnh đang hiện?`
                : `Xóa toàn bộ ${items.length} ảnh đã lưu?`}
            </h3>
            <p className="muted">
              {admin
                ? 'Các ảnh này sẽ bị xóa khỏi kho và không thể khôi phục.'
                : 'Tất cả ảnh sẽ được xóa khỏi tài khoản và không thể khôi phục.'}
              {bulk.some((r) => r.is_reference) &&
                ' Những ảnh đã thành ảnh mẫu cũng sẽ không còn được dùng để đối chiếu.'}
            </p>
            {deleteError && (
              <p className="error-text" role="alert">
                {deleteError}
              </p>
            )}
            <div className="delete-confirm-actions">
              <button
                className="button secondary"
                type="button"
                disabled={Boolean(busy)}
                onClick={() => setConfirmAll(false)}
              >
                Hủy
              </button>
              <button
                className="button delete-confirm-button"
                type="button"
                disabled={Boolean(busy)}
                onClick={() => void removeAll()}
              >
                {busy ? <LoaderCircle size={17} className="spin" /> : <Trash2 size={17} />}
                {busy ? 'Đang xóa…' : 'Xóa tất cả'}
              </button>
            </div>
          </div>
        </Modal>
      )}
    </section>
  );
}

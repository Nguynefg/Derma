import type { ImageChatContext } from '../assistant/components/AssistantChat';
import { useEffect, useRef, useState } from 'react';
import {
  Camera,
  Check,
  Crop,
  FileImage,
  Focus,
  LoaderCircle,
  LockKeyhole,
  UploadCloud,
  X,
} from 'lucide-react';
import { api } from '../../shared/api/api';
import { PageHeading } from '../../shared/components/Decor';
import type { User } from '../../shared/types/index';
import { ImageArchive } from './components/ImageArchive';
import { defaultRegion, type Region, type Result } from './types';
import { ImageResult } from './components/ImageResult';

export function ImagePage({
  discuss,
  symptoms,
  open,
  user,
  auth,
}: {
  discuss: (context: ImageChatContext) => void;
  symptoms: () => void;
  open: (id: string) => void;
  user: User | null;
  auth: () => void;
}) {
  const [file, setFile] = useState<File | null>(null),
    [preview, setPreview] = useState(''),
    [dimensions, setDimensions] = useState({ width: 0, height: 0 });
  const [cropEnabled, setCropEnabled] = useState(false),
    [region, setRegion] = useState<Region>(defaultRegion);
  // Ảnh da là dữ liệu nhạy cảm: chỉ gửi ra ngoài khi người dùng tự bật, hỏi lại với mỗi ảnh mới.
  const [allowExternal, setAllowExternal] = useState(false);
  const [busy, setBusy] = useState(false),
    [drag, setDrag] = useState(false),
    [error, setError] = useState(''),
    [result, setResult] = useState<Result | null>(null);
  // Ảnh chỉ được lưu khi người dùng đã đăng nhập và tự bật; hỏi lại mỗi lần vào trang.
  // Người đã đăng nhập: ảnh luôn được lưu riêng tư vào tài khoản (xóa được ở cuối trang).
  const saveImage = Boolean(user);
  const input = useRef<HTMLInputElement>(null),
    request = useRef<AbortController | null>(null),
    mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      request.current?.abort();
    };
  }, []);
  useEffect(() => {
    if (!file) {
      setPreview('');
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  const choose = (next?: File) => {
    if (busy) return;
    setResult(null);
    setError('');
    setFile(null);
    setDimensions({ width: 0, height: 0 });
    setCropEnabled(false);
    setAllowExternal(false);
    setRegion(defaultRegion);
    if (input.current) input.current.value = '';
    if (!next) return;
    if (next.size > 5 * 1024 * 1024) {
      setError('Ảnh phải nhỏ hơn hoặc bằng 5 MB.');
      return;
    }
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(next.type)) {
      setError('Vui lòng chọn ảnh JPEG, PNG hoặc WebP.');
      return;
    }
    setFile(next);
  };
  // Dán ảnh (Ctrl+V / Cmd+V) ở bất kỳ đâu trên trang, trừ khi đang gõ trong ô nhập chữ.
  const chooseRef = useRef(choose);
  chooseRef.current = choose;
  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target?.closest('input, textarea, [contenteditable="true"]')) return;
      const image = [...(e.clipboardData?.files ?? [])].find((f) => f.type.startsWith('image/'));
      if (!image) return;
      e.preventDefault();
      chooseRef.current(image);
    };
    window.addEventListener('paste', onPaste);
    return () => window.removeEventListener('paste', onPaste);
  }, []);
  const updateRegion = (key: keyof Region, value: number) => {
    const next = { ...region, [key]: value };
    if (key === 'x') next.width = Math.min(next.width, 100 - value);
    if (key === 'y') next.height = Math.min(next.height, 100 - value);
    setRegion(next);
    setResult(null);
    setError('');
  };
  const selectedWidth = cropEnabled
    ? Math.round((dimensions.width * region.width) / 100)
    : dimensions.width;
  const selectedHeight = cropEnabled
    ? Math.round((dimensions.height * region.height) / 100)
    : dimensions.height;
  const tooSmall = Boolean(dimensions.width) && (selectedWidth < 224 || selectedHeight < 224);
  const tooLarge = dimensions.width * dimensions.height > 12_000_000;
  const analyze = async () => {
    if (!file || busy || tooSmall || tooLarge) return;
    setBusy(true);
    setError('');
    setResult(null);
    const controller = new AbortController();
    request.current = controller;
    const timer = setTimeout(() => controller.abort('timeout'), 90000);
    const data = new FormData();
    data.append('file', file);
    data.append('image_type', 'clinical');
    data.append('save_image', String(saveImage));
    data.append('analysis_mode', 'ai');
    // Không được phép thì máy chủ chỉ dùng mô hình cục bộ, không gửi ảnh cho Gemini.
    data.append('allow_external_ai', String(allowExternal));
    data.append('observations', JSON.stringify({ site: 'unspecified', label_ids: [] }));
    if (cropEnabled)
      data.append(
        'crop',
        JSON.stringify(
          Object.fromEntries(Object.entries(region).map(([key, value]) => [key, value / 100])),
        ),
      );
    try {
      const value = await api<Result>('/images/analyze', {
        method: 'POST',
        body: data,
        signal: controller.signal,
      });
      if (mounted.current) {
        setResult(value);
      }
    } catch (e) {
      if (mounted.current) {
        const message = (e as Error).message;
        setError(
          controller.signal.reason === 'timeout'
            ? 'Kiểm tra mất quá nhiều thời gian. Vui lòng thử lại.'
            : controller.signal.aborted
              ? 'Đã hủy yêu cầu kiểm tra.'
              : message === 'Not Found'
                ? 'Máy chủ đang dùng API cũ. Hãy khởi động lại web để dùng chức năng mới.'
                : message,
        );
      }
    } finally {
      clearTimeout(timer);
      if (mounted.current) setBusy(false);
    }
  };
  return (
    <>
      <PageHeading
        variant="images"
        eyebrow="PHÂN TÍCH ẢNH · BẢN NGHIÊN CỨU"
        title="Hiểu thêm từ hình ảnh."
        description="Phân tích ảnh bằng AI và tham khảo bệnh lý trong thư viện."
      />
      <div className="image-flow" aria-label="Các bước kiểm tra ảnh">
        <span className={file ? 'done' : 'active'}>
          <i>{file ? <Check size={15} /> : 1}</i>Chọn ảnh
        </span>
        <span className={file && !result ? 'active' : ''}>
          <i>2</i>
          <span className="image-flow-long">Kiểm tra vùng ảnh</span>
          <span className="image-flow-short">Vùng ảnh</span>
        </span>
        <span className={result ? 'active' : ''}>
          <i>3</i>Đọc kết quả
        </span>
      </div>
      <div className="image-workspace">
        <section className="panel image-editor">
          <div className="image-section-title">
            <h2>
              <Camera size={21} />
              Ảnh của bạn
            </h2>
            <span className="image-private">
              <LockKeyhole size={13} />
              {saveImage ? 'Lưu ảnh riêng tư' : 'Không lưu ảnh'}
            </span>
          </div>
          <input
            ref={input}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            aria-label="Chọn ảnh"
            className="visually-hidden"
            onChange={(e) => choose(e.target.files?.[0])}
          />
          {!file ? (
            <button
              className={'dropzone image-upload-studio ' + (drag ? 'drag' : '')}
              onClick={() => input.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDrag(true);
              }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDrag(false);
                choose(e.dataTransfer.files[0]);
              }}
            >
              <span className="upload-icon">
                <UploadCloud size={36} />
              </span>
              <h3>Thả ảnh vào đây</h3>
              <p>
                hoặc <span>chọn từ thiết bị</span> · dán ảnh bằng <kbd>Ctrl</kbd>+<kbd>V</kbd>
              </p>
              <small>JPEG, PNG, WebP · Tối đa 5 MB · Mỗi chiều từ 224 px</small>
            </button>
          ) : null}
          {file && (
            <>
              <div
                className={
                  'image-preview-stage image-preview-motion ' + (busy ? 'is-analyzing' : '')
                }
                aria-busy={busy}
              >
                <div
                  className="image-preview-frame"
                  style={
                    dimensions.width
                      ? {
                          aspectRatio: dimensions.width / dimensions.height,
                          maxWidth: (390 * dimensions.width) / dimensions.height,
                        }
                      : undefined
                  }
                >
                  <img
                    src={preview}
                    alt="Ảnh đã chọn để kiểm tra"
                    onLoad={(e) =>
                      setDimensions({
                        width: e.currentTarget.naturalWidth,
                        height: e.currentTarget.naturalHeight,
                      })
                    }
                    onError={() => {
                      setError('Không thể đọc ảnh đã chọn. Vui lòng dùng tệp khác.');
                      setFile(null);
                    }}
                  />
                  {busy && (
                    <div className="image-scan-overlay" role="status">
                      <span className="image-scan-line" />
                      <div>
                        <Focus size={18} />
                        <span>
                          Đang phân tích ảnh
                          <span className="analysis-dots" aria-hidden="true">
                            …
                          </span>
                        </span>
                      </div>
                    </div>
                  )}
                  {cropEnabled && (
                    <div
                      className="crop-selection"
                      aria-hidden="true"
                      style={{
                        left: region.x + '%',
                        top: region.y + '%',
                        width: region.width + '%',
                        height: region.height + '%',
                      }}
                    >
                      <span>Vùng kiểm tra</span>
                      <i />
                      <i />
                      <i />
                      <i />
                    </div>
                  )}
                </div>
              </div>
              <div className="file-info">
                <FileImage size={20} />
                <span>
                  <strong>{file.name}</strong>
                  <small>
                    {(file.size / 1024).toFixed(0)} KB · {dimensions.width} × {dimensions.height} px
                  </small>
                </span>
                <button
                  disabled={busy}
                  className="icon-button"
                  aria-label="Bỏ ảnh"
                  onClick={() => choose()}
                >
                  <X size={18} />
                </button>
              </div>
              <div className="crop-toggle">
                <label>
                  <input
                    type="checkbox"
                    checked={cropEnabled}
                    disabled={busy}
                    onChange={(e) => {
                      setCropEnabled(e.target.checked);
                      setResult(null);
                    }}
                  />
                  <Crop size={17} />
                  Chọn vùng cần kiểm tra
                </label>
                <button
                  className="text-button"
                  disabled={busy}
                  onClick={() => input.current?.click()}
                >
                  Đổi ảnh
                </button>
              </div>
              {cropEnabled && (
                <div className="crop-controls">
                  <p>Điều chỉnh khung để giữ vùng bạn quan tâm và một ít da xung quanh.</p>
                  <div>
                    {(
                      [
                        ['x', 'Vị trí ngang'],
                        ['y', 'Vị trí dọc'],
                        ['width', 'Chiều rộng'],
                        ['height', 'Chiều cao'],
                      ] as const
                    ).map(([key, label]) => (
                      <label key={key}>
                        <span>
                          {label}
                          <strong>{region[key]}%</strong>
                        </span>
                        <input
                          type="range"
                          aria-label={label}
                          min={key === 'width' || key === 'height' ? 5 : 0}
                          max={
                            key === 'width'
                              ? 100 - region.x
                              : key === 'height'
                                ? 100 - region.y
                                : 95
                          }
                          value={region[key]}
                          disabled={busy}
                          onChange={(e) => updateRegion(key, Number(e.target.value))}
                        />
                      </label>
                    ))}
                  </div>
                  <small>
                    Vùng chọn: {selectedWidth} × {selectedHeight} px
                  </small>
                </div>
              )}
              {tooSmall && (
                <p className="inline-note amber">
                  Ảnh hoặc vùng chọn quá nhỏ. Mỗi chiều cần ít nhất 224 px.
                </p>
              )}
              {tooLarge && (
                <p className="inline-note amber">
                  Ảnh vượt 12 triệu điểm ảnh. Hãy dùng ảnh có kích thước nhỏ hơn.
                </p>
              )}
            </>
          )}
          {file && (
            <label className="external-consent">
              <input
                type="checkbox"
                checked={allowExternal}
                disabled={busy}
                onChange={(e) => {
                  setAllowExternal(e.target.checked);
                  setResult(null);
                }}
              />
              <span>
                <strong>Cho phép gửi ảnh này tới Google Gemini (không bắt buộc)</strong>
                <small>
                  Gemini kiểm tra ảnh có phải ảnh da và nhận xét thêm khi mô hình của Derma chưa đủ
                  cơ sở. Nếu Gemini nêu được tên bệnh, một bản ảnh được chuyển cho quản trị viên
                  duyệt và tự xóa sau 30 ngày nếu không được duyệt. Không bật thì ảnh chỉ được xử lý
                  trên máy chủ Derma.
                </small>
              </span>
            </label>
          )}
          <button
            className={
              'button primary full image-analyze-button image-analyze-motion ' +
              (busy ? 'is-analyzing' : '')
            }
            disabled={!file || !dimensions.width || busy || tooSmall || tooLarge}
            onClick={() => void analyze()}
          >
            {busy ? <LoaderCircle size={18} className="spin" /> : <Focus size={18} />}{' '}
            {busy ? 'Đang phân tích và tìm thông tin…' : 'Phân tích ảnh bằng AI'}
          </button>
          {busy && (
            <button
              className="text-button cancel-image-request"
              onClick={() => request.current?.abort('user')}
            >
              Hủy yêu cầu
            </button>
          )}
          {error && (
            <p className="error-text" role="alert">
              {error}
            </p>
          )}
        </section>
      </div>
      {result && (
        <ImageResult
          result={result}
          busy={busy}
          user={user}
          auth={auth}
          open={open}
          discuss={discuss}
          symptoms={symptoms}
          chooseAnother={() => input.current?.click()}
        />
      )}
      {user && <ImageArchive userId={user.id} refreshKey={String(result?.image_record_id || '')} />}
    </>
  );
}

import type { ImageChatContext } from '../assistant/components/AssistantChat';
import { useEffect, useRef, useState } from 'react';
import {
  Camera,
  Crop,
  FileImage,
  Focus,
  LoaderCircle,
  LockKeyhole,
  UploadCloud,
  X,
  EyeOff,
  Sun,
} from 'lucide-react';
import { api } from '../../shared/api/api';
import { PageHeading } from '../../shared/components/Decor';
import { fitImage } from '../../shared/utils/resizeImage';
import type { User } from '../../shared/types/index';
import { ImageArchive } from './components/ImageArchive';
import { defaultRegion, type Region, type Result } from './types';
import { ImageResult } from './components/ImageResult';
import { CropBox } from './components/CropBox';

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
  const [busy, setBusy] = useState(false),
    [drag, setDrag] = useState(false),
    [error, setError] = useState(''),
    [result, setResult] = useState<Result | null>(null);
  // Người đã đăng nhập: ảnh luôn được lưu riêng tư vào tài khoản (xóa được ở cuối trang).
  const saveImage = Boolean(user);
  const input = useRef<HTMLInputElement>(null),
    chosen = useRef<File | null>(null),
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
  const choose = async (next?: File) => {
    if (busy) return;
    chosen.current = next ?? null;
    setResult(null);
    setError('');
    setFile(null);
    setDimensions({ width: 0, height: 0 });
    setCropEnabled(false);
    setRegion(defaultRegion);
    if (input.current) input.current.value = '';
    if (!next) return;
    try {
      const ready = await fitImage(next);
      if (chosen.current === next && mounted.current) setFile(ready);
    } catch (e) {
      if (chosen.current === next && mounted.current) setError((e as Error).message);
    }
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
      void chooseRef.current(image);
    };
    window.addEventListener('paste', onPaste);
    return () => window.removeEventListener('paste', onPaste);
  }, []);
  const changeRegion = (next: Region) => {
    setRegion(next);
    setResult(null);
    setError('');
  };
  const startCrop = () => {
    setCropEnabled(true);
    setResult(null);
    requestAnimationFrame(() =>
      document.querySelector('.image-preview-stage')?.scrollIntoView({ block: 'center' }),
    );
  };
  const selectedWidth = cropEnabled
    ? Math.round((dimensions.width * region.width) / 100)
    : dimensions.width;
  const selectedHeight = cropEnabled
    ? Math.round((dimensions.height * region.height) / 100)
    : dimensions.height;
  const tooSmall = Boolean(dimensions.width) && (selectedWidth < 224 || selectedHeight < 224);
  /** `askGemini`: người dùng vừa bấm "Hỏi thêm Gemini" ở phần kết quả, tức là đồng ý gửi ảnh này một lần. */
  const analyze = async (askGemini = false) => {
    if (!file || busy || tooSmall) return;
    setBusy(true);
    setError('');
    const earlier = askGemini ? result : null;
    setResult(earlier);
    const controller = new AbortController();
    request.current = controller;
    const timer = setTimeout(() => controller.abort('timeout'), 90000);
    const data = new FormData();
    data.append('file', file);
    data.append('image_type', 'clinical');
    data.append('save_image', String(saveImage && !earlier?.stored));
    data.append('analysis_mode', 'ai');
    // Không được phép thì máy chủ chỉ dùng mô hình cục bộ, không gửi ảnh cho Gemini.
    data.append('allow_external_ai', String(askGemini));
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
        // Ảnh đã lưu ở lần phân tích trước thì không lưu thêm bản nữa.
        setResult(
          earlier?.stored
            ? { ...value, stored: true, image_record_id: earlier.image_record_id }
            : value,
        );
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
        title="Kiểm tra ảnh vùng da"
        description="Gửi một ảnh rõ nét, Derma gợi ý ba nhóm bệnh có thể phù hợp để bạn đọc thêm."
      />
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
            onChange={(e) => void choose(e.target.files?.[0])}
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
                void choose(e.dataTransfer.files[0]);
              }}
            >
              <span className="upload-icon">
                <UploadCloud size={36} />
              </span>
              <h3 className="touch-only">Chọn hoặc chụp ảnh</h3>
              <h3 className="mouse-only">Thả ảnh vào đây</h3>
              <p className="mouse-only">
                hoặc <span>chọn từ thiết bị</span> · dán ảnh bằng <kbd>Ctrl</kbd>+<kbd>V</kbd>
              </p>
              <small>JPEG, PNG, WebP · Mỗi chiều từ 224 px</small>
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
                  {cropEnabled && !!dimensions.width && (
                    <CropBox
                      region={region}
                      dimensions={dimensions}
                      disabled={busy}
                      onChange={changeRegion}
                    />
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
                  onClick={() => void choose()}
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
                  Cắt sát vùng da (nên bật khi ảnh chụp từ xa)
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
                  <p>
                    Kéo khung tới vùng da cần xem, kéo 4 góc để chỉnh cỡ. Nên để vùng đó chiếm phần
                    lớn khung và chừa một ít da xung quanh.
                  </p>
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
            </>
          )}
          <button
            className={
              'button primary full image-analyze-button image-analyze-motion ' +
              (busy ? 'is-analyzing' : '')
            }
            disabled={!file || !dimensions.width || busy || tooSmall}
            onClick={() => void analyze()}
          >
            {busy ? <LoaderCircle size={18} className="spin" /> : <Focus size={18} />}{' '}
            {busy ? 'Đang phân tích và tìm thông tin…' : 'Kiểm tra ảnh này'}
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
        {!file && (
          <aside className="image-tips">
            <h2>Chụp thế nào cho rõ?</h2>
            <ul>
              <li>
                <span>
                  <Sun size={21} aria-hidden="true" />
                </span>
                Chụp nơi đủ sáng, tránh bóng đổ lên da.
              </li>
              <li>
                <span>
                  <Focus size={21} aria-hidden="true" />
                </span>
                Lấy nét vào vùng da, giữ chắc tay.
              </li>
              <li>
                <span>
                  <Crop size={21} aria-hidden="true" />
                </span>
                Để vùng da chiếm phần lớn ảnh, chừa ít da xung quanh.
              </li>
              <li>
                <span>
                  <EyeOff size={21} aria-hidden="true" />
                </span>
                Tránh để lộ khuôn mặt hoặc giấy tờ.
              </li>
            </ul>
            <p>Kết quả là để đọc thêm, không phải chẩn đoán. Mô hình có thể nhầm hoặc bỏ sót.</p>
          </aside>
        )}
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
          cropImage={startCrop}
          askGemini={() => analyze(true)}
        />
      )}
      {user && <ImageArchive userId={user.id} refreshKey={String(result?.image_record_id || '')} />}
    </>
  );
}

import { useEffect, useRef, useState } from 'react';
import { Check, Info, X } from 'lucide-react';
import './Toast.css';

export function Toast({
  message,
  onClose,
  onHistory,
}: {
  message: string;
  onClose: () => void;
  onHistory: () => void;
}) {
  const [paused, setPaused] = useState(false);
  const close = useRef(onClose);
  close.current = onClose;
  const history = message.startsWith('Đã lưu vào lịch sử');
  const text = history ? 'Đã lưu vào lịch sử' : message;
  const success = /^(Đã |Bạn đã |Đăng nhập thành công)/.test(text);
  useEffect(() => {
    if (paused) return;
    const timer = window.setTimeout(() => close.current(), history ? 5000 : 3500);
    return () => window.clearTimeout(timer);
  }, [message, paused, history]);
  return (
    <div
      className="notice-toast"
      role="status"
      aria-live="polite"
      aria-atomic="true"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setPaused(false);
      }}
    >
      <span className={'notice-toast-icon' + (success ? ' is-success' : '')} aria-hidden="true">
        {success ? <Check size={20} /> : <Info size={20} />}
      </span>
      <p>{text}</p>
      {history && (
        <button
          className="notice-toast-action"
          onClick={() => {
            onClose();
            onHistory();
          }}
        >
          Xem lịch sử
        </button>
      )}
      <button className="notice-toast-close" aria-label="Đóng thông báo" onClick={onClose}>
        <X size={18} />
      </button>
    </div>
  );
}

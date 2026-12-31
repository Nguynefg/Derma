import React, { useEffect, useId, useRef, useState } from 'react';
import { Bookmark, Eye, EyeOff, History, Images } from 'lucide-react';
import { api, setCsrf } from '../../../shared/api/api';
import type { User } from '../../../shared/types/index';
import { Modal } from '../../../shared/components/Modal';
import { GoogleSignIn } from './GoogleSignIn';

export function AuthModal({
  onClose,
  onSuccess,
}: {
  onClose: () => void;
  /** created = true khi vừa đăng ký tài khoản mới. */
  onSuccess: (u: User, created?: boolean) => void;
}) {
  const id = useId();
  const errorRef = useRef<HTMLDivElement>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [register, setRegister] = useState(false),
    [email, setEmail] = useState(''),
    [password, setPassword] = useState(''),
    [name, setName] = useState(''),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('');
  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (register && password.length < 6) {
      setError('Mật khẩu phải có ít nhất 6 ký tự.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      const r = await api<{ user: User; csrf: string }>(
        '/auth/' + (register ? 'register' : 'login'),
        { method: 'POST', body: JSON.stringify({ email, password, name: name || 'Bạn đọc' }) },
      );
      setCsrf(r.csrf);
      onSuccess(r.user, register);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const switchTo = (next: boolean) => {
    setRegister(next);
    setError('');
    setShowPassword(false);
  };
  return (
    <Modal
      className="auth-modal"
      title={register ? 'Tạo tài khoản Derma' : 'Đăng nhập Derma'}
      onClose={onClose}
      aside={
        <aside className="auth-aside">
          <strong>Có tài khoản để làm gì?</strong>
          <ul>
            <li>
              <Bookmark size={20} aria-hidden="true" /> Lưu bài để đọc lại
            </li>
            <li>
              <History size={20} aria-hidden="true" /> Xem lại lịch sử tra cứu
            </li>
            <li>
              <Images size={20} aria-hidden="true" /> Giữ ảnh da trong kho riêng
            </li>
          </ul>
          <p>Tra cứu, hỏi trợ lý và kiểm tra ảnh đều dùng được mà không cần tài khoản.</p>
        </aside>
      }
    >
      <div className="auth-tabs" role="group" aria-label="Chọn đăng nhập hoặc tạo tài khoản">
        <button type="button" aria-pressed={!register} onClick={() => switchTo(false)}>
          Đã có tài khoản
        </button>
        <button type="button" aria-pressed={register} onClick={() => switchTo(true)}>
          Tạo mới
        </button>
      </div>
      <GoogleSignIn onSuccess={onSuccess} onError={setError} />
      <form onSubmit={submit} className="auth-form">
        {error && (
          <div
            className="form-error-summary"
            role="alert"
            tabIndex={-1}
            ref={errorRef}
            id={id + '-error'}
          >
            <strong>{register ? 'Chưa thể tạo tài khoản' : 'Chưa thể đăng nhập'}</strong>
            <p>{error}</p>
          </div>
        )}
        {register && (
          <label>
            Tên của bạn
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              maxLength={80}
              autoComplete="name"
              placeholder="Tên hiển thị"
            />
          </label>
        )}
        <label>
          Email
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            maxLength={254}
            autoComplete="email"
            placeholder="ban@example.com"
          />
        </label>
        <label>
          Mật khẩu
          <span className="password-control">
            <input
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={6}
              maxLength={128}
              autoComplete={register ? 'new-password' : 'current-password'}
              aria-describedby={register ? id + '-password-hint' : undefined}
            />
            <button
              type="button"
              aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
              aria-pressed={showPassword}
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword ? (
                <EyeOff size={18} aria-hidden="true" />
              ) : (
                <Eye size={18} aria-hidden="true" />
              )}
            </button>
          </span>
          {register && <small id={id + '-password-hint'}>Ít nhất 6 ký tự.</small>}
        </label>
        <button className="button primary full" disabled={busy} aria-busy={busy}>
          {busy ? 'Đang xử lý…' : register ? 'Tạo tài khoản' : 'Đăng nhập'}
        </button>
      </form>
      <button className="auth-guest" onClick={onClose}>
        Để sau, tiếp tục xem
      </button>
    </Modal>
  );
}

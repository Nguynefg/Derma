import { useRef, useState } from 'react';
import {
  ArrowRight,
  Bookmark,
  Camera,
  Check,
  ChevronRight,
  History,
  LoaderCircle,
  LockKeyhole,
  Trash2,
  UserRound,
} from 'lucide-react';
import { api, setCsrf } from '../../shared/api/api';
import type { Disease, User } from '../../shared/types/index';
import { Avatar } from '../../shared/components/Avatar';
import { SpecialtyIcon } from '../../shared/components/SpecialtyIcon';
import { squareImage } from '../../shared/utils/resizeImage';

type Tab = 'saved' | 'info' | 'password';

export function ProfilePage({
  user,
  updateUser,
  saved,
  savedLoading,
  savedError,
  retrySaved,
  open,
  unsave,
  history,
  auth,
}: {
  user: User | null;
  updateUser: (u: User) => void;
  saved: Disease[];
  savedLoading: boolean;
  savedError: string;
  retrySaved: () => void;
  open: (d: Disease) => void;
  unsave: (id: string) => Promise<void>;
  history: () => void;
  auth: () => void;
}) {
  const [name, setName] = useState(user?.name || '');
  const [current, setCurrent] = useState('');
  const [password, setPassword] = useState('');
  const [repeat, setRepeat] = useState('');
  const [busy, setBusy] = useState('');
  const [tab, setTab] = useState<Tab>('saved');
  const fileInput = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState({ area: '', text: '', error: false });
  const notify = (area: string, text: string, error = false) => setMessage({ area, text, error });
  const feedback = (area: string) =>
    message.area === area && (
      <p
        className={message.error ? 'error-text' : 'profile-success'}
        role={message.error ? 'alert' : 'status'}
      >
        {!message.error && <Check size={16} />}
        {message.text}
      </p>
    );
  if (!user)
    return (
      <div className="empty">
        <UserRound size={36} />
        <h2>Không gian cá nhân của bạn</h2>
        <p>Đăng nhập để quản lý tài khoản và các bài viết đã lưu.</p>
        <button className="button primary" onClick={auth}>
          Đăng nhập <ArrowRight size={17} />
        </button>
      </div>
    );
  const submitName = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    if (!name.trim()) {
      notify('info', 'Vui lòng nhập tên của bạn.', true);
      return;
    }
    setBusy('info');
    try {
      const r = await api<{ user: User }>('/auth/profile', {
        method: 'PATCH',
        body: JSON.stringify({ name: name.trim() }),
      });
      updateUser(r.user);
      setName(r.user.name);
      notify('info', 'Đã cập nhật thông tin.');
    } catch (e) {
      notify('info', (e as Error).message, true);
    } finally {
      setBusy('');
    }
  };
  const submitPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    if (password !== repeat) {
      notify('password', 'Mật khẩu xác nhận chưa khớp.', true);
      return;
    }
    setBusy('password');
    try {
      const r = await api<{ user: User; csrf: string }>('/auth/password', {
        method: 'POST',
        body: JSON.stringify({ current_password: current, new_password: password }),
      });
      setCsrf(r.csrf);
      updateUser(r.user);
      setCurrent('');
      setPassword('');
      setRepeat('');
      notify('password', 'Đã đổi mật khẩu. Các thiết bị khác đã được đăng xuất.');
    } catch (e) {
      notify('password', (e as Error).message, true);
    } finally {
      setBusy('');
    }
  };
  const changeAvatar = async (file?: File) => {
    if (busy || (file === undefined && !user.avatar)) return;
    setBusy('avatar');
    try {
      let options: RequestInit = { method: 'DELETE' };
      if (file) {
        const body = new FormData();
        body.append('file', await squareImage(file));
        options = { method: 'PUT', body };
      }
      const r = await api<{ user: User }>('/auth/avatar', options);
      updateUser(r.user);
      notify('avatar', file ? 'Đã đổi ảnh đại diện.' : 'Đã xóa ảnh đại diện.');
    } catch (e) {
      notify('avatar', (e as Error).message, true);
    } finally {
      setBusy('');
    }
  };
  const joined = user.created_at ? new Date(user.created_at) : null;
  const tabs = [
    ['saved', Bookmark, 'Bài đã lưu'],
    ['info', UserRound, 'Thông tin cá nhân'],
    ['password', LockKeyhole, 'Mật khẩu'],
  ] as const;
  return (
    <>
      <section className="page-intro page-banner profile-hero">
        <div className="profile-photo">
          <Avatar user={user} />
          <button
            className="profile-photo-edit"
            aria-label="Đổi ảnh đại diện"
            title="Đổi ảnh đại diện"
            disabled={!!busy}
            onClick={() => fileInput.current?.click()}
          >
            {busy === 'avatar' ? (
              <LoaderCircle className="spin" size={19} />
            ) : (
              <Camera size={19} aria-hidden="true" />
            )}
          </button>
          <input
            ref={fileInput}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            aria-label="Chọn ảnh đại diện"
            className="visually-hidden"
            tabIndex={-1}
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = '';
              if (file) void changeAvatar(file);
            }}
          />
        </div>
        <div className="profile-who">
          <h1>{user.name}</h1>
          <p>{user.email}</p>
          <ul>
            {user.role === 'admin' && <li>Quản trị viên</li>}
            {user.google && <li>Đăng nhập bằng Google</li>}
            {joined && !Number.isNaN(joined.getTime()) && (
              <li>
                Tham gia từ tháng {joined.getMonth() + 1}/{joined.getFullYear()}
              </li>
            )}
          </ul>
        </div>
      </section>
      <div className="profile-layout">
        <nav className="profile-nav" aria-label="Mục tài khoản">
          {tabs.map(([key, Icon, label]) => (
            <button
              key={key}
              aria-current={tab === key ? 'true' : undefined}
              onClick={() => setTab(key)}
            >
              <Icon size={20} aria-hidden="true" />
              {label}
              {key === 'saved' && <small>{saved.length}</small>}
            </button>
          ))}
          <button onClick={history}>
            <History size={20} aria-hidden="true" />
            Lịch sử tra cứu
            <ChevronRight size={18} aria-hidden="true" />
          </button>
          {user.avatar && (
            <button disabled={!!busy} onClick={() => void changeAvatar()}>
              <Trash2 size={20} aria-hidden="true" />
              Xóa ảnh đại diện
            </button>
          )}
        </nav>
        <div className="profile-pane">
          {feedback('avatar')}
          {tab === 'saved' && (
            <section>
              <h2>Bài viết đã lưu</h2>
              {savedError ? (
                <div className="inline-note error" role="alert">
                  {savedError}
                  <button className="button secondary" onClick={retrySaved}>
                    Thử lại
                  </button>
                </div>
              ) : saved.length ? (
                <div className="profile-saved-grid">
                  {saved.map((d) => (
                    <article key={d.id} className="profile-saved-item">
                      <SpecialtyIcon name={d.specialty} />
                      <div>
                        <h3>
                          <button onClick={() => open(d)}>{d.name}</button>
                        </h3>
                        <p>{d.summary}</p>
                      </div>
                      <button
                        className="profile-unsave"
                        aria-label={'Bỏ lưu ' + d.name}
                        title="Bỏ lưu"
                        disabled={!!busy}
                        onClick={async () => {
                          setBusy(d.id);
                          try {
                            await unsave(d.id);
                          } catch (e) {
                            notify('saved', (e as Error).message, true);
                          } finally {
                            setBusy('');
                          }
                        }}
                      >
                        <Bookmark size={20} fill="currentColor" aria-hidden="true" />
                      </button>
                    </article>
                  ))}
                </div>
              ) : (
                <p className="muted">
                  {savedLoading
                    ? 'Đang tải…'
                    : 'Chưa có bài nào. Mở một bài trong thư viện và chọn “Lưu bài viết” để thêm vào đây.'}
                </p>
              )}
              {feedback('saved')}
            </section>
          )}
          {tab === 'info' && (
            <section className="profile-form">
              <h2>Thông tin cá nhân</h2>
              <form className="auth-form" onSubmit={submitName}>
                <label>
                  Họ tên
                  <input
                    autoComplete="name"
                    required
                    maxLength={80}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <label>
                  Email đăng nhập
                  <input
                    type="email"
                    value={user.email}
                    readOnly
                    aria-describedby="profile-email-note"
                  />
                </label>
                <small id="profile-email-note" className="muted">
                  Email được giữ cố định để bảo vệ thông tin đăng nhập.
                </small>
                {feedback('info')}
                <button className="button primary" disabled={!!busy}>
                  {busy === 'info' ? 'Đang lưu…' : 'Lưu thay đổi'}
                </button>
              </form>
            </section>
          )}
          {tab === 'password' && (
            <section className="profile-form">
              <h2>Đổi mật khẩu</h2>
              {user.google ? (
                <p className="muted">
                  Bạn đăng nhập bằng Google nên không có mật khẩu riêng ở Derma. Đổi mật khẩu trong
                  tài khoản Google của bạn.
                </p>
              ) : (
                <>
                  <form className="auth-form" onSubmit={submitPassword}>
                    <label>
                      Mật khẩu hiện tại
                      <input
                        type="password"
                        autoComplete="current-password"
                        required
                        maxLength={128}
                        value={current}
                        onChange={(e) => setCurrent(e.target.value)}
                      />
                    </label>
                    <label>
                      Mật khẩu mới
                      <input
                        type="password"
                        autoComplete="new-password"
                        required
                        minLength={6}
                        maxLength={128}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                      />
                      <small>Ít nhất 6 ký tự.</small>
                    </label>
                    <label>
                      Xác nhận mật khẩu mới
                      <input
                        type="password"
                        autoComplete="new-password"
                        required
                        minLength={6}
                        maxLength={128}
                        value={repeat}
                        onChange={(e) => setRepeat(e.target.value)}
                      />
                    </label>
                    {feedback('password')}
                    <button className="button secondary" disabled={!!busy}>
                      {busy === 'password' ? 'Đang cập nhật…' : 'Đổi mật khẩu'}
                    </button>
                  </form>
                </>
              )}
            </section>
          )}
        </div>
      </div>
    </>
  );
}

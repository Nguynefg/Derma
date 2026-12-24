import type { Dispatch, SetStateAction } from 'react';
import {
  History,
  Layers3,
  LogOut,
  Menu,
  ShieldCheck,
  SlidersHorizontal,
  UserRound,
  X,
} from 'lucide-react';
import type { Page, User } from '../../shared/types/index';
import { ThemeToggle } from '../../shared/components/Visuals';
import { navItems } from '../navigation';

type Props = {
  page: Page;
  user: User | null;
  isAdmin: boolean;
  mobile: boolean;
  setMobile: Dispatch<SetStateAction<boolean>>;
  openPage: (page: Page) => void;
  openAuth: () => void;
  logout: () => void;
};

/** Thanh trên cùng (logo, menu chính, tài khoản) và menu trượt trên điện thoại. */
export function SiteHeader({
  page,
  user,
  isAdmin,
  mobile,
  setMobile,
  openPage,
  openAuth,
  logout,
}: Props) {
  return (
    <>
      <header className="site-header">
        <div className="header-inner">
          <button className="brand" onClick={() => openPage('home')} aria-label="Derma trang chủ">
            <span className="brand-icon">
              <svg
                width="31"
                height="31"
                viewBox="7 8 34 32"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M24 15c-3.8-3-8.3-3.8-13-2.3v21c4.7-1.5 9.2-.7 13 2.3 3.8-3 8.3-3.8 13-2.3v-21c-4.7-1.5-9.2-.7-13 2.3Z" />
                <path d="M24 15v21M16 21l3 .7M16 26l3 .7M30.5 20v7M27 23.5h7" />
              </svg>
            </span>
            <span className="brand-word">
              <strong>
                derma<span className="brand-dot">.</span>
              </strong>
              <small>Thư viện sức khỏe đa chuyên khoa</small>
            </span>
          </button>
          <nav className="desktop-nav" aria-label="Điều hướng chính">
            {navItems.map((n) => (
              <button
                key={n.id}
                onClick={() => {
                  openPage(n.id);
                }}
                className={page === n.id ? 'active' : ''}
                aria-current={page === n.id ? 'page' : undefined}
                aria-label={n.label}
              >
                <n.icon size={19} aria-hidden="true" />
                <span>{n.label}</span>
              </button>
            ))}
          </nav>
          <div className="header-actions">
            <ThemeToggle />
            {isAdmin && (
              <button
                className="icon-button admin-shortcut"
                aria-label="Quản trị"
                title="Quản trị"
                onClick={() => openPage('admin')}
              >
                <SlidersHorizontal size={19} />
              </button>
            )}
            {user ? (
              <>
                <button
                  className="profile-button"
                  onClick={() => openPage('profile')}
                  aria-label="Tài khoản cá nhân"
                >
                  <span>{user.name[0].toUpperCase()}</span>
                  <b className="profile-name">{user.name}</b>
                </button>
                <button className="icon-button" aria-label="Đăng xuất" onClick={logout}>
                  <LogOut size={18} />
                </button>
              </>
            ) : (
              <button
                className="login-button"
                onClick={() => {
                  setMobile(false);
                  openAuth();
                }}
              >
                <UserRound size={17} />
                Đăng nhập
              </button>
            )}
            <button
              className="icon-button mobile-menu"
              onClick={() => setMobile((v) => !v)}
              aria-label="Mở menu"
              aria-expanded={mobile}
              aria-controls="mobile-navigation"
            >
              <Menu size={24} />
            </button>
          </div>
        </div>
      </header>
      {mobile && (
        <>
          <div className="sidebar-scrim" onClick={() => setMobile(false)} />
          <aside className="mobile-drawer" id="mobile-navigation">
            <div className="drawer-heading">
              <span>Menu Derma</span>
              <button
                className="icon-button"
                aria-label="Đóng menu"
                onClick={() => setMobile(false)}
              >
                <X size={23} />
              </button>
            </div>
            <nav className="drawer-nav" aria-label="Điều hướng di động">
              <button onClick={() => openPage('home')} className={page === 'home' ? 'active' : ''}>
                <Layers3 size={21} />
                Trang chủ
              </button>
              {navItems.map((n) => (
                <button
                  key={n.id}
                  onClick={() => {
                    openPage(n.id);
                  }}
                  className={page === n.id ? 'active' : ''}
                >
                  <n.icon size={21} />
                  {n.label}
                </button>
              ))}
              <button
                onClick={() => openPage('history')}
                className={page === 'history' ? 'active' : ''}
              >
                <History size={21} />
                Lịch sử tra cứu
              </button>
              <button
                onClick={() => openPage('sources')}
                className={page === 'sources' ? 'active' : ''}
              >
                <ShieldCheck size={21} />
                Nguồn tham khảo
              </button>
              {user && (
                <button onClick={() => openPage('profile')}>
                  <UserRound size={21} />
                  Tài khoản cá nhân
                </button>
              )}
              {isAdmin && (
                <button onClick={() => openPage('admin')}>
                  <SlidersHorizontal size={21} />
                  Quản trị
                </button>
              )}
            </nav>
            <p className="drawer-note">
              Thông tin hỗ trợ tìm hiểu.
              <br />
              Không thay thế bác sĩ.
            </p>
          </aside>
        </>
      )}
    </>
  );
}

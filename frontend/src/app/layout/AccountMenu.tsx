import { useEffect, useRef, useState } from 'react';
import { ChevronDown, LogOut, SlidersHorizontal, UserRound } from 'lucide-react';
import type { Page, User } from '../../shared/types/index';
import { Avatar } from '../../shared/components/Avatar';

/** Tên tài khoản trên thanh đầu trang, bấm vào thì xổ xuống trang cá nhân, quản trị và đăng xuất. */
export function AccountMenu({
  user,
  isAdmin,
  openPage,
  logout,
}: {
  user: User;
  isAdmin: boolean;
  openPage: (page: Page) => void;
  logout: () => void;
}) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: Event) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    const escape = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      setOpen(false);
      trigger.current?.focus();
    };
    document.addEventListener('pointerdown', outside);
    document.addEventListener('focusin', outside);
    document.addEventListener('keydown', escape);
    return () => {
      document.removeEventListener('pointerdown', outside);
      document.removeEventListener('focusin', outside);
      document.removeEventListener('keydown', escape);
    };
  }, [open]);
  const go = (page: Page) => {
    setOpen(false);
    openPage(page);
  };
  return (
    <div className="account-menu" ref={root}>
      <button
        ref={trigger}
        className="profile-button"
        aria-label="Tài khoản cá nhân"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <Avatar user={user} />
        <b className="profile-name">{user.name}</b>
        <ChevronDown className="account-chevron" size={17} aria-hidden="true" />
      </button>
      {open && (
        <div className="account-dropdown">
          <button onClick={() => go('profile')}>
            <UserRound size={19} aria-hidden="true" /> Trang cá nhân
          </button>
          {isAdmin && (
            <button onClick={() => go('admin')}>
              <SlidersHorizontal size={19} aria-hidden="true" /> Trang quản trị
            </button>
          )}
          <button
            className="account-logout"
            onClick={() => {
              setOpen(false);
              logout();
            }}
          >
            <LogOut size={19} aria-hidden="true" /> Đăng xuất
          </button>
        </div>
      )}
    </div>
  );
}

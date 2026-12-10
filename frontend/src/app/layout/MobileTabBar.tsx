import { Menu } from 'lucide-react';
import type { Page } from '../../shared/types/index';
import { tabItems } from '../navigation';

type Props = {
  page: Page;
  mobile: boolean;
  openPage: (page: Page) => void;
  openMenu: () => void;
};

/** Thanh điều hướng dưới đáy màn hình điện thoại. */
export function MobileTabBar({ page, mobile, openPage, openMenu }: Props) {
  return (
    <nav className="mobile-tabbar" aria-label="Điều hướng nhanh">
      {tabItems.map((n) => (
        <button
          key={n.id}
          className={page === n.id ? 'active' : ''}
          aria-current={page === n.id ? 'page' : undefined}
          onClick={() => {
            openPage(n.id);
          }}
        >
          <n.icon size={22} aria-hidden="true" />
          <span>{n.label}</span>
        </button>
      ))}
      <button onClick={openMenu} aria-expanded={mobile} aria-controls="mobile-navigation">
        <Menu size={22} aria-hidden="true" />
        <span>Thêm</span>
      </button>
    </nav>
  );
}

import { useEffect, useState, type ComponentType } from 'react';
import { RefreshCw } from 'lucide-react';
import { LoadingSkeleton } from '../shared/components/Visuals';

/**
 * Trang có code tải riêng, và tải trước được bằng preload().
 *
 * Không dùng React.lazy + Suspense: khi khung chờ đã hiện, React giữ nó thêm 0,3 giây dù code của
 * trang đã về, nên mở Thư viện hay Triệu chứng luôn chậm đi chừng đó.
 */
export function lazyPage<P extends object>(load: () => Promise<ComponentType<P>>) {
  let Loaded: ComponentType<P> | undefined;
  const preload = async () => {
    Loaded ??= await load();
  };
  function LazyPage(props: P) {
    const [failed, setFailed] = useState(false);
    const [, showLoaded] = useState(false);
    useEffect(() => {
      if (Loaded) return;
      let active = true;
      preload().then(
        () => active && showLoaded(true),
        () => active && setFailed(true),
      );
      return () => {
        active = false;
      };
    }, []);
    if (Loaded) return <Loaded {...props} />;
    if (!failed) return <LoadingSkeleton />;
    // Mất mạng, hoặc web vừa được cập nhật nên tệp cũ không còn: tải lại là có bản mới.
    return (
      <div className="empty" role="alert">
        <h2>Chưa tải được trang này</h2>
        <p>Kiểm tra kết nối mạng rồi tải lại trang.</p>
        <button className="button primary" onClick={() => window.location.reload()}>
          <RefreshCw size={16} aria-hidden="true" /> Tải lại trang
        </button>
      </div>
    );
  }
  return Object.assign(LazyPage, { preload });
}

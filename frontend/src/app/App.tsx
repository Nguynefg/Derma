import { useEffect, useState } from 'react';
import { CircleHelp, RefreshCw } from 'lucide-react';
import type { ChatTurn, ImageChatContext } from '../features/assistant/components/AssistantChat';
import { api, ApiError, setCsrf } from '../shared/api/api';
import { clearCached, prefetch } from '../shared/api/cached';
import { libraryPath } from '../features/library/librarySearch';
import { isKnownPath, parseLocation } from './routes';
import { lazyPage } from './lazyPage';
import { useRoute } from './useRoute';
import { useBookmarks } from '../features/profile/hooks/useBookmarks';
import { SiteHeader } from './layout/SiteHeader';
import { SiteFooter } from './layout/SiteFooter';
import { MobileTabBar } from './layout/MobileTabBar';
import type { Disease, Symptom, User, Page, SearchResult } from '../shared/types/index';
import { Toast } from '../shared/components/Toast';
import { LoadingSkeleton } from '../shared/components/Visuals';
import { BackToTop } from '../shared/components/Decor';
import { HomePage } from '../features/home/HomePage';
import { AuthModal } from '../features/auth/components/AuthModal';

// Các trang ít dùng hơn được tải riêng khi mở lần đầu.
const ImagePage = lazyPage(() =>
  import('../features/images/ImagePage').then((module) => module.ImagePage),
);
const QuestionPage = lazyPage(() =>
  import('../features/assistant/QuestionPage').then((module) => module.QuestionPage),
);
const LibraryPage = lazyPage(() =>
  import('../features/library/LibraryPage').then((module) => module.LibraryPage),
);
const SymptomPage = lazyPage(() =>
  import('../features/symptoms/SymptomPage').then((module) => module.SymptomPage),
);
const HistoryPage = lazyPage(() =>
  import('../features/history/HistoryPage').then((module) => module.HistoryPage),
);
const SourcesPage = lazyPage(() =>
  import('../features/sources/SourcesPage').then((module) => module.SourcesPage),
);
const ArticlePage = lazyPage(() =>
  import('../features/library/ArticlePage').then((module) => module.ArticlePage),
);
const AdminPage = lazyPage(() =>
  import('../features/admin/AdminPage').then((module) => module.AdminPage),
);
const ProfilePage = lazyPage(() =>
  import('../features/profile/ProfilePage').then((module) => module.ProfilePage),
);

const PAGES: Partial<Record<Page, { preload: () => Promise<void> }>> = {
  images: ImagePage,
  questions: QuestionPage,
  library: LibraryPage,
  symptoms: SymptomPage,
  history: HistoryPage,
  sources: SourcesPage,
  admin: AdminPage,
  profile: ProfilePage,
};
const preload = (page?: { preload: () => Promise<void> }) => void page?.preload().catch(() => {});

// Chạy ngay khi tệp chính vừa về: code và dữ liệu của trang đang mở tải cùng lúc, không chờ nhau.
const start = parseLocation();
if (start.article) {
  preload(ArticlePage);
  prefetch((start.article.kind === 'entry' ? '/icd/' : '/diseases/') + start.article.key);
} else {
  preload(PAGES[start.page]);
  if (start.page === 'library') prefetch(libraryPath());
  if (start.page === 'sources') prefetch('/documents');
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const isAdmin = user?.role === 'admin';
  const [authOpen, setAuthOpen] = useState(false);
  // Mở một đường dẫn không có trong trang web: báo cho người dùng rồi hiện trang chủ. Phải xét ngay lúc
  // dựng trang, vì useRoute đổi địa chỉ về trang chủ ở lần hiện đầu tiên.
  const [toast, setToast] = useState(() =>
    isKnownPath() ? '' : 'Không tìm thấy trang bạn mở, đã đưa bạn về trang chủ.',
  );
  const {
    page,
    setPage,
    article,
    keepLibrary,
    mobile,
    setMobile,
    go,
    openArticle,
    openEntry,
    closeArticle,
    articleLoaded,
  } = useRoute({ canOpen: (p) => p !== 'admin' || isAdmin });
  const bookmarks = useBookmarks({ user, toast: setToast, requireAuth: () => setAuthOpen(true) });
  const [chatTurns, setChatTurns] = useState<ChatTurn[]>([]);
  const [imageContext, setImageContext] = useState<ImageChatContext | null>(null);
  const [all, setAll] = useState<Disease[]>([]);
  const [symptoms, setSymptoms] = useState<Symptom[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const needsLibrary = ['library', 'symptoms', 'admin'].includes(page) && !article;
  // Trang riêng của tài khoản: chờ biết đã đăng nhập chưa, để F5 không chớp lời mời đăng nhập.
  const needsAccount = ['history', 'profile', 'admin'].includes(page);
  // Chờ biết người dùng là ai rồi mới chặn trang quản trị, để F5 ở /quan-tri không bị đẩy về trang chủ.
  const [authChecked, setAuthChecked] = useState(false);
  useEffect(() => {
    if (authChecked && !isAdmin && page === 'admin') {
      setPage('home');
      setToast('Trang quản trị chỉ dành cho tài khoản quản trị viên.');
    }
  }, [authChecked, isAdmin, page]);
  const [initialQuery, setInitialQuery] = useState('');
  const [initialSpecialty, setInitialSpecialty] = useState('');
  const [libraryVisit, setLibraryVisit] = useState(0);
  // Dấu hiệu chọn sẵn từ trang chủ; xóa khi rời trang Triệu chứng để lần sau mở trang trống.
  const [initialSymptoms, setInitialSymptoms] = useState<string[]>([]);
  useEffect(() => {
    if (page !== 'symptoms') setInitialSymptoms([]);
  }, [page]);
  const load = async () => {
    setLoading(true);
    setLoadError('');
    try {
      const [d, s] = await Promise.all([
        api<SearchResult>('/diseases'),
        api<Symptom[]>('/symptoms'),
      ]);
      setAll(d.items);
      setSymptoms(s);
    } catch (e) {
      setLoadError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };
  useEffect(() => {
    void load();
    api<{ user: User; csrf: string }>('/auth/me')
      .then((r) => {
        setUser(r.user);
        setCsrf(r.csrf);
      })
      .catch(() => {})
      .finally(() => setAuthChecked(true));
  }, []);
  // Trang đầu hiện xong thì tải trước các trang hay mở tiếp, để bấm vào là có ngay.
  useEffect(() => {
    if (loading) return;
    const timer = window.setTimeout(() => {
      [LibraryPage, ArticlePage, SymptomPage, QuestionPage, ImagePage].forEach(preload);
      prefetch(libraryPath());
    }, 1200);
    return () => window.clearTimeout(timer);
  }, [loading]);
  const openLibrary = (query = '', specialty = '') => {
    setInitialQuery(query);
    setInitialSpecialty(specialty);
    setLibraryVisit((n) => n + 1);
    go('library');
  };
  // Mở Thư viện từ menu hay nút ở trang chủ luôn bắt đầu mới: không dính từ khóa, bộ lọc của lần trước.
  const openPage = (p: Page) => (p === 'library' ? openLibrary() : go(p));
  const logout = async () => {
    try {
      await api('/auth/logout', { method: 'POST' });
    } catch (e) {
      // 401: phiên đã hết hạn, tức là đã đăng xuất trên máy chủ; chỉ còn dọn giao diện.
      if (!(e instanceof ApiError && e.status === 401)) {
        setToast((e as Error).message);
        return;
      }
    }
    setUser(null);
    setChatTurns([]);
    setImageContext(null);
    setCsrf('');
    setToast('Bạn đã đăng xuất.');
    go('home');
  };

  useEffect(() => {
    if (!mobile) return;
    const oldOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMobile(false);
    };
    document.addEventListener('keydown', close);
    return () => {
      document.body.style.overflow = oldOverflow;
      document.removeEventListener('keydown', close);
    };
  }, [mobile]);

  return (
    <div className="app-shell">
      <a className="visually-hidden skip-link" href="#main-content">
        Đi đến nội dung chính
      </a>
      <SiteHeader
        page={page}
        user={user}
        checked={authChecked}
        isAdmin={isAdmin}
        mobile={mobile}
        setMobile={setMobile}
        openPage={openPage}
        openAuth={() => setAuthOpen(true)}
        logout={logout}
      />
      <main id="main-content" className={page === 'home' ? 'home-main' : ''}>
        <div className={'page-content page-' + page} key={page}>
          {loadError && needsLibrary ? (
            <div className="empty">
              <CircleHelp size={35} />
              <h2>Chưa tải được thư viện</h2>
              <p>{loadError}</p>
              <button className="button primary" onClick={load}>
                <RefreshCw size={16} />
                Thử lại
              </button>
            </div>
          ) : (loading && needsLibrary) || (!authChecked && needsAccount) ? (
            <LoadingSkeleton />
          ) : (
            <>
              {page === 'home' && (
                <HomePage
                  diseases={all}
                  browse={(specialty) => openLibrary('', specialty)}
                  search={openLibrary}
                  navigate={openPage}
                  open={openArticle}
                  loadError={loadError}
                  retry={load}
                />
              )}
              {page === 'library' && (keepLibrary || !article) && (
                <div hidden={Boolean(article)}>
                  <LibraryPage
                    key={libraryVisit}
                    initialQuery={initialQuery}
                    initialSpecialty={initialSpecialty}
                    all={all}
                    open={openArticle}
                    openEntry={openEntry}
                    user={user}
                    auth={() => setAuthOpen(true)}
                    toast={setToast}
                  />
                </div>
              )}
              {page === 'library' && article && (
                <ArticlePage
                  article={article}
                  all={all}
                  isSaved={bookmarks.isSaved}
                  bookmarkBusy={bookmarks.bookmarkBusy}
                  toggleBookmark={bookmarks.toggleBookmark}
                  open={openArticle}
                  openEntry={openEntry}
                  checkSymptoms={(ids) => {
                    setInitialSymptoms(ids);
                    go('symptoms');
                  }}
                  checkImage={() => go('images')}
                  back={closeArticle}
                  loaded={articleLoaded}
                />
              )}
              {page === 'symptoms' && (
                <SymptomPage
                  key={initialSymptoms.join(',')}
                  symptoms={symptoms}
                  diseases={all}
                  initialChosen={initialSymptoms}
                  open={openArticle}
                  user={user}
                  auth={() => setAuthOpen(true)}
                  toast={setToast}
                />
              )}
              {page === 'questions' && (
                <QuestionPage
                  open={openArticle}
                  turns={chatTurns}
                  setTurns={setChatTurns}
                  context={imageContext}
                  clearContext={() => setImageContext(null)}
                />
              )}
              {page === 'images' && (
                <ImagePage
                  discuss={(context) => {
                    setImageContext(context);
                    go('questions');
                  }}
                  symptoms={() => go('symptoms')}
                  open={openArticle}
                  user={user}
                  auth={() => setAuthOpen(true)}
                />
              )}
              {page === 'history' && (
                <HistoryPage
                  user={user}
                  auth={() => setAuthOpen(true)}
                  open={openArticle}
                  toast={setToast}
                />
              )}
              {page === 'sources' && <SourcesPage />}
              {page === 'profile' && (
                <ProfilePage
                  key={user?.id || 'guest'}
                  user={user}
                  updateUser={setUser}
                  saved={bookmarks.saved}
                  savedLoading={bookmarks.savedLoading}
                  savedError={bookmarks.savedError}
                  retrySaved={bookmarks.retrySaved}
                  open={openArticle}
                  unsave={bookmarks.unsave}
                  history={() => go('history')}
                  auth={() => setAuthOpen(true)}
                />
              )}
              {page === 'admin' && isAdmin && (
                <AdminPage
                  user={user}
                  auth={() => setAuthOpen(true)}
                  symptoms={symptoms}
                  refresh={() => {
                    clearCached();
                    return load();
                  }}
                  toast={setToast}
                />
              )}
            </>
          )}
        </div>
      </main>
      <BackToTop />
      <MobileTabBar
        page={page}
        mobile={mobile}
        openPage={openPage}
        openMenu={() => setMobile(true)}
      />
      <SiteFooter openPage={go} />
      {authOpen && (
        <AuthModal
          onClose={() => setAuthOpen(false)}
          onSuccess={(u, created) => {
            // Ở lại trang đang xem (ví dụ đang kiểm tra ảnh hoặc đọc bài) thay vì đưa về trang chủ.
            setUser(u);
            setAuthOpen(false);
            setToast(created ? 'Đã tạo tài khoản và đăng nhập.' : 'Đăng nhập thành công.');
          }}
        />
      )}
      {toast && (
        <Toast
          key={toast}
          message={toast}
          onClose={() => setToast('')}
          onHistory={() => go('history')}
        />
      )}
    </div>
  );
}

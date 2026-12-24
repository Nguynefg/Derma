import { lazy, Suspense, useEffect, useState } from 'react';
import { ChevronRight, CircleHelp, RefreshCw } from 'lucide-react';
import type { ChatTurn, ImageChatContext } from '../features/assistant/components/AssistantChat';
import { api, ApiError, setCsrf } from '../shared/api/api';
import { isKnownPath } from './routes';
import { useRoute } from './useRoute';
import { useBookmarks } from '../features/profile/hooks/useBookmarks';
import { pageNames } from './navigation';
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
const ImagePage = lazy(() =>
  import('../features/images/ImagePage').then((module) => ({ default: module.ImagePage })),
);
const QuestionPage = lazy(() =>
  import('../features/assistant/QuestionPage').then((module) => ({ default: module.QuestionPage })),
);
const LibraryPage = lazy(() =>
  import('../features/library/LibraryPage').then((module) => ({ default: module.LibraryPage })),
);
const SymptomPage = lazy(() =>
  import('../features/symptoms/SymptomPage').then((module) => ({ default: module.SymptomPage })),
);
const HistoryPage = lazy(() =>
  import('../features/history/HistoryPage').then((module) => ({ default: module.HistoryPage })),
);
const SourcesPage = lazy(() =>
  import('../features/sources/SourcesPage').then((module) => ({ default: module.SourcesPage })),
);
const ArticlePage = lazy(() =>
  import('../features/library/ArticlePage').then((module) => ({ default: module.ArticlePage })),
);
const AdminPage = lazy(() =>
  import('../features/admin/AdminPage').then((module) => ({ default: module.AdminPage })),
);
const ProfilePage = lazy(() =>
  import('../features/profile/ProfilePage').then((module) => ({ default: module.ProfilePage })),
);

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
    articleTitle,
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
  const needsLibrary = ['library', 'symptoms', 'sources', 'admin'].includes(page) && !article;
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
  // Mở trang từ menu: vào Thư viện từ menu luôn bắt đầu với ô tìm trống.
  const openPage = (p: Page) => {
    if (p === 'library') setInitialQuery('');
    go(p);
  };
  const search = (value: string) => {
    setInitialQuery(value);
    setInitialSpecialty('');
    go('library');
  };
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
        isAdmin={isAdmin}
        mobile={mobile}
        setMobile={setMobile}
        openPage={openPage}
        openAuth={() => setAuthOpen(true)}
        logout={logout}
      />
      {page !== 'home' && (
        <nav className="subnav" aria-label="Vị trí trang">
          <button onClick={() => go('home')}>Trang chủ</button>
          <ChevronRight size={14} aria-hidden="true" />
          {article ? (
            <>
              <button onClick={() => go('library')}>{pageNames.library}</button>
              <ChevronRight size={14} aria-hidden="true" />
              <strong aria-current="page">{articleTitle || 'Đang mở…'}</strong>
            </>
          ) : (
            <strong aria-current="page">{pageNames[page]}</strong>
          )}
        </nav>
      )}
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
          ) : loading && needsLibrary ? (
            <LoadingSkeleton />
          ) : (
            <Suspense fallback={<LoadingSkeleton />}>
              {page === 'home' && (
                <HomePage
                  diseases={all}
                  symptomCount={symptoms.length}
                  browse={(specialty) => {
                    setInitialQuery('');
                    setInitialSpecialty(specialty);
                    go('library');
                  }}
                  search={search}
                  navigate={go}
                  findSymptoms={(ids) => {
                    setInitialSymptoms(ids);
                    go('symptoms');
                  }}
                  open={openArticle}
                  loading={loading}
                  loadError={loadError}
                  retry={load}
                />
              )}
              {page === 'library' && (keepLibrary || !article) && (
                <div hidden={Boolean(article)}>
                  <LibraryPage
                    key={initialQuery + initialSpecialty}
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
                  refresh={load}
                  toast={setToast}
                />
              )}
            </Suspense>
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
      <SiteFooter
        current={article ? null : page}
        diseases={all}
        user={user}
        isAdmin={isAdmin}
        openPage={go}
        openLibrary={() => search('')}
        browseSpecialty={(name) => {
          setInitialQuery('');
          setInitialSpecialty(name);
          go('library');
        }}
      />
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

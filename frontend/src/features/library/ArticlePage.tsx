import { useEffect, useState } from 'react';
import { LoaderCircle, RefreshCw } from 'lucide-react';
import { api } from '../../shared/api/api';
import type { Disease } from '../../shared/types/index';
import type { Article } from '../../app/routes';
import { DiseaseArticle } from './components/DiseaseArticle';
import { EntryArticle } from './components/EntryArticle';

type Props = {
  article: Article;
  all: Disease[];
  isSaved: (id: string) => boolean;
  bookmarkBusy: boolean;
  toggleBookmark: (disease: Disease) => void;
  open: (disease: Disease | string) => void;
  openEntry: (id: string) => void;
  /** Mở Kiểm tra triệu chứng với các triệu chứng chọn sẵn. */
  checkSymptoms: (ids: string[]) => void;
  checkImage: () => void;
  back: () => void;
  /** Báo tên bài (tiêu đề tab) và slug chuẩn khi địa chỉ đang dùng mã số hoặc tên cũ. */
  loaded: (title: string, canonicalKey?: string) => void;
};

/** Trang con của Thư viện: bài biên soạn hoặc mục tra cứu trong danh mục. */
export function ArticlePage({ article, ...props }: Props) {
  if (article.kind === 'entry')
    return (
      <EntryArticle
        key={article.key}
        id={article.key}
        back={props.back}
        loaded={props.loaded}
        openEntry={props.openEntry}
        openArticle={props.open}
      />
    );
  const { openEntry: _openEntry, ...rest } = props;
  return <DiseaseArticlePage key={article.key} slug={article.key} {...rest} />;
}

function DiseaseArticlePage({
  slug,
  all,
  isSaved,
  bookmarkBusy,
  toggleBookmark,
  open,
  back,
  loaded,
  checkSymptoms,
  checkImage,
}: Omit<Props, 'article' | 'openEntry'> & { slug: string }) {
  // Hiện ngay bản có sẵn trong danh sách đã tải, rồi cập nhật bằng bản mới nhất từ máy chủ.
  const cached = all.find((d) => d.slug === slug || d.id === slug) ?? null;
  const [disease, setDisease] = useState<Disease | null>(cached);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    setError('');
    api<Disease>('/diseases/' + encodeURIComponent(slug), { signal: c.signal })
      .then((d) => {
        if (c.signal.aborted) return;
        setDisease(d);
        loaded(d.name, d.slug && d.slug !== slug ? d.slug : undefined);
      })
      .catch((e) => {
        if (!c.signal.aborted && !cached) setError((e as Error).message);
      });
    return () => c.abort();
  }, [slug, retry]);

  if (disease)
    return (
      <DiseaseArticle
        disease={disease}
        all={all}
        saved={isSaved(disease.id)}
        bookmarkBusy={bookmarkBusy}
        toggleBookmark={() => toggleBookmark(disease)}
        open={open}
        back={back}
        checkSymptoms={checkSymptoms}
        checkImage={checkImage}
      />
    );
  return (
    <div className="article-page">
      {error ? (
        <div className="empty" role="alert">
          <h2>Chưa mở được bài viết</h2>
          <p>{error === 'Not Found' ? 'Bài viết không tồn tại hoặc đã được gỡ.' : error}</p>
          <div className="empty-actions">
            <button className="button secondary" onClick={back}>
              Quay lại thư viện
            </button>
            <button className="button primary" onClick={() => setRetry((n) => n + 1)}>
              <RefreshCw size={16} /> Thử lại
            </button>
          </div>
        </div>
      ) : (
        <div className="loading-state">
          <LoaderCircle className="spin" />
          Đang mở bài viết…
        </div>
      )}
    </div>
  );
}

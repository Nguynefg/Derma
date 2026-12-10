import { useEffect, useState } from 'react';
import {
  BookOpen,
  ChevronRight,
  ExternalLink,
  Info,
  LoaderCircle,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../../../shared/api/api';
import { DiseaseCover } from '../../../shared/components/DiseaseCover';
import { hasLibraryContent, libraryScope } from '../../../shared/utils/libraryPresentation';
import { ArticleShell, type ArticleSection } from './ArticleShell';

type Detail = {
  id: string;
  title: string;
  original_title?: string;
  chapter_title?: string;
  group_name?: string;
  code: string | null;
  kind_name: string;
  chapter: string;
  uri: string;
  source_url: string;
  chapters: { id: string; title: string; content: string }[];
  article_content?: { summary: string; details: string; risk_factors: string; prevention: string };
  editorial_source?: { title: string; url: string };
  /** Các thể con trực tiếp (không hiện riêng trong danh sách thư viện). */
  subtypes?: EntryLink[];
  /** Bệnh gốc, khi mục này là một thể con. */
  parent?: EntryLink | null;
  /** Bài biên soạn cùng bệnh (same) hoặc của bệnh gốc (parent). */
  article?: { slug: string; name: string; relation: 'same' | 'parent' } | null;
};
type EntryLink = { id: string; code: string | null; title: string };

/** Trang một mục tra cứu trong danh mục phân loại: /thu-vien/muc/<mã>. */
export function EntryArticle({
  id,
  back,
  loaded,
  openEntry,
  openArticle,
}: {
  id: string;
  back: () => void;
  loaded: (title: string) => void;
  openEntry: (id: string) => void;
  openArticle: (slug: string) => void;
}) {
  const [detail, setDetail] = useState<Detail | null>(null),
    [error, setError] = useState(''),
    [retry, setRetry] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    setDetail(null);
    setError('');
    api<Detail>('/icd/' + id, { signal: c.signal })
      .then((r) => {
        if (c.signal.aborted) return;
        setDetail(r);
        loaded(r.title);
      })
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [id, retry]);

  if (error || !detail)
    return (
      <div className="article-page">
        {error ? (
          <div className="empty" role="alert">
            <h2>Chưa mở được mục này</h2>
            <p>{error}</p>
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
            Đang mở…
          </div>
        )}
      </div>
    );

  // Liên kết thật (mở tab mới được), nhưng bấm thường thì chuyển trang trong ứng dụng.
  const follow = (target: string) => (e: React.MouseEvent<HTMLAnchorElement>) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    openEntry(target);
  };
  const groupName =
    detail.group_name ||
    (detail.chapter === 'X' ? 'Thông tin bổ sung' : detail.chapter_title || 'Chưa phân nhóm');
  const scope = libraryScope(detail.chapter, groupName);
  const content = detail.article_content;
  const sections: ArticleSection[] = [
    hasLibraryContent(content?.details) && { id: 'overview', label: 'Tổng quan' },
    hasLibraryContent(content?.risk_factors) && { id: 'risk', label: 'Yếu tố liên quan' },
    hasLibraryContent(content?.prevention) && { id: 'care', label: 'Phòng ngừa & chăm sóc' },
    detail.subtypes?.length && { id: 'subtypes', label: 'Các thể' },
    { id: 'sources', label: 'Nguồn tham khảo' },
  ].filter(Boolean) as ArticleSection[];

  return (
    <ArticleShell
      back={back}
      kicker={['Thư viện sức khỏe', groupName]}
      title={detail.title}
      subtitle={detail.original_title}
      sections={sections.length > 1 ? sections : []}
      actions={
        <a className="button secondary" href={detail.source_url} target="_blank" rel="noreferrer">
          <BookOpen size={16} aria-hidden="true" /> Đọc nguồn WHO{' '}
          <ExternalLink size={16} aria-hidden="true" />
        </a>
      }
    >
      <DiseaseCover name={detail.title} englishName={detail.original_title} diseaseId={detail.id} />
      {detail.article && (
        <a
          className="entry-full-article"
          href={'/thu-vien/' + detail.article.slug}
          onClick={(e) => {
            if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
            e.preventDefault();
            openArticle(detail.article!.slug);
          }}
        >
          <BookOpen size={20} aria-hidden="true" />
          <span>
            <strong>Đọc bài đầy đủ: {detail.article.name}</strong>
            <small>
              {detail.article.relation === 'same'
                ? 'Bài biên soạn về bệnh này: dấu hiệu, khi nào cần đi khám, bệnh dễ nhầm và cách chăm sóc.'
                : 'Mục này là một thể của bệnh trong bài viết; bài có dấu hiệu, khi nào cần đi khám và cách chăm sóc.'}
            </small>
          </span>
          <ChevronRight size={18} aria-hidden="true" />
        </a>
      )}
      {detail.parent && (
        <p className="entry-parent">
          Một thể của{' '}
          <a href={'/thu-vien/muc/' + detail.parent.id} onClick={follow(detail.parent.id)}>
            {detail.parent.title}
          </a>
        </p>
      )}
      <p className="article-summary">
        {hasLibraryContent(content?.summary) ? content?.summary : scope.text}
      </p>
      <div className="inline-note">
        <Info size={18} aria-hidden="true" />
        Thông tin hỗ trợ tìm hiểu sức khỏe, không thay thế chẩn đoán của bác sĩ.
      </div>
      {hasLibraryContent(content?.details) ? (
        <section className="article-section" id="article-overview">
          <h2>Tổng quan</h2>
          <p>{content?.details}</p>
          <dl className="icd-detail-facts">
            <div>
              <dt>Nhóm chủ đề</dt>
              <dd>{groupName}</dd>
            </div>
            <div>
              <dt>Ngôn ngữ nguồn</dt>
              <dd>Tiếng Anh</dd>
            </div>
          </dl>
        </section>
      ) : (
        <p className="muted">Nhóm chủ đề: {groupName}</p>
      )}
      {hasLibraryContent(content?.risk_factors) && (
        <section className="article-section" id="article-risk">
          <h2>Yếu tố liên quan</h2>
          <p>{content?.risk_factors}</p>
        </section>
      )}
      {hasLibraryContent(content?.prevention) && (
        <section className="article-section" id="article-care">
          <h2>Phòng ngừa & chăm sóc</h2>
          <p>{content?.prevention}</p>
        </section>
      )}
      {detail.subtypes && detail.subtypes.length > 0 && (
        <section className="article-section" id="article-subtypes">
          <h2>Các thể</h2>
          <ul className="entry-subtypes">
            {detail.subtypes.map((s) => (
              <li key={s.id}>
                <a href={'/thu-vien/muc/' + s.id} onClick={follow(s.id)}>
                  <span>{s.title}</span>
                  {s.code && <small>{s.code}</small>}
                  <ChevronRight size={16} aria-hidden="true" />
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section className="article-section sources-box" id="article-sources">
        <h2>
          <ShieldCheck size={18} aria-hidden="true" /> Nguồn tham khảo
        </h2>
        <a href={detail.source_url} target="_blank" rel="noreferrer">
          <span>
            <strong>{detail.title}</strong>
            <small>World Health Organization · Tài liệu nguồn</small>
          </span>
          <ExternalLink size={17} aria-hidden="true" />
        </a>
        {detail.editorial_source && (
          <a href={detail.editorial_source.url} target="_blank" rel="noreferrer">
            <span>
              <strong>{detail.editorial_source.title}</strong>
              <small>Nguồn bài biên soạn</small>
            </span>
            <ExternalLink size={17} aria-hidden="true" />
          </a>
        )}
      </section>
    </ArticleShell>
  );
}

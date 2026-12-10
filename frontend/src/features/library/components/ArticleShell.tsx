import type { ReactNode } from 'react';
import { ArrowLeft, ArrowUpRight } from 'lucide-react';

export type ArticleSection = { id: string; label: string };
export type RelatedLink = { key: string; title: string; caption?: string; open: () => void };

type Props = {
  back: () => void;
  kicker: string[];
  title: string;
  subtitle?: string;
  meta?: ReactNode;
  actions?: ReactNode;
  sections: ArticleSection[];
  related?: RelatedLink[];
  children: ReactNode;
};

const jump = (id: string) =>
  document.getElementById('article-' + id)?.scrollIntoView({
    block: 'start',
    behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
  });

/**
 * Khung chung của trang bài trong thư viện: nút quay lại, tiêu đề, nội dung ở cột chính,
 * cột phụ (máy tính) có nút thao tác, mục lục và bài liên quan.
 */
export function ArticleShell({
  back,
  kicker,
  title,
  subtitle,
  meta,
  actions,
  sections,
  related = [],
  children,
}: Props) {
  return (
    <article className="article-page">
      <button className="article-back" onClick={back}>
        <ArrowLeft size={17} aria-hidden="true" /> Quay lại thư viện
      </button>
      <header className="article-head">
        {kicker.length > 0 && (
          <p className="article-kicker">
            {kicker.map((k, i) => (
              <span key={k + i}>{k}</span>
            ))}
          </p>
        )}
        <h1>{title}</h1>
        {subtitle && subtitle !== title && <p className="article-subtitle">{subtitle}</p>}
        {meta && <p className="article-meta">{meta}</p>}
      </header>
      <div className="article-layout">
        <div className="article-body">{children}</div>
        <aside className="article-aside" aria-label="Công cụ bài viết">
          {actions && <div className="article-actions">{actions}</div>}
          {sections.length > 0 && (
            <nav className="article-toc" aria-label="Mục lục bài viết">
              <strong>Trong bài viết</strong>
              {sections.map((s) => (
                <button key={s.id} onClick={() => jump(s.id)}>
                  {s.label}
                </button>
              ))}
            </nav>
          )}
          {related.length > 0 && (
            <nav className="article-related" aria-label="Bài viết liên quan">
              <strong>Bài liên quan</strong>
              {related.map((r) => (
                <button key={r.key} onClick={r.open}>
                  <span>
                    {r.title}
                    {r.caption && <small>{r.caption}</small>}
                  </span>
                  <ArrowUpRight size={16} aria-hidden="true" />
                </button>
              ))}
            </nav>
          )}
        </aside>
      </div>
    </article>
  );
}

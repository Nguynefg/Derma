import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';
import { ArrowLeft, ArrowUpRight } from 'lucide-react';

export type ArticleSection = { id: string; label: string };
/** Một dòng của khối "Tóm tắt nhanh"; id để cuộn tới được (Trợ lý mở bài đúng phần). */
export type Fact = { id: string; icon: LucideIcon; label: string; value: ReactNode };
export type RelatedLink = { key: string; title: string; caption?: string; open: () => void };

type Props = {
  back: () => void;
  title: string;
  subtitle?: string;
  /** Câu giới thiệu ngắn dưới tên bệnh. */
  summary?: ReactNode;
  meta?: ReactNode;
  /** Nút lưu, nằm ngay ở đầu trang. */
  save?: ReactNode;
  facts?: Fact[];
  cover?: ReactNode;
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
  title,
  subtitle,
  summary,
  meta,
  save,
  facts = [],
  cover,
  actions,
  sections,
  related = [],
  children,
}: Props) {
  return (
    <article className="article-page">
      <header className="article-head page-banner">
        <button className="article-back" onClick={back}>
          <ArrowLeft size={17} aria-hidden="true" /> Quay lại thư viện
        </button>
        <div className="article-title">
          <div>
            <h1>{title}</h1>
            {subtitle && subtitle !== title && <p className="article-subtitle">{subtitle}</p>}
          </div>
          {save}
        </div>
        {summary && <p className="article-summary">{summary}</p>}
        {meta && <p className="article-meta">{meta}</p>}
      </header>
      <div className="article-layout">
        <div className="article-body">
          {(facts.length > 0 || cover) && (
            <div className="article-top">
              {facts.length > 0 && (
                <dl className="article-facts">
                  {facts.map(({ id, icon: Icon, label, value }) => (
                    <div key={id} id={'article-' + id}>
                      <dt>
                        <Icon size={20} aria-hidden="true" /> {label}
                      </dt>
                      <dd>{value}</dd>
                    </div>
                  ))}
                </dl>
              )}
              {cover}
            </div>
          )}
          {children}
        </div>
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

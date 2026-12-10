import { ArrowRight } from 'lucide-react';
import type { Disease } from '../../../shared/types/index';
import { LoadingSkeleton } from '../../../shared/components/Visuals';
import { findDiseaseCover } from '../../../shared/components/DiseaseCover';
import { cardImageProps, coverFor } from '../../../shared/utils/specialtyArtwork';

type Props = {
  topics: Disease[];
  loading?: boolean;
  loadError?: string;
  retry?: () => void;
  open: (disease: Disease) => void;
  openLibrary: () => void;
};

/** Ba bài nổi bật cuối trang chủ. */
export function FeaturedArticles({ topics, loading, loadError, retry, open, openLibrary }: Props) {
  return (
    <section className="home4-band" aria-labelledby="home-featured">
      <div className="home4-wrap">
        <div className="home4-head">
          <h2 id="home-featured">Bài nổi bật</h2>
          <button className="home4-link" onClick={openLibrary}>
            Xem tất cả <ArrowRight size={16} aria-hidden="true" />
          </button>
        </div>
        {loading ? (
          <LoadingSkeleton />
        ) : loadError ? (
          <div className="empty" role="status">
            <p>{loadError}</p>
            <button className="button secondary" onClick={retry}>
              Tải lại bài viết
            </button>
          </div>
        ) : (
          <div className="home4-featured">
            {topics.map((d, i) => (
              <button
                key={d.id}
                className={'home4-article' + (i === 0 ? ' big' : '')}
                onClick={() => open(d)}
              >
                <span className="home4-article-media">
                  <img
                    {...cardImageProps(coverFor(findDiseaseCover, d), i === 0 ? '560px' : '380px')}
                    alt=""
                    loading="lazy"
                    decoding="async"
                    width={960}
                    height={540}
                  />
                </span>
                <span className="home4-article-body">
                  <span className="home4-tag">{(d.specialty || d.category).toUpperCase()}</span>
                  <strong>{d.name}</strong>
                  <small>{d.summary}</small>
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

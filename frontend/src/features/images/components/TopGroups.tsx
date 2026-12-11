import { openAtSection } from '../../../shared/utils/pendingSection';
import type { TopGroup } from '../types';

/** Ba nhóm điểm cao nhất của mô hình ảnh. Điểm dùng để so sánh giữa các nhóm, không phải xác suất mắc bệnh. */
export function TopGroups({
  groups,
  open,
  possible = false,
}: {
  groups?: TopGroup[];
  open?: (id: string) => void;
  /** Khi mô hình chưa đủ chắc: trình bày như "Có thể là A, B hoặc C" kèm bài đọc từng nhóm. */
  possible?: boolean;
}) {
  if (!groups?.length) return null;
  const max = Math.max(...groups.map((g) => g.score), 0.0001);
  return (
    <div className={possible ? 'image-top-groups possible' : 'image-top-groups'}>
      <span className="section-kicker">
        {possible ? 'CÓ THỂ LÀ MỘT TRONG CÁC NHÓM SAU' : '3 NHÓM CÓ ĐIỂM CAO NHẤT'}
      </span>
      <ol>
        {groups.map((g, i) => (
          <li key={g.label} className={i === 0 ? 'first' : ''}>
            <span className="name">{g.name}</span>
            <span className="bar" aria-hidden="true">
              <i style={{ width: `${Math.max(6, (g.score / max) * 100)}%` }} />
            </span>
            <span className="score">{Math.round(g.score * 100)}</span>
            {possible && open && !!g.related_articles?.length && (
              <span className="related">
                {g.related_articles.map((article) => (
                  <button
                    className="filter-chip"
                    key={article.disease_id}
                    onClick={() => open(article.disease_id)}
                  >
                    Đọc thêm: {article.name}
                  </button>
                ))}
              </span>
            )}
            {possible && open && <LookalikeLinks articles={g.related_articles} open={open} />}
          </li>
        ))}
      </ol>
      <small>
        {possible
          ? 'Khi mô hình còn phân vân như ảnh này, gợi ý đầu sai khoảng 4 trên 10 ảnh kiểm thử.'
          : 'Khi kiểm thử, khoảng 87% ảnh có nhóm đúng nằm trong 3 gợi ý này.'}{' '}
        Điểm chỉ để so sánh giữa các nhóm, không phải xác suất bạn mắc bệnh.
      </small>
    </div>
  );
}

/** Bệnh dễ nhầm của từng bài trong nhóm, bấm để mở thẳng phần "Dễ nhầm với" của bài. */
function LookalikeLinks({
  articles,
  open,
}: {
  articles: TopGroup['related_articles'];
  open: (id: string) => void;
}) {
  const withLookalikes = (articles || []).filter((a) => a.lookalikes?.length);
  if (!withLookalikes.length) return null;
  return (
    <span className="image-lookalikes">
      {withLookalikes.map((a) => (
        <button
          key={a.disease_id}
          className="text-button"
          title={a.lookalikes!.map((l) => l.name + ': ' + l.hint).join('\n')}
          onClick={() => {
            openAtSection('confused');
            open(a.slug || a.disease_id);
          }}
        >
          {a.name} dễ nhầm với {a.lookalikes!.map((l) => l.name).join(', ')} →
        </button>
      ))}
    </span>
  );
}

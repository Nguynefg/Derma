import { openAtSection } from '../../../shared/utils/pendingSection';
import type { TopGroup } from '../types';

/** Ba nhóm điểm cao nhất, luôn trình bày như "có thể là A, B hoặc C" kèm bài đọc; không kết luận một nhóm. */
export function TopGroups({ groups, open }: { groups?: TopGroup[]; open: (id: string) => void }) {
  if (!groups?.length) return null;
  const max = Math.max(...groups.map((g) => g.score), 0.0001);
  return (
    <div className="image-top-groups possible">
      <span className="section-kicker">CÓ THỂ LÀ MỘT TRONG CÁC NHÓM SAU</span>
      <ol>
        {groups.map((g, i) => (
          <li key={g.label} className={i === 0 ? 'first' : ''}>
            <span className="name">{g.name}</span>
            <span className="bar" aria-hidden="true">
              <i style={{ width: `${Math.max(6, (g.score / max) * 100)}%` }} />
            </span>
            <span className="score">{Math.round(g.score * 100) || '<1'}</span>
            {!!g.related_articles?.length && (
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
            <LookalikeLinks articles={g.related_articles} open={open} />
          </li>
        ))}
      </ol>
      <small>
        Khi thử với ảnh người dùng tự chụp, nhóm đúng nằm trong 3 gợi ý ở khoảng 7 trên 10 ảnh. Điểm
        chỉ để so sánh giữa các nhóm, không phải xác suất bạn mắc bệnh. Mô hình có thể bỏ sót ung
        thư da: tổn thương mới, to dần, đổi màu, chảy máu hoặc lâu lành thì nên đi khám.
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

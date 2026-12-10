import { useState } from 'react';
import { ArrowRight, ArrowUpRight, Check, Stethoscope, X } from 'lucide-react';
import type { Disease, Symptom } from '../../../shared/types/index';

type Props = {
  diseases: Disease[];
  findSymptoms: (ids: string[]) => void;
  open: (disease: Disease) => void;
  navigate: (page: 'symptoms') => void;
};

/* Mười dấu hiệu cho ô "Tra theo dấu hiệu": mỗi chuyên khoa góp dấu hiệu hay gặp nhất của nó,
   phần còn lại lấy các dấu hiệu xuất hiện nhiều nhất trong thư viện. */
function pickSigns(diseases: Disease[], limit = 10): Symptom[] {
  const freq = new Map<string, { s: Symptom; n: number }>();
  const bySpec = new Map<string, Map<string, number>>();
  for (const d of diseases) {
    for (const s of d.symptoms || []) {
      const f = freq.get(s.id) || { s, n: 0 };
      f.n += 1;
      freq.set(s.id, f);
      if (d.specialty) {
        const m = bySpec.get(d.specialty) || new Map<string, number>();
        m.set(s.id, (m.get(s.id) || 0) + 1);
        bySpec.set(d.specialty, m);
      }
    }
  }
  const picked: string[] = [];
  const specs = [...bySpec.entries()].sort((a, b) => b[1].size - a[1].size);
  for (const [, m] of specs) {
    const top = [...m.entries()].sort((a, b) => b[1] - a[1]).find(([id]) => !picked.includes(id));
    if (top && picked.length < limit) picked.push(top[0]);
  }
  for (const { s } of [...freq.values()].sort((a, b) => b.n - a.n)) {
    if (picked.length >= limit) break;
    if (!picked.includes(s.id)) picked.push(s.id);
  }
  return picked.map((id) => freq.get(id)!.s);
}

/** Ô "Tra theo dấu hiệu" ở trang chủ: chọn dấu hiệu, xem ngay số bài liên quan. */
export function SignsTile({ diseases, findSymptoms, open, navigate }: Props) {
  const [picked, setPicked] = useState<string[]>([]);
  const signs = pickSigns(diseases);
  const hasAll = (d: Disease) => picked.every((id) => d.symptoms?.some((s) => s.id === id));
  const hasAny = (d: Disease) => picked.some((id) => d.symptoms?.some((s) => s.id === id));
  const allCount = picked.length ? diseases.filter(hasAll).length : 0;
  const anyCount = picked.length ? diseases.filter(hasAny).length : 0;
  const togglePick = (id: string) =>
    setPicked((v) => (v.includes(id) ? v.filter((x) => x !== id) : [...v, id]));
  const pickedNames = signs.filter((x) => picked.includes(x.id)).map((x) => x.name);
  // Gợi ý thử nhanh khi chưa chọn gì: chỉ dùng các cặp mà cả hai dấu hiệu đều có trong danh sách chip.
  const COMBOS = [
    ['Ngứa', 'Đau da'],
    ['Sốt', 'Ho'],
    ['Đau đầu', 'Mệt mỏi'],
    ['Đau bụng', 'Buồn nôn / nôn'],
  ];
  const byName = new Map(signs.map((x) => [x.name, x.id]));
  const combos = COMBOS.filter((names) => names.every((n) => byName.has(n)))
    .map((names) => ({ ids: names.map((n) => byName.get(n)!), label: names.join(' + ') }))
    .slice(0, 3);
  const rank = (ids: string[]) =>
    diseases
      .map((d) => ({ d, n: ids.filter((id) => d.symptoms?.some((s) => s.id === id)).length }))
      .filter((x) => x.n > 0)
      .sort((a, b) => b.n - a.n || a.d.name.localeCompare(b.d.name, 'vi'))
      .slice(0, 4);
  // Khi chưa chọn gì, hiện sẵn kết quả của cặp gợi ý đầu tiên để ô không bị trống.
  const demo = picked.length ? null : combos[0];
  const previews = rank(picked.length ? picked : demo?.ids || []);
  const total = picked.length || demo?.ids.length || 0;
  return (
    <div className="home4-tile home4-tile-signs">
      <div className="home4-signs-head">
        <span className="home4-tile-icon">
          <Stethoscope size={22} aria-hidden="true" />
        </span>
        <span className="home4-tile-text">
          <strong>Tra theo dấu hiệu</strong>
          <small>
            Chọn một hoặc nhiều dấu hiệu bạn đang gặp, xem ngay có bao nhiêu bài liên quan.
          </small>
        </span>
      </div>
      <div
        className={'home4-chips' + (picked.length ? '' : ' idle')}
        role="group"
        aria-label="Chọn dấu hiệu"
      >
        {signs.map((s, i) => (
          <button
            key={s.id}
            type="button"
            aria-pressed={picked.includes(s.id)}
            className={picked.includes(s.id) ? 'on' : ''}
            style={{ animationDelay: `${(i * 0.5) % 5}s` }}
            onClick={() => togglePick(s.id)}
          >
            {picked.includes(s.id) && <Check size={15} aria-hidden="true" />}
            {s.name}
          </button>
        ))}
      </div>
      <div className="home4-signs-preview">
        {demo && (
          <div className="home4-signs-try">
            <span>Thử nhanh:</span>
            {combos.map((c) => (
              <button key={c.label} type="button" onClick={() => setPicked(c.ids)}>
                {c.label} <ArrowRight size={14} aria-hidden="true" />
              </button>
            ))}
          </div>
        )}
        {demo && previews.length > 0 && (
          <p className="home4-signs-caption">Ví dụ với {demo.label}:</p>
        )}
        {previews.length > 0 && (
          <ul className={demo ? 'is-demo' : ''}>
            {previews.map(({ d, n }) => (
              <li key={d.id}>
                <button type="button" onClick={() => open(d)}>
                  <span>
                    <strong>{d.name}</strong>
                    <small>{d.specialty}</small>
                  </span>
                  <em>
                    {n}/{total}
                    <span className="home4-hide-m"> dấu hiệu</span>
                  </em>
                  <ArrowUpRight size={17} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="home4-signs-foot">
        <p className="home4-signs-result" aria-live="polite">
          {picked.length === 0 ? (
            'Chưa chọn dấu hiệu nào.'
          ) : allCount > 0 ? (
            <>
              <b>{allCount} bài</b> có {picked.length > 1 ? 'đủ các' : ''} dấu hiệu:{' '}
              {pickedNames.join(' + ')}
            </>
          ) : (
            <>
              Không bài nào có đủ cả {picked.length} dấu hiệu, <b>{anyCount} bài</b> có ít nhất một.
            </>
          )}
        </p>
        <div className="home4-signs-actions">
          {picked.length > 0 && (
            <button type="button" className="home4-signs-clear" onClick={() => setPicked([])}>
              <X size={15} aria-hidden="true" /> Bỏ chọn
            </button>
          )}
          <button
            type="button"
            className="home4-signs-go"
            onClick={() => (picked.length ? findSymptoms(picked) : navigate('symptoms'))}
          >
            {picked.length ? 'Xem kết quả' : 'Mở trang triệu chứng'}{' '}
            <ArrowRight size={17} aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
}

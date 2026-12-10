import { Plus, X } from 'lucide-react';
import type { Disease } from '../../../shared/types/index';

/** Phần hướng dẫn cho người đọc, đúng các mục trên trang bài. */
export type GuideForm = {
  aka: string;
  sites: string[];
  doctor: string;
  confused: { english_name: string; hint: string }[];
  care: string;
  contagion: string;
};
export const SITES: [string, string][] = [
  ['mat', 'Mặt'],
  ['da-dau', 'Da đầu, tóc'],
  ['mieng', 'Môi, miệng'],
  ['mong', 'Móng'],
  ['tay-chan', 'Bàn tay, bàn chân'],
  ['chi', 'Tay, chân'],
  ['than', 'Thân mình'],
  ['nep-gap', 'Nếp gấp, vùng kín'],
  ['toan-than', 'Toàn thân'],
];
const NOT_CONTAGIOUS = 'Không lây từ người sang người.';

export function guideForm(guide: Disease['guide']): GuideForm {
  return {
    aka: guide?.aka.join(', ') ?? '',
    sites: guide?.sites.map((s) => s.key) ?? [],
    doctor: guide?.doctor ?? '',
    confused: guide?.confused.map((c) => ({ ...c })) ?? [],
    care: guide?.care ?? '',
    contagion: guide?.contagion ?? '',
  };
}
export function guidePayload(form: GuideForm) {
  return {
    ...form,
    aka: form.aka
      .split(',')
      .map((a) => a.trim())
      .filter(Boolean),
    confused: form.confused.filter((c) => c.english_name && c.hint.trim()),
  };
}

export function GuideFields({
  value,
  onChange,
  articles,
  self,
}: {
  value: GuideForm;
  onChange: (next: GuideForm) => void;
  articles: Pick<Disease, 'english_name' | 'name'>[];
  self: string;
}) {
  const set = (patch: Partial<GuideForm>) => onChange({ ...value, ...patch });
  const setConfused = (index: number, patch: Partial<GuideForm['confused'][number]>) =>
    set({ confused: value.confused.map((c, i) => (i === index ? { ...c, ...patch } : c)) });
  const choices = articles
    .filter((a) => a.english_name !== self)
    .sort((a, b) => a.name.localeCompare(b.name, 'vi'));
  return (
    <fieldset className="guide-fields">
      <legend>Hướng dẫn cho người đọc</legend>
      <p className="muted">
        Để trống mục nào thì trang bài không hiện mục đó. Trợ lý AI và kết quả kiểm tra ảnh dùng
        chung nội dung này.
      </p>
      <label>
        Tên gọi khác (ngăn cách bằng dấu phẩy)
        <input
          value={value.aka}
          maxLength={600}
          placeholder="Ví dụ: hen, hen suyễn, suyễn"
          onChange={(e) => set({ aka: e.target.value })}
        />
      </label>
      <div className="guide-sites">
        <span>Vị trí hay gặp</span>
        <div className="chips">
          {SITES.map(([key, label]) => (
            <button
              type="button"
              key={key}
              className={'filter-chip ' + (value.sites.includes(key) ? 'selected' : '')}
              aria-pressed={value.sites.includes(key)}
              onClick={() =>
                set({
                  sites: value.sites.includes(key)
                    ? value.sites.filter((s) => s !== key)
                    : [...value.sites, key],
                })
              }
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <label>
        Khi nào cần đi khám
        <textarea
          value={value.doctor}
          maxLength={600}
          onChange={(e) => set({ doctor: e.target.value })}
        />
      </label>
      <label>
        Hướng xử trí thường gặp
        <textarea
          value={value.care}
          maxLength={800}
          onChange={(e) => set({ care: e.target.value })}
        />
      </label>
      <label>
        Có lây không
        <span className="guide-contagion">
          <input
            value={value.contagion}
            maxLength={400}
            placeholder="Để trống nếu chưa rõ"
            onChange={(e) => set({ contagion: e.target.value })}
          />
          <button
            type="button"
            className="button secondary"
            onClick={() => set({ contagion: NOT_CONTAGIOUS })}
          >
            Không lây
          </button>
        </span>
      </label>
      <div className="guide-confused">
        <span>Dễ nhầm với (tối đa 6)</span>
        {value.confused.map((c, i) => (
          <div className="guide-confused-row" key={i}>
            <select
              aria-label={`Bệnh dễ nhầm ${i + 1}`}
              value={c.english_name}
              onChange={(e) => setConfused(i, { english_name: e.target.value })}
            >
              <option value="">Chọn bài…</option>
              {choices.map((a) => (
                <option key={a.english_name} value={a.english_name}>
                  {a.name}
                </option>
              ))}
            </select>
            <input
              aria-label={`Cách phân biệt ${i + 1}`}
              value={c.hint}
              maxLength={200}
              placeholder="Cách phân biệt, ví dụ: Ngứa nhiều, không có vảy bạc"
              onChange={(e) => setConfused(i, { hint: e.target.value })}
            />
            <button
              type="button"
              className="icon-button"
              aria-label={`Bỏ bệnh dễ nhầm ${i + 1}`}
              onClick={() => set({ confused: value.confused.filter((_, j) => j !== i) })}
            >
              <X size={16} />
            </button>
          </div>
        ))}
        {value.confused.length < 6 && (
          <button
            type="button"
            className="text-button"
            onClick={() => set({ confused: [...value.confused, { english_name: '', hint: '' }] })}
          >
            <Plus size={15} /> Thêm bệnh dễ nhầm
          </button>
        )}
      </div>
    </fieldset>
  );
}

import { ArrowLeft, ArrowRight } from 'lucide-react';

type Props = { page: number; pageSize: number; total: number; onChange: (page: number) => void };
const format = (value: number) => value.toLocaleString('vi-VN');

export function LibraryPagination({ page, pageSize, total, onChange }: Props) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages <= 1) return null;
  const start = Math.max(1, Math.min(page - 2, pages - 4));
  const numbers = [
    ...new Set([1, ...Array.from({ length: Math.min(5, pages) }, (_, i) => start + i), pages]),
  ].sort((a, b) => a - b);
  return (
    <nav className="catalog-pagination" aria-label="Phân trang thư viện">
      <div className="catalog-page-controls">
        <button
          className="catalog-page-step"
          aria-label="Trang trước"
          disabled={page === 1}
          onClick={() => onChange(page - 1)}
        >
          <ArrowLeft size={16} aria-hidden="true" />
          <span>Trước</span>
        </button>
        <div className="catalog-page-numbers">
          {numbers.map((number, index) => (
            <span key={number} className="catalog-page-slot">
              {index > 0 && number - numbers[index - 1] > 1 && (
                <span className="catalog-page-ellipsis" aria-hidden="true">
                  …
                </span>
              )}
              <button
                aria-label={`Trang ${number}`}
                aria-current={page === number ? 'page' : undefined}
                onClick={() => onChange(number)}
              >
                {number}
              </button>
            </span>
          ))}
        </div>
        <span className="catalog-page-mobile">
          {page} / {pages}
        </span>
        <button
          className="catalog-page-step"
          aria-label="Trang tiếp theo"
          disabled={page >= pages}
          onClick={() => onChange(page + 1)}
        >
          <span>Tiếp</span>
          <ArrowRight size={16} aria-hidden="true" />
        </button>
      </div>
      <div className="catalog-page-footer">
        <p>
          Đang xem {format((page - 1) * pageSize + 1)}–{format(Math.min(page * pageSize, total))} /{' '}
          {format(total)} mục
        </p>
        <form
          className="catalog-page-jump"
          onSubmit={(event) => {
            event.preventDefault();
            const input = event.currentTarget.elements.namedItem('destination') as HTMLInputElement;
            const destination = Number(input.value);
            if (Number.isInteger(destination) && destination >= 1 && destination <= pages) {
              onChange(destination);
              input.value = '';
            }
          }}
        >
          <label htmlFor="catalog-destination">Đến trang</label>
          <input
            id="catalog-destination"
            name="destination"
            type="number"
            inputMode="numeric"
            min={1}
            max={pages}
            step={1}
            required
            placeholder={String(page)}
            aria-label={`Đến trang, từ 1 đến ${pages}`}
          />
          <button type="submit" aria-label="Đi đến trang đã nhập">
            <ArrowRight size={16} aria-hidden="true" />
          </button>
        </form>
      </div>
    </nav>
  );
}

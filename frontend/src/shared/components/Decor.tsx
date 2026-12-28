import { useEffect, useState } from 'react';
import { ArrowUp } from 'lucide-react';

export function PageHeading({
  title,
  description,
  variant = 'library',
}: {
  title: string;
  description: string;
  variant?: string;
}) {
  return (
    <div className={'page-intro page-banner banner-' + variant}>
      <div className="page-banner-copy">
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
    </div>
  );
}
export function BackToTop() {
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const update = () => setVisible(window.scrollY > 600);
    update();
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, []);
  return visible ? (
    <button
      className="back-to-top"
      aria-label="Lên đầu trang"
      onClick={() =>
        window.scrollTo({
          top: 0,
          behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches
            ? 'instant'
            : 'smooth',
        })
      }
    >
      <ArrowUp size={20} />
    </button>
  ) : null;
}

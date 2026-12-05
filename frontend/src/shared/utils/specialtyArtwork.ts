// Ảnh minh họa theo chuyên khoa (thư mục public/assets/library/illustrations/groups).
export const SPECIALTY_ARTWORK: Record<string, string> = {
  'Tim mạch': 'heart.webp',
  'Hô hấp': 'lungs.webp',
  'Thận & tiết niệu': 'kidney.webp',
  'Da liễu': 'skin.webp',
  'Thần kinh': 'brain.webp',
  'Cơ xương khớp': 'bone.webp',
  'Tai mũi họng': 'ear.webp',
  'Tiêu hóa': 'digestive.webp',
  'Nội tiết': 'endocrine.webp',
  Khác: 'general.webp',
};

export const specialtyArtworkSrc = (specialty?: string) =>
  '/assets/library/illustrations/groups/' + (SPECIALTY_ARTWORK[specialty || ''] || 'general.webp');

/** Ảnh cho thẻ bài: chỉ tranh minh họa riêng của bài, nếu không có thì ảnh chuyên khoa. Không dùng ảnh lâm sàng. */
export function coverFor(
  find: (en?: string, name?: string, id?: string) => { src: string } | undefined,
  d: { name?: string; title?: string; english_name?: string; id?: string; specialty?: string },
) {
  const cover = find(d.english_name, d.name || d.title, d.id ? String(d.id) : undefined);
  return cover &&
    cover.src.startsWith('/assets/library/illustrations/') &&
    !cover.src.includes('/groups/')
    ? cover.src
    : specialtyArtworkSrc(d.specialty);
}

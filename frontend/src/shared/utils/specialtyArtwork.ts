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

// Tranh minh họa riêng theo tên tiếng Anh của bài (public/assets/library/illustrations/<slug>.webp).
const NAMED_ARTWORK = new Set([
  'acanthosis-nigricans',
  'acne',
  'alopecia-areata',
  'asthma',
  'atopic-dermatitis',
  'chickenpox',
  'cold-sores',
  'contact-dermatitis',
  'dandruff',
  'discoid-eczema',
  'fungal-nail-infection',
  'hand-foot-and-mouth-disease',
  'ingrown-toenail',
  'melasma',
  'psoriasis',
  'type-2-diabetes',
  'vitiligo',
  'warts-and-verrucas',
]);
// Bài có tên tiếng Anh khác tên tệp tranh.
const ARTWORK_ALIASES: Record<string, string> = {
  'hives-urticaria': 'hives',
  'athletes-foot': 'athletes-foot',
  'ringworm-tinea': 'ringworm',
  'heat-rash-miliaria': 'heat-rash',
  'dyshidrotic-eczema-pompholyx': 'dyshidrotic-eczema',
  'hidradenitis-suppurativa-hs': 'hidradenitis-suppurativa',
  'shingles-herpes-zoster': 'shingles',
  'hay-fever': 'allergic-rhinitis',
};
const slugify = (value: string) =>
  value
    .toLowerCase()
    .replace(/['’]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

export function namedArtworkSrc(englishName?: string) {
  if (!englishName) return undefined;
  const slug = slugify(englishName);
  const file = ARTWORK_ALIASES[slug] ?? (NAMED_ARTWORK.has(slug) ? slug : undefined);
  return file ? `/assets/library/illustrations/${file}.webp` : undefined;
}

/**
 * Ảnh cho thẻ bài: tranh minh họa riêng của bài (theo mã bài, rồi theo tên), nếu không có thì ảnh
 * chuyên khoa. Không dùng ảnh lâm sàng.
 */
export function coverFor(
  find: (en?: string, name?: string, id?: string) => { src: string } | undefined,
  d: { name?: string; title?: string; english_name?: string; id?: string; specialty?: string },
) {
  const cover = find(d.english_name, d.name || d.title, d.id ? String(d.id) : undefined);
  if (
    cover &&
    cover.src.startsWith('/assets/library/illustrations/') &&
    !cover.src.includes('/groups/')
  )
    return cover.src;
  return namedArtworkSrc(d.english_name) ?? specialtyArtworkSrc(d.specialty);
}

const ILLUSTRATIONS = '/assets/library/illustrations/';

/**
 * Thuộc tính ảnh cho thẻ bài: dùng bản rộng 640px (scripts/content/make_thumbs.py tạo vào w640/)
 * và để trình duyệt chọn bản gốc khi khung ảnh lớn hoặc màn hình độ phân giải cao.
 * Nếu bản nhỏ chưa có (ảnh mới thêm, chưa chạy script), tự quay về ảnh gốc.
 */
export function cardImageProps(src: string, sizes: string) {
  const name = src.startsWith(ILLUSTRATIONS) ? src.slice(ILLUSTRATIONS.length) : '';
  if (!name || name.includes('/')) return { src };
  const small = `${ILLUSTRATIONS}w640/${name}`;
  return {
    src: small,
    srcSet: `${small} 640w, ${src} 1672w`,
    sizes,
    onError: (event: { currentTarget: HTMLImageElement }) => {
      const img = event.currentTarget;
      if (img.dataset.full) return;
      img.dataset.full = '1';
      img.removeAttribute('srcset');
      img.src = src;
    },
  };
}

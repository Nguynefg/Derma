/** Sửa cỡ ảnh ngay trên máy người dùng, trước khi tải lên. */

const MAX_BYTES = 5 * 1024 * 1024; // mức máy chủ nhận (image_analysis.py)
const MAX_PIXELS = 12_000_000;
const LONG_SIDE = 2400;
const MIN_SIDE = 224;
const TYPES = ['image/jpeg', 'image/png', 'image/webp'];

async function read(file: File): Promise<ImageBitmap> {
  if (!TYPES.includes(file.type)) throw new Error('Hãy chọn ảnh JPEG, PNG hoặc WebP.');
  try {
    return await createImageBitmap(file);
  } catch {
    throw new Error('Không đọc được ảnh này. Hãy chọn ảnh khác.');
  }
}

/** Vẽ vùng (x, y, w, h) của ảnh ra một tệp JPEG rộng × cao cho trước. */
async function redraw(
  image: ImageBitmap,
  [x, y, w, h]: [number, number, number, number],
  width: number,
  height: number,
  name: string,
): Promise<File> {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d')!;
  // Ảnh có nền trong suốt: lót trắng để không bị đen khi chuyển sang JPEG.
  context.fillStyle = '#fff';
  context.fillRect(0, 0, width, height);
  context.drawImage(image, x, y, w, h, 0, 0, width, height);
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, 'image/jpeg', 0.92),
  );
  if (!blob) throw new Error('Chưa xử lý được ảnh. Hãy thử ảnh khác.');
  return new File([blob], name.replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' });
}

/**
 * Ảnh máy chủ nhận được. Ảnh điện thoại thường quá 12 triệu điểm ảnh hoặc nặng hơn 5 MB thì thu nhỏ;
 * ảnh trong mức cho phép giữ nguyên tệp gốc.
 */
export async function fitImage(file: File): Promise<File> {
  const image = await read(file);
  try {
    const { width, height } = image;
    if (file.size <= MAX_BYTES && width * height <= MAX_PIXELS) return file;
    const scale = Math.min(1, LONG_SIDE / Math.max(width, height));
    return await redraw(
      image,
      [0, 0, width, height],
      Math.round(width * scale),
      Math.round(height * scale),
      file.name,
    );
  } finally {
    image.close();
  }
}

/** Cắt vuông ở giữa, dùng cho ảnh đại diện. */
export async function squareImage(file: File, side = 640): Promise<File> {
  const image = await read(file);
  try {
    const edge = Math.min(image.width, image.height);
    if (edge < MIN_SIDE)
      throw new Error(`Ảnh quá nhỏ. Mỗi chiều cần ít nhất ${MIN_SIDE} điểm ảnh.`);
    const size = Math.min(side, edge);
    const corner: [number, number] = [(image.width - edge) / 2, (image.height - edge) / 2];
    return await redraw(image, [...corner, edge, edge], size, size, 'avatar');
  } finally {
    image.close();
  }
}

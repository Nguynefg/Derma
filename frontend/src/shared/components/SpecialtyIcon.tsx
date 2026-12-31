import type { CSSProperties } from 'react';
import {
  Activity,
  BookOpen,
  Bone,
  Brain,
  Droplets,
  Ear,
  Hand,
  HeartPulse,
  Utensils,
  Wind,
} from 'lucide-react';

const ICONS = {
  'Da liễu': [Hand, '#d9485f'],
  'Tim mạch': [HeartPulse, '#d63a3a'],
  'Hô hấp': [Wind, '#1f7ae0'],
  'Tiêu hóa': [Utensils, '#b9650a'],
  'Thần kinh': [Brain, '#7a4fd0'],
  'Cơ xương khớp': [Bone, '#5b6b7f'],
  'Nội tiết': [Activity, '#0d8265'],
  'Tai mũi họng': [Ear, '#b8507e'],
  'Thận & tiết niệu': [Droplets, '#127e95'],
  // Tên chương ICD-11 (libraryArtwork.ts) khác tên chuyên khoa của bài viết.
  'Nội tiết, dinh dưỡng & chuyển hóa': [Activity, '#0d8265'],
  'Tiết niệu & sinh dục': [Droplets, '#127e95'],
} as const;

/** Biểu tượng màu của chuyên khoa; mục ngoài chín chuyên khoa dùng hình quyển sách. */
export function SpecialtyIcon({ name, size = 24 }: { name: string; size?: number }) {
  const [Icon, color] = ICONS[name as keyof typeof ICONS] ?? [BookOpen, '#4a5f85'];
  return (
    <span className="specialty-icon" style={{ '--c': color } as CSSProperties} aria-hidden="true">
      <Icon size={size} strokeWidth={1.8} />
    </span>
  );
}

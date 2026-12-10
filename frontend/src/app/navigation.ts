import { BookOpen, Layers3, ScanLine, Sparkles, Stethoscope } from 'lucide-react';
import type { Page } from '../shared/types/index';

// Tên trang hiện ở dòng "Trang chủ > …" phía trên nội dung.
export const pageNames: Record<Page, string> = {
  home: 'Tổng quan',
  library: 'Thư viện bệnh lý',
  questions: 'Trợ lý AI',
  symptoms: 'Tra cứu triệu chứng',
  images: 'Kiểm tra hình ảnh',
  history: 'Lịch sử tra cứu',
  sources: 'Nguồn tham khảo',
  admin: 'Quản trị nội dung',
  profile: 'Tài khoản cá nhân',
};
// Menu chính (thanh trên cùng). Trang chủ: bấm logo; Lịch sử, Nguồn: chân trang và menu "Thêm".
export const navItems = [
  { id: 'library', label: 'Thư viện', icon: BookOpen },
  { id: 'symptoms', label: 'Triệu chứng', icon: Stethoscope },
  { id: 'questions', label: 'Trợ lý AI', icon: Sparkles },
  { id: 'images', label: 'Kiểm tra ảnh', icon: ScanLine },
] as const;
// Thanh điều hướng dưới đáy trên điện thoại.
export const tabItems = [
  { id: 'home', label: 'Trang chủ', icon: Layers3 },
  { id: 'library', label: 'Thư viện', icon: BookOpen },
  { id: 'questions', label: 'Trợ lý', icon: Sparkles },
  { id: 'images', label: 'Ảnh da', icon: ScanLine },
] as const;

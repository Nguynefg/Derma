// Tên đơn vị xuất bản trong dữ liệu là tiếng Anh; giao diện hiện tên tiếng Việt.
const PUBLISHERS: [string, string][] = [
  ['NHS', 'Cơ quan Y tế Quốc gia Anh'],
  ['NIAMS', 'Viện Y tế Quốc gia Hoa Kỳ'],
  ['DermNet', 'DermNet, New Zealand'],
  ['World Health Organization', 'Tổ chức Y tế Thế giới'],
];

export const publisherVi = (name: string) =>
  PUBLISHERS.find(([prefix]) => name.startsWith(prefix))?.[1] || name;

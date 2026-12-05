/** Present legacy observation replies without altering or truncating their medical content. */
export function formatImageReport(reply: string): string {
  const legacy = reply.match(
    /^(?:Nhận xét từ ảnh, chưa được xác nhận bằng tài liệu nguồn\.\s*)?([\s\S]+?)\n\s*\nGiới hạn:\s*([\s\S]+?)\n\s*\nBước tiếp theo:\s*([\s\S]+)$/,
  );
  const note = 'Thông tin tham khảo, không thay thế chẩn đoán.';
  if (legacy) {
    return `### Dấu hiệu quan sát được\n${legacy[1].trim()}\n\n### Kết quả tham khảo\n${legacy[2].trim()}\n\n### Bước tiếp theo\n${legacy[3].trim()}\n\n${note}`;
  }
  return reply.includes(note) ? reply : `${reply}\n\n${note}`;
}

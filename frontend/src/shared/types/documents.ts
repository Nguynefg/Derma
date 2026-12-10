export type Passage = {
  document_id: string;
  document_version: number;
  title: string;
  content: string;
  source_url: string;
  publisher: string;
  usage_note: string;
  disease_id: string;
  disease_name: string;
  checksum: string;
};
export type Answer = {
  reply?: string;
  status: 'supported' | 'insufficient_evidence' | 'out_of_scope' | 'general' | 'external_result';
  message: string;
  method: string;
  passages: Passage[];
  external_sources?: { title: string; url: string }[];
  search_suggestions_html?: string;
  fallback?: { status: string; message?: string };
  /** Câu trả lời lấy đúng một phần của bài (có lây không, kiêng gì…). */
  answer?: ChatSectionAnswer;
  /** Dấu hiệu cần đi khám ngay có trong câu hỏi. */
  urgent?: ChatUrgent;
};
export type ChatSectionAnswer = {
  disease_id: string;
  slug: string;
  name: string;
  intent: string;
  label: string;
  section: string;
  found: boolean;
};
export type ChatUrgent = { title: string; message: string; flags: string[]; self_harm: boolean };
export type Doc = {
  id: string;
  disease_id: string;
  title: string;
  publisher: string;
  source_url: string;
  usage_note: string;
  published: boolean;
  version: number;
  content: string;
  checksum: string;
};
export type DocForm = Omit<Doc, 'id' | 'version' | 'checksum'> & {
  expected_version: number | null;
};

import type { WebSource } from '../../shared/components/WebSources';

/** Kiểu dữ liệu của trang Kiểm tra hình ảnh (khớp phản hồi /images/analyze). */
export type Quality = {
  status: 'needs_review' | 'no_obvious_issue';
  lighting: 'low' | 'high' | 'balanced';
  detail: 'limited' | 'visible';
  metrics: { brightness: number; contrast: number; detail_variance: number };
  issues: { code: string; message: string }[];
  notice: string;
};
export type Result = {
  disease_proposal?: {
    status: string;
    name?: string;
    disease_id?: string;
    pending_review?: boolean;
    image_labeled?: boolean;
    reason?: string;
  };
  status: string;
  reason?: string;
  message: string;
  observations?: string;
  observation_labels?: { id: string; name: string }[];
  width: number;
  height: number;
  original_width: number;
  original_height: number;
  crop: { x: number; y: number; width: number; height: number } | null;
  quality: Quality;
  model_version?: string;
  score_notice?: string;
  usage_note?: string;
  method?: string;
  group?: { label: string; name: string; score: number };
  top_groups?: TopGroup[];
  /** Lời khuyên đi khám sớm khi ảnh có nét giống tổn thương tiền ung thư hoặc ung thư da. */
  see_doctor?: { title: string; message: string };
  related_articles?: { disease_id: string; name: string }[];
  stored: boolean;
  /** Kho ảnh riêng đã đủ 50 ảnh nên ảnh này không được lưu. */
  storage_full?: boolean;
  submitted_for_review?: boolean;
  image_record_id?: string | null;
  database_match?: {
    status: 'matched' | 'missing_article' | 'inconclusive' | 'not_evaluated';
    message: string;
  };
  external_sources?: WebSource[];
  search_suggestions_html?: string;
  fallback?: {
    status: string;
    reason?: string;
    message?: string;
    model?: string;
    upstream_status?: number;
    error_kind?: string;
  };
  external_result?: {
    status: string;
    reply: string;
    evidence_status?: string;
    source_reply?: string;
    source_lookup?: { status: string; message?: string };
    external_sources?: WebSource[];
    search_suggestions_html?: string;
  };
  candidates?: {
    disease_id: string;
    slug?: string;
    name: string;
    score: number;
    english_name: string;
    category: string;
    summary: string;
    content_version: number;
    photo_scope?: { code: string; name: string; note: string };
    /** Bệnh dễ nhầm, lấy từ phần "Dễ nhầm với" của bài. */
    lookalikes?: { name: string; hint: string }[];
  }[];
};

export type Region = { x: number; y: number; width: number; height: number };
export const defaultRegion: Region = { x: 10, y: 10, width: 80, height: 80 };

/** Ba nhóm điểm cao nhất của mô hình ảnh. Điểm dùng để so sánh giữa các nhóm, không phải xác suất mắc bệnh. */
export type TopGroup = {
  label: string;
  name: string;
  score: number;
  related_articles?: {
    disease_id: string;
    slug?: string;
    name: string;
    lookalikes?: { name: string; hint: string }[];
  }[];
};

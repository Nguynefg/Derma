import { api, ApiError } from '../../shared/api/api';
import type { Answer } from '../../shared/types/documents';
import type { ImageChatContext } from './components/AssistantChat';
import { formatImageReport } from '../../shared/utils/imageReport';

type ImageAnswer = Answer & { image_context?: ImageChatContext };
type Analysis = {
  status: string;
  message: string;
  observations?: string;
  group?: { name: string };
  candidates?: { disease_id: string }[];
  related_articles?: { disease_id: string }[];
  fallback?: { status: string };
  external_result?: {
    reply: string;
    source_reply?: string;
    external_sources?: Answer['external_sources'];
    search_suggestions_html?: string;
  };
};

export async function askImage(
  file: File,
  question: string,
  signal: AbortSignal,
  allowExternal: boolean,
): Promise<ImageAnswer> {
  const form = new FormData();
  form.append('file', file);
  form.append('question', question);
  form.append('allow_external_ai', String(allowExternal));
  try {
    return await api<ImageAnswer>('/chat/image', { method: 'POST', body: form, signal });
  } catch (error) {
    // A server started before the chat endpoint was added can still analyze images.
    // Never retry paid analysis, authorization errors or rate limits through another route.
    if (!(error instanceof ApiError) || error.status !== 404 || signal.aborted) throw error;
  }
  form.append('analysis_mode', 'ai');
  form.append('image_type', 'clinical');
  form.append('save_image', 'false');
  let result: Analysis;
  try {
    result = await api<Analysis>('/images/analyze', { method: 'POST', body: form, signal });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404)
      throw new Error('Máy chủ chưa bật phân tích ảnh. Hãy khởi động lại web rồi gửi lại ảnh.', {
        cause: error,
      });
    throw error;
  }
  const external = result.external_result;
  const explanation = external?.reply
    ? formatImageReport(external.reply)
    : result.observations || result.message;
  const ids = [...(result.candidates || []), ...(result.related_articles || [])].map(
    (item) => item.disease_id,
  );
  return {
    status: 'insufficient_evidence',
    method: 'image-chat-compatible-v1',
    passages: [],
    message: 'Nhận xét tham khảo từ ảnh, chưa xác nhận chẩn đoán.',
    reply: [
      explanation,
      external?.source_reply,
      result.fallback?.status === 'unavailable'
        ? 'Hiện chưa thể hoàn tất phân tích bổ sung. Bạn có thể thử lại sau.'
        : '',
    ]
      .filter(Boolean)
      .join('\n\n'),
    image_context: {
      observations: (result.observations || result.group?.name || '').slice(0, 2000),
      explanation: explanation.slice(0, 3000),
      disease_ids: Array.from(new Set(ids)).slice(0, 3),
      external: Boolean(external),
    },
    external_sources: external?.external_sources || [],
    search_suggestions_html: external?.search_suggestions_html,
  };
}

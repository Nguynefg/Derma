import { Fragment, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  ArrowUp,
  BookOpen,
  Check,
  Copy,
  MessageCircle,
  Paperclip,
  Plus,
  RotateCcw,
  Sparkles,
  Square,
  X,
} from 'lucide-react';
import { publisherVi } from '../../../shared/utils/publisher';
import { api } from '../../../shared/api/api';
import { fitImage } from '../../../shared/utils/resizeImage';
import type { Answer, ChatSectionAnswer, ChatUrgent } from '../../../shared/types/documents';
import { openAtSection } from '../../../shared/utils/pendingSection';
import { WebSources } from '../../../shared/components/WebSources';
import { askImage } from '../imageChat';

export type ImageChatContext = {
  observations: string;
  explanation: string;
  disease_ids: string[];
  external?: boolean;
};
export type ChatTurn = {
  role: 'user' | 'assistant';
  content: string;
  image?: { url: string; name: string; file?: File; allowExternal?: boolean };
  image_context?: ImageChatContext;
  passages?: Answer['passages'];
  external_sources?: Answer['external_sources'];
  search_suggestions_html?: string;
  answer?: ChatSectionAnswer;
  urgent?: ChatUrgent;
};

// Render a small Markdown subset as React nodes; never interpret model output as HTML.
function citation(part: string, key: number, sources: Answer['external_sources']): ReactNode {
  const match = part.match(/^\[([^\]]+)\]\((https:\/\/[^\s)]+)\)$/);
  const source =
    match && sources?.find((s) => s.url.replace(/\(/g, '%28').replace(/\)/g, '%29') === match[2]);
  return source ? (
    <a key={key} href={source.url} target="_blank" rel="noopener noreferrer">
      {match![1]}
    </a>
  ) : (
    part
  );
}
function inline(text: string, sources: Answer['external_sources']): ReactNode {
  return text
    .split(/(\*\*[^*\n]+\*\*|`[^`\n]+`|\[[^\]\n]+\]\(https:\/\/[^\s)]+\)|\[\d{1,2}\])/g)
    .map((part, i) =>
      /^\[\d{1,2}\]$/.test(part) ? (
        <sup key={i} className="cite-mark">
          {part.slice(1, -1)}
        </sup>
      ) : part.startsWith('**') && part.endsWith('**') ? (
        <strong key={i}>{part.slice(2, -2)}</strong>
      ) : part.startsWith('`') && part.endsWith('`') ? (
        <code key={i}>{part.slice(1, -1)}</code>
      ) : (
        citation(part, i, sources)
      ),
    );
}
export function Reply({ text, sources }: { text: string; sources?: Answer['external_sources'] }) {
  const lines = text.split('\n');
  const blocks: ReactNode[] = [];
  for (let i = 0; i < lines.length; ) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }
    if (/^\s*```/.test(line)) {
      const label = line.trim().slice(3);
      const code: string[] = [];
      i++;
      while (i < lines.length && !/^\s*```/.test(lines[i])) code.push(lines[i++]);
      if (i < lines.length) i++;
      blocks.push(
        <div className="assistant-code" key={i}>
          {label && <small>{label}</small>}
          <pre>
            <code>{code.join('\n')}</code>
          </pre>
        </div>,
      );
    } else if (/^#{1,6}\s/.test(line)) {
      blocks.push(<h3 key={i}>{inline(line.replace(/^#{1,6}\s+/, ''), sources)}</h3>);
      i++;
    } else if (/^\s*(?:[-*+] |\d+[.)] )/.test(line)) {
      const ordered = /^\s*\d+[.)] /.test(line);
      const items: ReactNode[] = [];
      const pattern = ordered ? /^\s*\d+[.)] / : /^\s*[-*+] /;
      while (i < lines.length && pattern.test(lines[i])) {
        items.push(<li key={i}>{inline(lines[i].replace(pattern, ''), sources)}</li>);
        i++;
      }
      blocks.push(ordered ? <ol key={i}>{items}</ol> : <ul key={i}>{items}</ul>);
    } else {
      const paragraph: string[] = [line];
      i++;
      while (
        i < lines.length &&
        lines[i].trim() &&
        !/^\s*(?:```|#{1,6}\s|[-*+] |\d+[.)] )/.test(lines[i])
      )
        paragraph.push(lines[i++]);
      blocks.push(
        <p key={i}>
          {paragraph.map((p, j) => (
            <Fragment key={j}>
              {j > 0 && <br />}
              {inline(p, sources)}
            </Fragment>
          ))}
        </p>,
      );
    }
  }
  return <div className="assistant-reply">{blocks}</div>;
}

export function AssistantChat({
  turns,
  setTurns,
  context,
  clearContext,
  open,
  side,
}: {
  turns: ChatTurn[];
  setTurns: (turns: ChatTurn[]) => void;
  context: ImageChatContext | null;
  clearContext: () => void;
  open: (id: string) => void;
  /** Cột bên cạnh khung chat; nhận hàm gửi câu hỏi. */
  side?: (ask: (question: string) => void, busy: boolean) => ReactNode;
}) {
  const [input, setInput] = useState('');
  const [attachment, setAttachment] = useState<{
    file: File;
    url: string;
    /** Người dùng đã cho phép gửi ảnh này tới Gemini. */
    allowExternal: boolean;
  } | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const chosen = useRef<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [copied, setCopied] = useState<number | null>(null);
  const request = useRef<AbortController | null>(null);
  const thread = useRef<HTMLDivElement>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);
  const follow = useRef(true);
  useEffect(
    () => () => {
      request.current?.abort();
      chosen.current = null;
    },
    [],
  );
  useEffect(() => {
    const el = thread.current;
    if (!follow.current || !el) return;
    const answer = [...el.querySelectorAll<HTMLElement>('.assistant-turn.assistant')].at(-1);
    if (!busy && answer && turns.at(-1)?.role === 'assistant') {
      // Câu trả lời dài: đưa phần đầu vào tầm mắt, vì khung "Cần đi khám ngay" nằm ở đó.
      el.scrollTop += answer.getBoundingClientRect().top - el.getBoundingClientRect().top - 12;
    } else el.scrollTop = turns.length || busy ? el.scrollHeight : 0;
  }, [turns, busy]);
  useEffect(() => {
    if (textarea.current) {
      textarea.current.style.height = '0px';
      textarea.current.style.height =
        Math.min(180, Math.max(52, textarea.current.scrollHeight)) + 'px';
    }
  }, [input]);
  useEffect(() => {
    if (copied === null) return;
    const timer = window.setTimeout(() => setCopied(null), 2000);
    return () => window.clearTimeout(timer);
  }, [copied]);

  function stop() {
    request.current?.abort();
    request.current = null;
    setBusy(false);
    setNotice('Đã dừng chờ phản hồi. Bạn có thể gửi tin nhắn khác.');
  }
  function reset() {
    request.current?.abort();
    request.current = null;
    setTurns([]);
    clearContext();
    setInput('');
    chosen.current = null;
    setAttachment(null);
    setBusy(false);
    setError('');
    setNotice('');
    textarea.current?.focus();
  }
  async function chooseImage(file?: File) {
    if (busy) return;
    chosen.current = file ?? null;
    setError('');
    if (!file) {
      setAttachment(null);
      return;
    }
    try {
      const ready = await fitImage(file);
      const url = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result));
        reader.onerror = () => reject(new Error('Không đọc được ảnh. Hãy chọn ảnh khác.'));
        reader.readAsDataURL(ready);
      });
      if (chosen.current === file) setAttachment({ file: ready, url, allowExternal: false });
    } catch (e) {
      if (chosen.current === file) setError((e as Error).message);
    }
  }
  /** Gửi lại câu hỏi ở vị trí index, bỏ phần sau nó. */
  function resend(index: number) {
    const { content, image } = turns[index];
    if (image && !image.file) {
      setNotice('Đính kèm lại ảnh để phân tích lại.');
      return;
    }
    void send(
      content,
      turns.slice(0, index),
      image?.file
        ? { file: image.file, url: image.url, allowExternal: Boolean(image.allowExternal) }
        : null,
    );
  }
  async function send(value = input, history = turns, image = attachment) {
    const question = value.trim() || (image ? 'Hãy mô tả ảnh này và những điểm cần lưu ý.' : '');
    if (request.current || !question || question.length > 4000) return;
    const controller = new AbortController();
    request.current = controller;
    follow.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    setInput('');
    setAttachment(null);
    const pending: ChatTurn[] = [
      ...history,
      {
        role: 'user',
        content: question,
        image: image
          ? {
              url: image.url,
              name: image.file.name,
              file: image.file,
              allowExternal: image.allowExternal,
            }
          : undefined,
      },
    ];
    setTurns(pending);
    try {
      const imageContext =
        [...history].reverse().find((turn) => turn.image_context)?.image_context || context;
      const answer = image
        ? await askImage(image.file, question, controller.signal, image.allowExternal)
        : await api<Answer & { image_context?: ImageChatContext }>('/chat', {
            method: 'POST',
            signal: controller.signal,
            body: JSON.stringify({
              question,
              history: history
                .slice(-12)
                .map(({ role, content }) => ({ role, content: content.slice(0, 4000) })),
              image_context: imageContext,
              allow_external_ai: true,
            }),
          });
      if (controller.signal.aborted || request.current !== controller) return;
      setTurns([
        ...pending,
        {
          role: 'assistant',
          content:
            (answer.reply || answer.message) +
            (answer.fallback?.message ? '\n\n' + answer.fallback.message : ''),
          passages: answer.passages,
          external_sources: answer.external_sources,
          search_suggestions_html: answer.search_suggestions_html,
          image_context: answer.image_context,
          answer: answer.answer,
          urgent: answer.urgent,
        },
      ]);
    } catch (e) {
      if (!controller.signal.aborted && request.current === controller)
        setError((e as Error).message);
    } finally {
      if (request.current === controller) {
        request.current = null;
        setBusy(false);
      }
    }
  }
  async function copy(turn: ChatTurn, index: number) {
    try {
      await navigator.clipboard.writeText(turn.content);
      setCopied(index);
    } catch {
      setNotice('Chưa sao chép được. Bạn có thể chọn và sao chép nội dung trực tiếp.');
    }
  }
  return (
    <>
      <section
        className={`assistant-studio ${turns.length ? 'has-conversation' : 'is-welcome'}`}
        aria-label="Trò chuyện với trợ lý AI"
      >
        <header className="assistant-toolbar">
          <div className="assistant-brand">
            <div>
              <strong>Cuộc trò chuyện</strong>
            </div>
          </div>
          <button className="assistant-new" onClick={reset} aria-label="Hội thoại mới">
            <Plus size={17} />
            <span>Hội thoại mới</span>
          </button>
        </header>
        {context && (
          <aside className="assistant-image-context">
            <BookOpen size={18} />
            <div>
              <strong>Đang trao đổi về kết quả ảnh</strong>
              <p>
                {context.observations ||
                  context.explanation ||
                  'Bạn có thể hỏi thêm về các gợi ý trong kết quả.'}
              </p>
            </div>
            <button onClick={clearContext} disabled={busy} aria-label="Bỏ ngữ cảnh ảnh">
              <X size={17} />
            </button>
          </aside>
        )}
        <div
          className="assistant-thread"
          ref={thread}
          role="log"
          aria-label="Nội dung hội thoại"
          aria-live="polite"
          aria-relevant="additions text"
          onScroll={() => {
            const el = thread.current;
            if (el) follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 90;
          }}
        >
          {!turns.length && (
            <div className="assistant-welcome">
              <h2>Bạn muốn tìm hiểu điều gì?</h2>
              <p>Gõ câu hỏi ở ô bên dưới, hoặc bắt đầu bằng một câu gợi ý.</p>
              <div className="assistant-suggestions">
                {(context
                  ? [
                      ['Giải thích kết quả ảnh', 'Giải thích kết quả ảnh này giúp tôi'],
                      ['Tìm hiểu bước tiếp theo', 'Tôi nên lưu ý điều gì sau kết quả ảnh này?'],
                    ]
                  : [
                      ['Tìm hiểu sức khỏe', 'Giải thích bệnh vảy nến bằng ngôn ngữ dễ hiểu'],
                      ['Nhận biết dấu hiệu', 'Hen phế quản có những triệu chứng nào?'],
                      ['Chủ động phòng ngừa', 'Phòng ngừa đái tháo đường típ 2 như thế nào?'],
                    ]
                ).map(([title, prompt]) => (
                  <button key={title} onClick={() => void send(prompt)}>
                    <MessageCircle size={19} />
                    <strong>{title}</strong>
                    <span>{prompt}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
          {turns.map((turn, index) => (
            <article
              className={'assistant-turn ' + turn.role}
              key={index}
              aria-label={
                turn.role === 'user' ? 'Tin nhắn của bạn' : 'Câu trả lời của trợ lý Derma'
              }
            >
              <div className="assistant-turn-body">
                {turn.role === 'user' ? (
                  <>
                    {turn.image && (
                      <img
                        className="assistant-message-image"
                        src={turn.image.url}
                        alt={`Ảnh đính kèm: ${turn.image.name}`}
                      />
                    )}
                    <p className="assistant-user-text">{turn.content}</p>
                  </>
                ) : (
                  <>
                    {turn.urgent && (
                      <div className="assistant-urgent" role="alert">
                        <AlertTriangle size={20} aria-hidden="true" />
                        <div>
                          <strong>{turn.urgent.title}</strong>
                          <p>{turn.urgent.message}</p>
                        </div>
                      </div>
                    )}
                    <Reply text={turn.content} sources={turn.external_sources} />
                    {turn.answer && (
                      <button
                        className="assistant-section-link"
                        onClick={() => {
                          if (turn.answer!.found) openAtSection(turn.answer!.section);
                          open(turn.answer!.slug);
                        }}
                      >
                        {turn.answer.found
                          ? `Đọc phần "${turn.answer.label}" trong bài ${turn.answer.name}`
                          : `Đọc bài đầy đủ: ${turn.answer.name}`}
                        <ArrowRight size={16} aria-hidden="true" />
                      </button>
                    )}
                  </>
                )}
                {!!turn.passages?.length && (
                  <div className="assistant-references">
                    <span>
                      <BookOpen size={14} /> Đọc thêm trong thư viện
                    </span>
                    <div>
                      {turn.passages.map((p, i) => (
                        <button key={p.document_id} onClick={() => open(p.disease_id)}>
                          [{i + 1}] {p.disease_name}
                        </button>
                      ))}
                    </div>
                    <details>
                      <summary>Nguồn tham khảo ({turn.passages.length})</summary>
                      {turn.passages.map((p) => (
                        <a key={p.document_id} href={p.source_url} target="_blank" rel="noreferrer">
                          {publisherVi(p.publisher)} · {p.title}
                        </a>
                      ))}
                    </details>
                  </div>
                )}
                {turn.role === 'assistant' && (
                  <WebSources
                    sources={turn.external_sources}
                    suggestions={turn.search_suggestions_html}
                  />
                )}
                {turn.role === 'assistant' && (
                  <div className="assistant-actions">
                    <button
                      onClick={() => void copy(turn, index)}
                      aria-label="Sao chép câu trả lời"
                    >
                      {copied === index ? <Check size={15} /> : <Copy size={15} />}
                      {copied === index ? 'Đã sao chép' : 'Sao chép'}
                    </button>
                    {index === turns.length - 1 &&
                      index > 0 &&
                      turns[index - 1].role === 'user' && (
                        <button disabled={busy} onClick={() => resend(index - 1)}>
                          <RotateCcw size={15} /> Trả lời lại
                        </button>
                      )}
                  </div>
                )}
              </div>
            </article>
          ))}
          {busy && (
            <div className="assistant-thinking" role="status">
              <Sparkles size={18} />
              <span>Đang soạn câu trả lời</span>
              <i />
              <i />
              <i />
            </div>
          )}
          {/* Lỗi, bấm dừng, hoặc rời trang lúc đang chờ: câu hỏi cuối chưa có trả lời thì gửi lại được. */}
          {!busy && (error || turns.at(-1)?.role === 'user') && (
            <div className="assistant-error" role={error ? 'alert' : 'status'}>
              <p>{error || 'Câu hỏi này chưa có câu trả lời.'}</p>
              {turns.at(-1)?.role === 'user' && (
                <button onClick={() => resend(turns.length - 1)}>
                  <RotateCcw size={15} /> Gửi lại
                </button>
              )}
            </div>
          )}
        </div>
        <footer className="assistant-input-area">
          <form
            className="assistant-input-box"
            onSubmit={(e) => {
              e.preventDefault();
              void send();
            }}
          >
            <input
              type="file"
              ref={fileInput}
              accept="image/jpeg,image/png,image/webp"
              hidden
              aria-label="Chọn ảnh để hỏi trợ lý"
              onChange={(e) => {
                void chooseImage(e.target.files?.[0]);
                e.target.value = '';
              }}
            />
            {attachment && (
              <div className="assistant-attachment">
                <img src={attachment.url} alt="Ảnh sắp gửi" />
                <div>
                  <strong>{attachment.file.name}</strong>
                  <small>{Math.ceil(attachment.file.size / 1024)} KB</small>
                </div>
                <button
                  type="button"
                  aria-label="Bỏ ảnh đính kèm"
                  disabled={busy}
                  onClick={() => void chooseImage()}
                >
                  <X size={17} />
                </button>
              </div>
            )}
            {attachment && (
              <label className="assistant-consent">
                <input
                  type="checkbox"
                  checked={attachment.allowExternal}
                  disabled={busy}
                  onChange={(e) =>
                    setAttachment({ ...attachment, allowExternal: e.target.checked })
                  }
                />
                <span>
                  Cho phép gửi ảnh này tới Google Gemini để nhận xét thêm (không bắt buộc). Nếu
                  Gemini nêu được tên bệnh, một bản ảnh được chuyển cho quản trị viên duyệt và tự
                  xóa sau 30 ngày nếu không được duyệt.
                </span>
              </label>
            )}
            <textarea
              ref={textarea}
              aria-label="Tin nhắn cho trợ lý"
              placeholder="Hỏi về bệnh lý, dấu hiệu hoặc cách phòng ngừa…"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              maxLength={4000}
              rows={1}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  if (!busy) void send();
                }
              }}
            />
            <div className="assistant-input-bottom">
              <div className="assistant-composer-tools">
                <button
                  type="button"
                  className="assistant-attach"
                  aria-label="Đính kèm ảnh"
                  title="Thêm ảnh JPEG, PNG hoặc WebP"
                  disabled={busy}
                  onClick={() => fileInput.current?.click()}
                >
                  <Paperclip size={19} />
                </button>
                <span>
                  <small>{input.length}/4000</small>
                </span>
              </div>
              {busy ? (
                <button
                  type="button"
                  className="assistant-send"
                  onClick={stop}
                  aria-label="Dừng chờ phản hồi"
                >
                  <Square size={17} fill="currentColor" />
                </button>
              ) : (
                <button
                  type="submit"
                  className="assistant-send"
                  disabled={!input.trim() && !attachment}
                  aria-label="Gửi tin nhắn"
                >
                  <ArrowUp size={21} />
                </button>
              )}
            </div>
          </form>
          <div className="assistant-footnote">
            <span>
              AI có thể mắc lỗi. Hãy kiểm tra thông tin quan trọng; thông tin sức khỏe không thay
              thế việc khám bệnh.
            </span>
          </div>
          {notice && (
            <p className="assistant-notice" role="status">
              {notice}
            </p>
          )}
        </footer>
      </section>
      {side?.((question) => void send(question), busy)}
    </>
  );
}

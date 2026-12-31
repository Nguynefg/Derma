import { MessageCircle } from 'lucide-react';
import { PageHeading } from '../../shared/components/Decor';
import { AssistantChat, type ChatTurn, type ImageChatContext } from './components/AssistantChat';

/** Câu hỏi mẫu: thư viện đều có mục trả lời, không cần gọi Gemini. */
const QUESTIONS = [
  'Vảy nến có lây không?',
  'Ghẻ lây qua đường nào?',
  'Vảy nến dễ nhầm với bệnh gì?',
  'Khi nào mụn trứng cá cần đi khám?',
  'Chăm sóc viêm da cơ địa thế nào?',
  'Bệnh gút có triệu chứng gì?',
];

export function QuestionPage(props: {
  open: (id: string) => void;
  turns: ChatTurn[];
  setTurns: (turns: ChatTurn[]) => void;
  context: ImageChatContext | null;
  clearContext: () => void;
}) {
  return (
    <>
      <PageHeading
        variant="assistant"
        title="Trợ lý Derma"
        description="Hỏi về bệnh lý, dấu hiệu hoặc cách chăm sóc. Câu trả lời lấy từ bài viết trong thư viện và ghi rõ nguồn."
      />
      <div className={'assistant-page' + (props.turns.length ? ' has-turns' : '')}>
        <AssistantChat
          {...props}
          side={(ask, busy) => (
            <aside className="assistant-side" aria-label="Gợi ý và cách trả lời">
              <section>
                <h2>Câu hỏi thường gặp</h2>
                {QUESTIONS.map((question) => (
                  <button key={question} disabled={busy} onClick={() => ask(question)}>
                    <MessageCircle size={18} aria-hidden="true" />
                    {question}
                  </button>
                ))}
              </section>
              <section>
                <h2>Trợ lý trả lời thế nào?</h2>
                <ul>
                  <li>Lấy câu trả lời từ bài trong thư viện và chỉ rõ bài nào.</li>
                  <li>Thư viện chưa có thì nói rõ, hoặc tìm trên mạng và ghi nguồn.</li>
                  <li>Không kê thuốc và không đoán bệnh cho bạn.</li>
                </ul>
              </section>
            </aside>
          )}
        />
      </div>
    </>
  );
}

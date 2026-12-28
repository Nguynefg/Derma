import { AssistantChat, type ChatTurn, type ImageChatContext } from './components/AssistantChat';

export function QuestionPage(props: {
  open: (id: string) => void;
  turns: ChatTurn[];
  setTurns: (turns: ChatTurn[]) => void;
  context: ImageChatContext | null;
  clearContext: () => void;
}) {
  return (
    <div className="assistant-page">
      <AssistantChat {...props} />
      {!props.turns.length && (
        <section className="assistant-about">
          <h2>Trợ lý trả lời như thế nào?</h2>
          <div>
            <p>
              <strong>Vảy nến có lây không?</strong>
            </p>
            <p>Không lây từ người sang người.</p>
            <small>Trích từ bài Vảy nến, mục “Có lây không”.</small>
          </div>
          <p>
            Trợ lý lấy câu trả lời từ bài viết trong thư viện và chỉ rõ bài nào. Thư viện chưa có
            thì trợ lý nói rõ là chưa có, hoặc tìm trên mạng và ghi nguồn. Trợ lý không kê thuốc và
            không đoán bệnh cho bạn.
          </p>
        </section>
      )}
    </div>
  );
}

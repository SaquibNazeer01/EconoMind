import { ChatMessage } from "../types";

interface Props {
  message: ChatMessage;
}

export function MessageBubble({ message }: Props) {
  const isUser = message.role === "user";
  return (
    <div className={`message ${isUser ? "user" : "assistant"}`}>
      <div className="meta">
        <strong>{isUser ? "You" : "Assistant"}</strong>
        <span>{new Date(message.timestamp).toLocaleTimeString()}</span>
      </div>
      <p>{message.content}</p>
    </div>
  );
}

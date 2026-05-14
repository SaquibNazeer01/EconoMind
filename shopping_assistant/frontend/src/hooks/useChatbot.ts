import { useCallback, useEffect, useState } from "react";
import { fetchDeals, sendChat } from "../services/api";
import { ChatMessage, ChatRequestPayload, ChatResponse, DealItem } from "../types";

interface UseChatbotState {
  messages: ChatMessage[];
  lastResponse?: ChatResponse;
  isTyping: boolean;
  deals: DealItem[];
  error?: string;
  send: (payload: ChatRequestPayload) => Promise<void>;
}

const systemGreeting: ChatMessage = {
  role: "assistant",
  content:
    "Hi! I'm your Indian shopping buddy. Tell me your budget, category, or brand preferences and I'll fetch the best picks, deals, and review insights.",
  timestamp: new Date().toISOString(),
};

export function useChatbot(): UseChatbotState {
  const [messages, setMessages] = useState<ChatMessage[]>([systemGreeting]);
  const [lastResponse, setLastResponse] = useState<ChatResponse>();
  const [isTyping, setIsTyping] = useState(false);
  const [deals, setDeals] = useState<DealItem[]>([]);
  const [error, setError] = useState<string>();

  const send = useCallback(async (payload: ChatRequestPayload) => {
    if (!payload.message.trim()) {
      return;
    }
    const outgoing: ChatMessage = {
      role: "user",
      content: payload.message,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev: ChatMessage[]) => [...prev, outgoing]);
    setIsTyping(true);
    setError(undefined);
    try {
      const response = await sendChat(payload);
      setLastResponse(response);
      const assistantMessage: ChatMessage = {
        role: "assistant",
        content: response.assistant_message,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev: ChatMessage[]) => [...prev, assistantMessage]);
    } catch (err) {
      setError("Unable to reach chatbot backend. Please confirm it is running.");
    } finally {
      setIsTyping(false);
    }
  }, []);

  useEffect(() => {
    fetchDeals()
      .then(setDeals)
      .catch(() => setDeals([]));
  }, []);

  return { messages, lastResponse, isTyping, deals, error, send };
}

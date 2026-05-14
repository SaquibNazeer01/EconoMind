import { useMemo } from "react";
import { ChatInput } from "./components/ChatInput";
import { DealsTicker } from "./components/DealsTicker";
import { ImageCard } from "./components/ImageCard";
import { MessageBubble } from "./components/MessageBubble";
import { ProductCard } from "./components/ProductCard";
import { ReviewPanel } from "./components/ReviewPanel";
import { useChatbot } from "./hooks/useChatbot";
import { ChatRequestPayload, DealItem } from "./types";

function App() {
  const { messages, lastResponse, isTyping, deals, error, send } = useChatbot();

  const resolvedDeals: DealItem[] = useMemo(() => {
    return lastResponse?.deals?.length ? lastResponse.deals : deals;
  }, [deals, lastResponse]);

  const handleSend = (message: string, options: { includeImage: boolean }) => {
    const payload: ChatRequestPayload = {
      message,
      include_image_card: options.includeImage,
    };
    send(payload);
  };

  return (
    <div className="app-shell">
      <header>
        <div>
          <h1>Shopping Assistant</h1>
          <p>Powered by SERP API + Groq + Stability (isolated workflow)</p>
        </div>
        <span className="badge">Experimental</span>
      </header>

      <DealsTicker deals={resolvedDeals} />

      <div className="content">
        <section className="chat-panel">
          <div className="messages">
            {messages.map((message) => (
              <MessageBubble message={message} key={message.timestamp + message.content} />
            ))}
            {isTyping && <p className="typing">Assistant is typing…</p>}
          </div>
          {error && <p className="error">{error}</p>}
          <ChatInput onSend={handleSend} />
        </section>

        <section className="insights-panel">
          {lastResponse?.products?.length ? (
            <div>
              <h3>Recommended Products</h3>
              <div className="product-grid">
                {lastResponse.products.map((product) => (
                  <ProductCard product={product} key={product.title} />
                ))}
              </div>
            </div>
          ) : (
            <div className="placeholder">Ask for laptops, fashion, TVs, or gift ideas to see picks here.</div>
          )}

          <ReviewPanel insight={lastResponse?.review_insights} />
          <ImageCard card={lastResponse?.image_card} />
        </section>
      </div>
    </div>
  );
}

export default App;

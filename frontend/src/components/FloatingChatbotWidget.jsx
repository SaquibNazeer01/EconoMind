import React, { useMemo, useState } from 'react';
import './FloatingChatbotWidget.css';

const CHATBOT_API_BASE = process.env.REACT_APP_CHATBOT_API_URL || 'http://localhost:9000';
const QUICK_PROMPTS = [
  'Suggest a laptop under 50000 with SSD',
  'Budget smartwatch for men under 3000',
  'Compare Realme Buds vs OnePlus Buds',
];

const DEAL_KEYWORDS = ['deal', 'deals', 'offer', 'offers', 'discount', 'discounts', 'sale', 'sales', 'coupon', 'coupons', 'promotion', 'promo', 'bargain', 'flash sale', 'lightning deal'];

const isDealQuery = (text = '') => {
  const normalized = text.toLowerCase();
  return DEAL_KEYWORDS.some((keyword) => normalized.includes(keyword));
};

const formatTime = (iso) => {
  if (!iso) return '';
  try {
    return new Intl.DateTimeFormat('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(iso));
  } catch {
    return '';
  }
};

const FloatingChatbotWidget = () => {
  const introMessage = useMemo(
    () => ({
      id: 'intro',
      role: 'assistant',
      text: 'Namaste! I am your personal shopping co-pilot for Indian e-commerce. Ask me for deals, comparisons, or gift ideas anytime.',
      timestamp: new Date().toISOString(),
    }),
    []
  );

  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState(() => [introMessage]);
  const [input, setInput] = useState('');
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');

  const toggleWidget = () => setIsOpen((prev) => !prev);

  const sendMessage = async (event) => {
    event.preventDefault();
    if (!input.trim()) return;
    const question = input.trim();
    const shouldIncludeDeals = isDealQuery(question);
    const userMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      text: question,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setIsSending(true);
    setError('');

    try {
      const response = await fetch(`${CHATBOT_API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: question, include_image_card: false }),
      });

      if (!response.ok) {
        throw new Error('Chatbot backend unavailable');
      }

      const data = await response.json();
      const normalizedProducts = Array.isArray(data.products) ? data.products.slice(0, 3) : [];
      const normalizedDeals = shouldIncludeDeals && Array.isArray(data.deals) ? data.deals.slice(0, 3) : [];
      const reviewInsight = data.review_insight || data.review_insights;

      // Format recommended picks
      let picksText = '';
      if (normalizedProducts.length) {
        picksText += 'Recommended picks:';
        normalizedProducts.forEach((p, i) => {
          picksText += `\n${i + 1}. ${p.title} – ${p.price_text}`;
          if (p.rating) picksText += ` (${p.rating}★`;
          if (p.reviews_count) picksText += `, ${p.reviews_count} reviews`;
          if (p.rating) picksText += ')';
        });
      }

      // Format review pulse
      let reviewPulse = '';
      if (reviewInsight) {
        reviewPulse += `\nReview pulse: ${reviewInsight.summary}`;
        if (reviewInsight.value_score) {
          reviewPulse += ` (Value score: ${reviewInsight.value_score})`;
        }
        if (reviewInsight.pros?.length) {
          reviewPulse += `\nPros: ${reviewInsight.pros.join(', ')}`;
        }
        if (reviewInsight.cons?.length) {
          reviewPulse += `\nCons: ${reviewInsight.cons.join(', ')}`;
        }
      }

      // Format deals
      let dealsText = '';
      if (normalizedDeals.length) {
        dealsText += '\nDeal to watch:';
        normalizedDeals.forEach((d, i) => {
          dealsText += `\n${d.title}`;
          if (d.price) dealsText += ` – ${d.price}`;
          if (d.description) dealsText += `\n${d.description}`;
        });
      }

      let finalText = [picksText, reviewPulse, dealsText].filter(Boolean).join('\n\n');
      // If no products, deals, or review, use Groq general advice
      let isGeneralAdvice = false;
      if (!finalText && data.assistant_message) {
        finalText = data.assistant_message;
        isGeneralAdvice = true;
      }
      const assistantMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        text: finalText || 'Here are the best picks I could find for you!',
        isGeneralAdvice,
        timestamp: new Date().toISOString(),
        attachments:
          normalizedProducts.length || normalizedDeals.length
            ? {
                products: normalizedProducts,
                deals: normalizedDeals,
              }
            : undefined,
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      console.error(err);
      setError(
        `Assistant is offline (${CHATBOT_API_BASE}). Start the shopping assistant backend (uvicorn app.main:app --reload --port 9000).`
      );
      const fallbackMessage = {
        id: `assistant-${Date.now()}`,
        role: 'assistant',
        text: 'I could not reach our shopping brain right now. Once the backend is live, I will surface the best Indian deals instantly.',
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, fallbackMessage]);
    } finally {
      setIsSending(false);
    }
  };

  const handlePromptClick = (prompt) => {
    setInput(prompt);
    setIsOpen(true);
  };

  return (
    <div className="chatbot-widget" aria-live="polite">
      <button className="chatbot-toggle" onClick={toggleWidget} aria-label="Toggle shopping assistant">
        <span role="img" aria-hidden="true">🛍️</span>
        <span>Ask AI</span>
      </button>

      <div className={`chatbot-panel ${isOpen ? 'open' : ''}`}>
        <header className="chatbot-panel__header">
          <div>
            <p className="eyebrow">Shopping Assistant</p>
            <h4>Groq + SERP powered</h4>
          </div>
          <button className="close-btn" onClick={toggleWidget} aria-label="Close widget">✕</button>
        </header>

        <div className="chatbot-scroll">
          {messages.map((message) => (
            <div key={message.id} className={`chat-row chat-row--${message.role}`}>
              <div className="bubble">
                {message.role === 'assistant' && message.text ? (
                  <div className="response-table">
                    {message.isGeneralAdvice
                      ? <div className="response-row response-row--advice">{message.text}</div>
                      : message.text.split(/\n\n|\n/).map((block, idx) => {
                          // Special formatting for review pulse, pros, cons, deals
                          if (block.startsWith('Review pulse:')) {
                            return <div className="response-row response-row--pulse" key={idx}>{block}</div>;
                          }
                          if (block.startsWith('Pros:')) {
                            return <div className="response-row response-row--pros" key={idx}>{block}</div>;
                          }
                          if (block.startsWith('Cons:')) {
                            return <div className="response-row response-row--cons" key={idx}>{block}</div>;
                          }
                          if (block.startsWith('Deal to watch:') || block.startsWith('Deals')) {
                            return <div className="response-row response-row--deal" key={idx}>{block}</div>;
                          }
                          return block.trim() ? <div className="response-row" key={idx}>{block}</div> : null;
                        })}
                  </div>
                ) : message.text}
                {message.attachments && (
                  <div className="attachment-block">
                    {message.attachments.products?.length ? (
                      <div className="attachment-section">
                        <p className="attachment-heading">Recommended Picks</p>
                        <div className="product-table">
                          {message.attachments.products.map((product, idx) => (
                            <div className="product-row" key={product.title + idx}>
                              {product.link ? (
                                <a href={product.link} target="_blank" rel="noopener noreferrer" className="product-title">
                                  {idx + 1}. {product.title}
                                </a>
                              ) : (
                                <span className="product-title product-title--disabled">{idx + 1}. {product.title}</span>
                              )}
                              <div className="product-details">
                                <span className="product-price">{product.price_text || '—'}</span>
                                {product.rating && <span className="product-rating">⭐ {product.rating}</span>}
                                {product.reviews_count && <span className="product-reviews">{product.reviews_count} reviews</span>}
                                <span className="product-source">{product.source || 'Marketplace'}</span>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : null}
                    {message.attachments.deals?.length ? (
                      <div className="attachment-section">
                        <p className="attachment-heading">Fresh Deals</p>
                        <div className="attachment-list attachment-list--stack">
                          {message.attachments.deals?.map((deal) => (
                            <article key={deal.title} className="attachment-row">
                              <div>
                                <p className="attachment-row__title">{deal.title}</p>
                                <span className="attachment-row__source">{deal.source}</span>
                              </div>
                              {deal.link && (
                                <a href={deal.link} target="_blank" rel="noreferrer" className="attachment-row__link">
                                  View
                                </a>
                              )}
                            </article>
                          ))}
                        </div>
                      </div>
                    ) : null}
                  </div>
                )}
                <span className="timestamp">{formatTime(message.timestamp)}</span>
              </div>
            </div>
          ))}
          {isSending && <div className="typing">Thinking…</div>}
        </div>

        {error && <p className="chatbot-error">{error}</p>}

        <form className="chatbot-form" onSubmit={sendMessage}>
          <input
            type="text"
            placeholder="Ask for comparisons, gifts, or deals…"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            disabled={isSending}
          />
          <button type="submit" disabled={isSending || !input.trim()}>
            {isSending ? 'Sending…' : 'Send'}
          </button>
        </form>

        <div className="chatbot-hints">
          {QUICK_PROMPTS.map((prompt) => (
            <button
              type="button"
              key={prompt}
              onClick={() => handlePromptClick(prompt)}
              disabled={isSending}
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};

export default FloatingChatbotWidget;
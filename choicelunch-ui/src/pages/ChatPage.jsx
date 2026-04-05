import { useState, useRef, useEffect } from "react";
import { sendMessage, clearHistory, getChatHistory, getOrderHistory } from "../api/api";

const STARS = [1, 2, 3, 4, 5];

function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

function StarDisplay({ rating }) {
  if (!rating) return null;
  return (
    <span className="chat-order-stars">
      {STARS.map((s) => (s <= rating ? "★" : "☆")).join("")}
    </span>
  );
}

export default function ChatPage({ user, onRefresh }) {
  const [messages, setMessages]     = useState(null); // null = loading
  const [orders, setOrders]         = useState([]);
  const [showOrders, setShowOrders] = useState(false);
  const [input, setInput]           = useState("");
  const [loading, setLoading]       = useState(false);
  const bottomRef = useRef(null);

  const greeting = {
    role: "assistant",
    content: `Hi! I'm your ChoiceLunch assistant. I'm here to help you pick the best lunch for ${user.child_name}. What would you like to know?`,
  };

  // Load chat history + recent orders on mount
  useEffect(() => {
    Promise.all([
      getChatHistory(user.user_id),
      getOrderHistory(user.user_id),
    ])
      .then(([histData, orderData]) => {
        setMessages(histData.messages.length > 0 ? histData.messages : [greeting]);
        setOrders(orderData.slice(0, 5));
      })
      .catch(() => setMessages([greeting]));
  }, [user.user_id]);

  // Auto-scroll to latest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text || loading) return;

    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setInput("");
    setLoading(true);

    try {
      const data = await sendMessage(user.user_id, text);
      setMessages((prev) => [...prev, { role: "assistant", content: data.reply }]);
      // Refresh user profile in case the agent updated preferences
      onRefresh?.();
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: `Sorry, something went wrong: ${err.message}` },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleClear() {
    if (!confirm("Clear conversation history?")) return;
    try {
      await clearHistory(user.user_id);
      setMessages([{
        role: "assistant",
        content: `Fresh start! How can I help with ${user.child_name}'s lunch today?`,
      }]);
    } catch (err) {
      alert("Could not clear history: " + err.message);
    }
  }

  const QUICK_PROMPTS = [
    `What should ${user.child_name} eat today?`,
    "Are there any vegetarian options?",
    "What's safe for my child's allergies?",
    "Show me the cheapest options",
  ];

  return (
    <div className="chat-layout">
      <div className="chat-header">
        <div>
          <h2>Chat</h2>
          <p className="subtitle">Helping you choose lunch for {user.child_name}</p>
        </div>
        <div style={{ display: "flex", gap: ".5rem" }}>
          <button
            className={`btn-ghost ${showOrders ? "btn-ghost-active" : ""}`}
            onClick={() => setShowOrders((v) => !v)}
          >
            Orders{orders.length > 0 ? ` (${orders.length})` : ""}
          </button>
          <button onClick={handleClear} className="btn-ghost">Clear history</button>
        </div>
      </div>

      {/* Collapsible recent orders panel */}
      <div className={`chat-orders-panel ${showOrders ? "open" : ""}`}>
        <div className="chat-orders-inner">
          {orders.length === 0 ? (
            <p className="muted" style={{ padding: "0 .25rem" }}>No orders yet.</p>
          ) : (
            orders.map((o) => (
              <div key={o.order_id} className="chat-order-row">
                <div>
                  <div className="chat-order-name">{o.item_name}</div>
                  <div className="chat-order-meta">{formatDate(o.ordered_at)}</div>
                </div>
                <div className="chat-order-right">
                  <div className="chat-order-price">${o.price_dollars.toFixed(2)}</div>
                  <StarDisplay rating={o.rating} />
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="chat-messages">
        {messages === null ? (
          <p className="muted" style={{ padding: "1rem 0" }}>Loading conversation…</p>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className={`bubble-row ${msg.role === "user" ? "bubble-right" : "bubble-left"}`}>
              <div className={`bubble ${msg.role === "user" ? "bubble-user" : "bubble-bot"}`}>
                {msg.content.split("\n").map((line, j) => (
                  <span key={j}>{line}<br /></span>
                ))}
              </div>
            </div>
          ))
        )}
        {loading && (
          <div className="bubble-row bubble-left">
            <div className="bubble bubble-bot typing">
              <span /><span /><span />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="quick-prompts">
        {QUICK_PROMPTS.map((p) => (
          <button key={p} className="chip" onClick={() => setInput(p)}>
            {p}
          </button>
        ))}
      </div>

      <form onSubmit={handleSend} className="chat-input-row">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask anything about lunch…"
          disabled={loading}
          autoFocus
        />
        <button type="submit" className="btn-primary" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}

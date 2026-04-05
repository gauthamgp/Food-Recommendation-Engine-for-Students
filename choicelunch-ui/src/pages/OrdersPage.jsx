import { useEffect, useState } from "react";
import { getOrderHistory, rateOrder } from "../api/api";

const STARS = [1, 2, 3, 4, 5];

export default function OrdersPage({ user }) {
  const [orders, setOrders]   = useState([]);
  const [loading, setLoading] = useState(true);
  const [rating, setRating]   = useState({}); // orderId → selected star

  useEffect(() => {
    getOrderHistory(user.user_id)
      .then(setOrders)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [user.user_id]);

  async function handleRate(orderId, stars) {
    setRating((prev) => ({ ...prev, [orderId]: stars }));
    try {
      const updated = await rateOrder(user.user_id, orderId, stars);
      setOrders((prev) =>
        prev.map((o) => (o.order_id === orderId ? { ...o, rating: updated.rating } : o))
      );
    } catch (err) {
      alert("Could not save rating: " + err.message);
    }
  }

  function formatDate(iso) {
    return new Date(iso).toLocaleString();
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1>Order history</h1>
        <p className="subtitle">{user.child_name}'s past orders</p>
      </div>

      {loading ? (
        <p className="muted">Loading orders…</p>
      ) : orders.length === 0 ? (
        <div className="empty-state">
          <p>No orders yet.</p>
          <p className="muted">Go to the <a href="/menu">Menu</a> to place your first order.</p>
        </div>
      ) : (
        <div className="orders-list">
          {orders.map((order) => (
            <div key={order.order_id} className="order-card">
              <div className="order-top">
                <div>
                  <h3>{order.item_name}</h3>
                  <p className="muted">{formatDate(order.ordered_at)}</p>
                </div>
                <div className="order-price">${order.price_dollars.toFixed(2)}</div>
              </div>

              <div className="order-rating">
                <span className="label">Rate this meal:</span>
                <div className="stars">
                  {STARS.map((s) => {
                    const filled = s <= (rating[order.order_id] ?? order.rating ?? 0);
                    return (
                      <button
                        key={s}
                        className={`star ${filled ? "star-filled" : ""}`}
                        onClick={() => handleRate(order.order_id, s)}
                        title={`${s} star${s > 1 ? "s" : ""}`}
                      >
                        ★
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

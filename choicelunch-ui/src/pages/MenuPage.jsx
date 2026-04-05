import { useEffect, useState } from "react";
import { listMenuItems, placeOrder } from "../api/api";

const SPICE_LABELS = { 1: "Mild", 2: "Low", 3: "Medium", 4: "Hot", 5: "Very hot" };

export default function MenuPage({ user }) {
  const [items, setItems]         = useState([]);
  const [loading, setLoading]     = useState(true);
  const [ordering, setOrdering]   = useState(null); // item_id being ordered
  const [toast, setToast]         = useState("");
  const [filter, setFilter]       = useState("all");

  useEffect(() => {
    listMenuItems()
      .then(setItems)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  function showToast(msg) {
    setToast(msg);
    setTimeout(() => setToast(""), 3000);
  }

  async function handleOrder(item) {
    setOrdering(item.item_id);
    try {
      await placeOrder(user.user_id, item.item_id);
      showToast(`Ordered ${item.name}!`);
    } catch (err) {
      showToast(`Error: ${err.message}`);
    } finally {
      setOrdering(null);
    }
  }

  // Check if item has a conflicting allergen
  function isSafe(item) {
    const userAllergens = new Set(user.allergens || []);
    return !item.allergens.some((a) => userAllergens.has(a));
  }

  const categories = ["all", ...new Set(items.map((i) => i.category))];

  const visible = filter === "all" ? items : items.filter((i) => i.category === filter);

  return (
    <div className="page">
      {toast && <div className="toast">{toast}</div>}

      <div className="page-header">
        <h1>Menu</h1>
        <div className="filter-row">
          {categories.map((c) => (
            <button
              key={c}
              className={`chip ${filter === c ? "chip-active" : ""}`}
              onClick={() => setFilter(c)}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <p className="muted">Loading menu…</p>
      ) : (
        <div className="menu-grid">
          {visible.map((item) => {
            const safe = isSafe(item);
            return (
              <div key={item.item_id} className={`menu-card ${!safe ? "menu-card-unsafe" : ""}`}>
                <div className="menu-card-top">
                  <span className="menu-tag">{item.cuisine}</span>
                  {item.is_vegetarian && <span className="menu-tag menu-tag-veg">Veg</span>}
                  {!safe && <span className="menu-tag menu-tag-warn">Allergen</span>}
                </div>

                <h3>{item.name}</h3>
                <p className="menu-desc">{item.description}</p>

                <div className="menu-meta">
                  <span>{SPICE_LABELS[item.spice_level] || "Mild"} spice</span>
                  <span>${(item.price_cents / 100).toFixed(2)}</span>
                </div>

                {!safe && (
                  <p className="allergen-warning">
                    Contains: {item.allergens.filter((a) => (user.allergens || []).includes(a)).join(", ")}
                  </p>
                )}

                <button
                  className="btn-primary"
                  disabled={!safe || ordering === item.item_id}
                  onClick={() => handleOrder(item)}
                >
                  {ordering === item.item_id
                    ? "Ordering…"
                    : safe
                    ? "Order"
                    : "Not safe"}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

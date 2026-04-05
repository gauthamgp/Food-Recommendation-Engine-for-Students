import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getRecommendations, getCommunityRecommendations } from "../api/api";

function StarDisplay({ rating }) {
  if (!rating) return null;
  const full = Math.round(rating);
  return (
    <span className="community-stars">
      {"★".repeat(full)}{"☆".repeat(5 - full)}
      <span className="community-rating-num"> {rating.toFixed(1)}</span>
    </span>
  );
}

export default function DashboardPage({ user }) {
  const [recs, setRecs]           = useState([]);
  const [community, setCommunity] = useState(null); // null = loading
  const [recsLoading, setRecsLoading] = useState(true);

  useEffect(() => {
    // Load personal picks and community picks in parallel
    Promise.all([
      getRecommendations(user.user_id),
      getCommunityRecommendations(user.user_id),
    ]).then(([recsData, communityData]) => {
      setRecs(recsData.recommendations.slice(0, 3));
      setCommunity(communityData);
    }).catch(() => {
      setCommunity({ picks: [] });
    }).finally(() => setRecsLoading(false));
  }, [user.user_id]);

  return (
    <div className="page">
      <div className="dashboard-header">
        <div>
          <h1>Hi, {user.parent_name}!</h1>
          <p className="subtitle">
            Managing lunch for <strong>{user.child_name}</strong> · Grade {user.grade} · {user.school}
          </p>
        </div>
      </div>

      <div className="dashboard-grid">
        <Link to="/chat" className="dashboard-card">
          <div className="dashboard-icon">💬</div>
          <h3>Chat with AI</h3>
          <p>Ask for recommendations, check allergens, or update preferences.</p>
        </Link>
        <Link to="/menu" className="dashboard-card">
          <div className="dashboard-icon">🍱</div>
          <h3>Browse Menu</h3>
          <p>See all available items and order directly.</p>
        </Link>
        <Link to="/orders" className="dashboard-card">
          <div className="dashboard-icon">📋</div>
          <h3>Order History</h3>
          <p>View past orders and leave ratings.</p>
        </Link>
      </div>

      {/* Personal top picks */}
      <section className="section">
        <h2>Top picks for {user.child_name}</h2>
        {recsLoading ? (
          <p className="muted">Loading recommendations…</p>
        ) : recs.length === 0 ? (
          <p className="muted">No recommendations available right now.</p>
        ) : (
          <div className="rec-grid">
            {recs.map((item) => (
              <div key={item.name} className="rec-card">
                <div className="rec-name">{item.name}</div>
                <div className="rec-meta">
                  {item.cuisine} · {item.is_vegetarian ? "Vegetarian" : "Non-veg"}
                </div>
                <div className="rec-price">${(item.price_cents / 100).toFixed(2)}</div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Community picks — collaborative filtering */}
      <section className="section">
        <div className="community-header">
          <h2>Popular with similar families</h2>
          <span className="community-badge">Community picks</span>
        </div>
        {community === null ? (
          <p className="muted">Loading community picks…</p>
        ) : community.picks.length === 0 ? (
          <p className="muted">
            Community picks will appear here as more families with similar preferences place orders.
          </p>
        ) : (
          <>
            <p className="muted" style={{ marginBottom: ".75rem" }}>{community.message}</p>
            <div className="community-grid">
              {community.picks.map((item) => (
                <div key={item.name} className="community-card">
                  <div className="community-card-top">
                    <span className="menu-tag">{item.cuisine}</span>
                    {item.is_vegetarian && (
                      <span className="menu-tag menu-tag-veg">Veg</span>
                    )}
                  </div>
                  <div className="community-name">{item.name}</div>
                  <div className="community-desc">{item.description}</div>
                  <div className="community-meta">
                    <span className="community-orders">
                      {item.community_order_count} order{item.community_order_count !== 1 ? "s" : ""}
                    </span>
                    <StarDisplay rating={item.community_avg_rating} />
                  </div>
                  <div className="community-price">${(item.price_cents / 100).toFixed(2)}</div>
                </div>
              ))}
            </div>
          </>
        )}
      </section>

      {/* Profile summary */}
      <section className="section">
        <h2>Profile summary</h2>
        <div className="profile-summary">
          <div>
            <span className="label">Allergens</span>
            <span>{user.allergens?.length ? user.allergens.join(", ") : "none"}</span>
          </div>
          <div>
            <span className="label">Flavor preferences</span>
            <span>{user.flavor_preferences?.length ? user.flavor_preferences.join(", ") : "none"}</span>
          </div>
          <div>
            <span className="label">Dietary preference</span>
            <span>{user.dietary_preference || "none"}</span>
          </div>
        </div>
      </section>
    </div>
  );
}

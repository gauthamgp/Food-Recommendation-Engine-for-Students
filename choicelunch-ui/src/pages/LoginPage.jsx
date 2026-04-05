import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { getUserByEmail } from "../api/api";

export default function LoginPage({ onLogin }) {
  const navigate = useNavigate();
  const [email, setEmail]   = useState("");
  const [error, setError]   = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const user = await getUserByEmail(email.trim());
      onLogin(user);
      navigate("/dashboard");
    } catch (err) {
      setError("No account found for that email. Check the address or sign up.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page-center">
      <div className="card">
        <h1>Welcome back</h1>
        <p className="subtitle">Enter your parent email to continue.</p>

        {error && <div className="error-box">{error}</div>}

        <form onSubmit={handleSubmit} className="form">
          <label>
            Parent email
            <input
              type="email"
              required
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? "Looking up…" : "Continue"}
          </button>
        </form>

        <p className="mt">
          New here? <Link to="/signup">Create a profile</Link>
        </p>
      </div>
    </div>
  );
}

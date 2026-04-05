import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { signup } from "../api/api";

const ALLERGENS = ["peanuts", "dairy", "eggs", "gluten", "soy", "shellfish", "tree_nuts", "fish"];
const FLAVORS   = ["spicy", "savory", "sweet", "sour", "mild", "umami"];

export default function SignupPage({ onLogin }) {
  const navigate = useNavigate();
  const [error, setError]   = useState("");
  const [loading, setLoading] = useState(false);

  const [form, setForm] = useState({
    child_name:         "",
    school:             "",
    grade:              "",
    parent_name:        "",
    parent_email:       "",
    dietary_preference: "none",
    allergens:          [],
    flavor_preferences: [],
  });

  function toggle(field, value) {
    setForm((prev) => {
      const list = prev[field];
      return {
        ...prev,
        [field]: list.includes(value)
          ? list.filter((v) => v !== value)
          : [...list, value],
      };
    });
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const user = await signup({ ...form, grade: Number(form.grade) });
      onLogin(user);
      navigate("/dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page-center">
      <div className="card wide">
        <h1>Create your child's profile</h1>
        <p className="subtitle">
          Already have an account? <Link to="/login">Log in</Link>
        </p>

        {error && <div className="error-box">{error}</div>}

        <form onSubmit={handleSubmit} className="form">
          <h3>Child info</h3>
          <div className="form-row">
            <label>
              Child's name
              <input
                required
                value={form.child_name}
                onChange={(e) => setForm({ ...form, child_name: e.target.value })}
              />
            </label>
            <label>
              Grade
              <input
                required
                type="number"
                min="1"
                max="12"
                value={form.grade}
                onChange={(e) => setForm({ ...form, grade: e.target.value })}
              />
            </label>
          </div>
          <label>
            School
            <input
              required
              value={form.school}
              onChange={(e) => setForm({ ...form, school: e.target.value })}
            />
          </label>

          <h3>Parent info</h3>
          <div className="form-row">
            <label>
              Your name
              <input
                required
                value={form.parent_name}
                onChange={(e) => setForm({ ...form, parent_name: e.target.value })}
              />
            </label>
            <label>
              Email
              <input
                required
                type="email"
                value={form.parent_email}
                onChange={(e) => setForm({ ...form, parent_email: e.target.value })}
              />
            </label>
          </div>

          <h3>Dietary preference</h3>
          <select
            value={form.dietary_preference}
            onChange={(e) => setForm({ ...form, dietary_preference: e.target.value })}
          >
            {["none", "vegetarian", "vegan", "halal", "kosher"].map((v) => (
              <option key={v} value={v}>{v}</option>
            ))}
          </select>

          <h3>Allergens to avoid</h3>
          <div className="chip-group">
            {ALLERGENS.map((a) => (
              <button
                key={a}
                type="button"
                className={`chip ${form.allergens.includes(a) ? "chip-active" : ""}`}
                onClick={() => toggle("allergens", a)}
              >
                {a}
              </button>
            ))}
          </div>

          <h3>Flavor preferences</h3>
          <div className="chip-group">
            {FLAVORS.map((f) => (
              <button
                key={f}
                type="button"
                className={`chip ${form.flavor_preferences.includes(f) ? "chip-active" : ""}`}
                onClick={() => toggle("flavor_preferences", f)}
              >
                {f}
              </button>
            ))}
          </div>

          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? "Creating profile…" : "Create profile"}
          </button>
        </form>
      </div>
    </div>
  );
}

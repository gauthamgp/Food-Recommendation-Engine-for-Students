import { Link, useNavigate } from "react-router-dom";

export default function Navbar({ user, onLogout }) {
  const navigate = useNavigate();

  function handleLogout() {
    onLogout();
    navigate("/login");
  }

  return (
    <nav className="navbar">
      <div className="navbar-brand">
        <Link to="/dashboard">ChoiceLunch</Link>
      </div>

      {user && (
        <>
          <div className="navbar-links">
            <Link to="/chat">Chat</Link>
            <Link to="/menu">Menu</Link>
            <Link to="/orders">Orders</Link>
          </div>
          <div className="navbar-user">
            <span>{user.child_name}</span>
            <button onClick={handleLogout} className="btn-ghost">
              Logout
            </button>
          </div>
        </>
      )}
    </nav>
  );
}

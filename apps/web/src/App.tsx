import { useEffect, useState } from "react";
import Cockpit from "./Cockpit";
import LoginPage from "./LoginPage";
import { fetchMe, logout } from "./api";
import type { AuthUser } from "./types";

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    fetchMe()
      .then((current) => {
        if (active) setUser(current);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleLogout = async () => {
    try {
      await logout();
    } finally {
      setUser(null);
    }
  };

  if (loading) {
    return (
      <div className="auth-loading">
        <div className="brand-mark large">SB</div>
        <span>Проверка сессии…</span>
      </div>
    );
  }

  if (!user) {
    return <LoginPage onLogin={setUser} />;
  }

  return <Cockpit user={user} onLogout={handleLogout} />;
}

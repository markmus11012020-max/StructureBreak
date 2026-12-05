import { useCallback, useEffect, useState } from "react";
import BinanceSetup from "./BinanceSetup";
import Cockpit from "./Cockpit";
import LoginPage from "./LoginPage";
import { fetchBinanceAccounts, fetchMe, logout } from "./api";
import type { AuthUser, BinanceAccount } from "./types";

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [binanceAccounts, setBinanceAccounts] = useState<BinanceAccount[]>([]);
  const [setupOpen, setSetupOpen] = useState(false);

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

  const refreshBinance = useCallback(async (currentUser: AuthUser) => {
    try {
      const accounts = await fetchBinanceAccounts();
      setBinanceAccounts(accounts);
      const skipped = localStorage.getItem(`sb_binance_skipped_${currentUser.id}`);
      setSetupOpen(accounts.length === 0 && skipped !== "1");
    } catch {
      setBinanceAccounts([]);
    }
  }, []);

  useEffect(() => {
    if (!user) {
      setBinanceAccounts([]);
      setSetupOpen(false);
      return;
    }
    void refreshBinance(user);
  }, [refreshBinance, user]);

  const handleLogin = (currentUser: AuthUser) => {
    setUser(currentUser);
    void refreshBinance(currentUser);
  };

  const handleLogout = async () => {
    try {
      await logout();
    } finally {
      setUser(null);
      setBinanceAccounts([]);
      setSetupOpen(false);
    }
  };

  const closeSetup = () => {
    if (user && binanceAccounts.length === 0) {
      localStorage.setItem(`sb_binance_skipped_${user.id}`, "1");
    }
    setSetupOpen(false);
  };

  const savedSetup = async () => {
    if (user) {
      localStorage.removeItem(`sb_binance_skipped_${user.id}`);
      await refreshBinance(user);
    }
    setSetupOpen(false);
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
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <>
      <Cockpit
        user={user}
        onLogout={handleLogout}
        binanceConnected={binanceAccounts.length > 0}
        onOpenBinance={() => setSetupOpen(true)}
      />
      <BinanceSetup
        open={setupOpen}
        accounts={binanceAccounts}
        onClose={closeSetup}
        onSaved={() => void savedSetup()}
      />
    </>
  );
}

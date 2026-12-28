import { createContext, useContext, useState, type ReactNode } from "react";

export type AuthUser = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  account_type: "PATIENT" | "STAFF";
  permissions: string[];
};

type AuthContextValue = {
  user: AuthUser | null;
  token: string | null;
  loginSuccess: (token: string, user: AuthUser) => void;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function loadStoredUser(): AuthUser | null {
  try {
    const raw = sessionStorage.getItem("mediflow_user");
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem("mediflow_token"));
  const [user, setUser] = useState<AuthUser | null>(() => loadStoredUser());

  function loginSuccess(newToken: string, newUser: AuthUser) {
    sessionStorage.setItem("mediflow_token", newToken);
    sessionStorage.setItem("mediflow_user", JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
  }

  function logout() {
    sessionStorage.removeItem("mediflow_token");
    sessionStorage.removeItem("mediflow_user");
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, token, loginSuccess, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

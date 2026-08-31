import React, { createContext, useContext, useEffect, useState, useCallback, useRef } from "react";
import { Platform } from "react-native";
import * as WebBrowser from "expo-web-browser";
import * as Linking from "expo-linking";
import { storage } from "@/src/utils/storage";
import { api, TOKEN_KEY } from "@/src/api";

WebBrowser.maybeCompleteAuthSession();

// Emergent Google auth is single-use per session_id; dedupe across re-mounts / listeners.
const processedSessionIds = new Set<string>();

function extractSessionId(url: string | null | undefined): string | null {
  if (!url) return null;
  const m = url.match(/[?#&]session_id=([^&#]+)/);
  return m ? decodeURIComponent(m[1]) : null;
}

export type User = {
  id: string;
  email: string;
  mobile?: string;
  role: "member" | "youth_athlete" | "coach" | "admin" | "external_partner" | "guardian";
  name?: string;
  onboarded: boolean;
  pathway?: string;
  coach_id?: string;
  avatar?: string;
  app_unlocked?: boolean;
  unlocked_programs?: string[];
  profile?: any;
};

type AuthState = {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (data: { email: string; mobile: string; password: string; name: string }) => Promise<User>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  setUser: (u: User) => void;
  loginWithGoogle: () => Promise<void>;
  loginWithApple: (identityToken: string | null, fullName?: any) => Promise<void>;
};

const AuthContext = createContext<AuthState>({} as AuthState);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const capturedUrl = useRef<string | null>(null);

  const exchangeSession = useCallback(async (sessionId: string) => {
    if (!sessionId || processedSessionIds.has(sessionId)) return;
    processedSessionIds.add(sessionId);
    const res = await api.post("/auth/session", { session_id: sessionId });
    await storage.secureSet(TOKEN_KEY, res.session_token);
    setUser(res.user);
  }, []);

  const loadMe = useCallback(async () => {
    try {
      const token = await storage.secureGet(TOKEN_KEY, "");
      if (!token) {
        setUser(null);
        return;
      }
      const me = await api.get("/auth/me");
      setUser(me);
    } catch {
      await storage.secureRemove(TOKEN_KEY);
      setUser(null);
    }
  }, []);

  useEffect(() => {
    (async () => {
      await loadMe();
      setLoading(false);
    })();
  }, [loadMe]);

  // Handle the Google auth redirect (cold start + hot deep links + web URL).
  useEffect(() => {
    if (Platform.OS === "web") {
      const sid = extractSessionId(`${window.location.hash}&${window.location.search}`);
      if (sid) {
        exchangeSession(sid).finally(() => {
          try {
            window.history.replaceState(window.history.state, "", window.location.pathname);
          } catch {}
        });
      }
      return;
    }
    Linking.getInitialURL().then((u) => {
      const s = extractSessionId(u);
      if (s) exchangeSession(s).catch(() => {});
    });
    const sub = Linking.addEventListener("url", ({ url }) => {
      capturedUrl.current = url;
      const s = extractSessionId(url);
      if (s) exchangeSession(s).catch(() => {});
    });
    return () => sub.remove();
  }, [exchangeSession]);

  const loginWithGoogle = useCallback(async () => {
    const isWeb = Platform.OS === "web";
    const redirectUrl = isWeb ? window.location.origin + "/" : Linking.createURL("");
    const authUrl = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
    if (isWeb) {
      window.location.href = authUrl;
      return;
    }
    capturedUrl.current = null;
    const result = await WebBrowser.openAuthSessionAsync(authUrl, redirectUrl);
    let url: string | null = result.type === "success" ? result.url : null;
    if (!url) url = capturedUrl.current;
    if (!url) url = await Linking.getInitialURL();
    const sid = extractSessionId(url);
    if (!sid) throw new Error("Google sign-in was cancelled. Please try again.");
    await exchangeSession(sid);
  }, [exchangeSession]);

  // Apple verifies on-device and hands back an identity token; the server checks
  // its signature against Apple's keys before trusting anything inside it.
  const loginWithApple = useCallback(async (identityToken: string | null, fullName?: any) => {
    if (!identityToken) throw new Error("Apple sign-in did not return a token.");
    const res = await api.post("/auth/apple", { identity_token: identityToken, full_name: fullName ?? null });
    await storage.secureSet(TOKEN_KEY, res.access_token);
    setUser(res.user);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.post("/auth/login", { email, password });
    await storage.secureSet(TOKEN_KEY, res.access_token);
    setUser(res.user);
    return res.user as User;
  }, []);

  const register = useCallback(
    async (data: { email: string; mobile: string; password: string; name: string }) => {
      const res = await api.post("/auth/register", data);
      await storage.secureSet(TOKEN_KEY, res.access_token);
      setUser(res.user);
      return res.user as User;
    },
    [],
  );

  const logout = useCallback(async () => {
    await storage.secureRemove(TOKEN_KEY);
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refresh: loadMe, setUser, loginWithGoogle, loginWithApple }}>
      {children}
    </AuthContext.Provider>
  );
}

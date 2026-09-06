import React, { createContext, useContext, useEffect, useState, useCallback, useRef } from "react";
import { Platform } from "react-native";
import * as WebBrowser from "expo-web-browser";
import * as Google from "expo-auth-session/providers/google";
import { storage } from "@/src/utils/storage";
import { api, TOKEN_KEY } from "@/src/api";

WebBrowser.maybeCompleteAuthSession();

// Google's client ids are per platform and come from the build environment.
// Read once at module scope: the value cannot change between renders, which is
// what makes the guarded hook call below safe.
const GOOGLE_CLIENT_IDS = {
  clientId: process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID,
  iosClientId: process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID,
  androidClientId: process.env.EXPO_PUBLIC_GOOGLE_ANDROID_CLIENT_ID,
};
const GOOGLE_CONFIGURED = Object.values(GOOGLE_CLIENT_IDS).some(Boolean);

// Google issues its own client id per platform; all three are valid audiences
// and the server accepts any of them.
WebBrowser.maybeCompleteAuthSession();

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
  // Google returns an ID token straight to the app; the server verifies its
  // signature against Google's keys before trusting a word of it.
  // The hook throws outright when no client id is set, which would take the whole
  // AuthProvider - and so the entire app - down with it. Skipping it is safe
  // here because GOOGLE_CONFIGURED is fixed at build time, so hook order never
  // varies between renders.
  const google = GOOGLE_CONFIGURED
    ? // eslint-disable-next-line react-hooks/rules-of-hooks
      Google.useIdTokenAuthRequest(GOOGLE_CLIENT_IDS as any)
    : [null, null, null];
  const googleResponse: any = google[1];
  const promptGoogle: any = google[2];

  const signInWithIdToken = useCallback(async (idToken: string) => {
    const res = await api.post("/auth/google", { id_token: idToken });
    await storage.secureSet(TOKEN_KEY, res.access_token);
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

  // expo-auth-session hands the result back here rather than through a URL.
  useEffect(() => {
    const token = (googleResponse as any)?.params?.id_token;
    if (googleResponse?.type === "success" && token) {
      signInWithIdToken(token).catch(() => {});
    }
  }, [googleResponse, signInWithIdToken]);

  const loginWithGoogle = useCallback(async () => {
    if (!GOOGLE_CONFIGURED || !promptGoogle) {
      throw new Error("Google sign-in isn't set up yet. Use your email and password.");
    }
    const res = await promptGoogle();
    if (res?.type === "success") {
      const token = (res as any).params?.id_token;
      if (!token) throw new Error("Google did not return a sign-in token.");
      await signInWithIdToken(token);
      return;
    }
    // Dismissing the sheet is a normal outcome, not a failure to report.
    if (res?.type === "error") throw new Error("Google sign-in failed. Please try again.");
  }, [promptGoogle, signInWithIdToken]);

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

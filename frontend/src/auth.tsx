import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { Platform } from "react-native";
import Constants, { ExecutionEnvironment } from "expo-constants";
import * as WebBrowser from "expo-web-browser";
import * as Google from "expo-auth-session/providers/google";
import { storage } from "@/src/utils/storage";
import { api, TOKEN_KEY, setSignedOutHandler } from "@/src/api";

WebBrowser.maybeCompleteAuthSession();

// Google issues a client id per platform, baked in at build time. The server
// accepts any of them as the token's audience (GOOGLE_CLIENT_IDS on Render).
const WEB_CLIENT_ID = process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID;
const IOS_CLIENT_ID = process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID;

// Phones use Google's own sign-in SDK: the account sheet, saved accounts, and
// no browser redirect for Google to refuse. It is native code, so it is absent
// from Expo Go, where requiring it would throw.
let NativeGoogle: typeof import("@react-native-google-signin/google-signin") | null = null;
if (Platform.OS !== "web" && Constants.executionEnvironment !== ExecutionEnvironment.StoreClient) {
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    NativeGoogle = require("@react-native-google-signin/google-signin");
  } catch {
    NativeGoogle = null;
  }
}

// Android identifies the app by package name and signing key, but still needs
// the web client id to mint an ID token the server can verify. iOS needs its
// own client id as well, and the URL scheme app.config.js derives from it.
const NATIVE_GOOGLE_READY =
  !!NativeGoogle && !!WEB_CLIENT_ID && (Platform.OS !== "ios" || !!IOS_CLIENT_ID);
// The browser has no SDK, so the web build keeps the OAuth redirect flow.
const WEB_GOOGLE_READY = Platform.OS === "web" && !!WEB_CLIENT_ID;

/** Whether a Google button would work in this build. Hide it otherwise. */
export const GOOGLE_AVAILABLE = NATIVE_GOOGLE_READY || WEB_GOOGLE_READY;

if (NATIVE_GOOGLE_READY) {
  NativeGoogle!.GoogleSignin.configure({ webClientId: WEB_CLIENT_ID, iosClientId: IOS_CLIENT_ID });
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
  has_password?: boolean;
  consent?: { waiver?: any; privacy?: any };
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
  loginWithApple: (identityToken: string | null, fullName?: any, authorizationCode?: string | null) => Promise<void>;
};

const AuthContext = createContext<AuthState>({} as AuthState);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  // The web hook throws outright when no client id is set, which would take the
  // whole AuthProvider - and so the entire app - down with it. Skipping it is
  // safe because WEB_GOOGLE_READY is fixed at build time, so hook order never
  // varies between renders.
  const google = WEB_GOOGLE_READY
    ? // eslint-disable-next-line react-hooks/rules-of-hooks
      Google.useIdTokenAuthRequest({ clientId: WEB_CLIENT_ID })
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
    if (NATIVE_GOOGLE_READY) {
      const { GoogleSignin, isErrorWithCode, statusCodes } = NativeGoogle!;
      try {
        if (Platform.OS === "android") {
          await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
        }
        const res = await GoogleSignin.signIn();
        // Closing the account sheet is a normal outcome, not a failure to report.
        if (res.type !== "success") return;
        const token = res.data.idToken;
        if (!token) throw new Error("Google did not return a sign-in token.");
        await signInWithIdToken(token);
        return;
      } catch (e: any) {
        if (isErrorWithCode(e)) {
          if (e.code === statusCodes.IN_PROGRESS) return;
          if (e.code === statusCodes.PLAY_SERVICES_NOT_AVAILABLE) {
            throw new Error("Google sign-in needs Google Play services on this phone.");
          }
          throw new Error("Google sign-in failed. Please try again, or use your email.");
        }
        throw e;
      }
    }
    if (!WEB_GOOGLE_READY || !promptGoogle) {
      throw new Error("Google sign-in isn't available here. Use your email and password.");
    }
    const res = await promptGoogle();
    if (res?.type === "success") {
      const token = (res as any).params?.id_token;
      if (!token) throw new Error("Google did not return a sign-in token.");
      await signInWithIdToken(token);
      return;
    }
    if (res?.type === "error") throw new Error("Google sign-in failed. Please try again.");
  }, [promptGoogle, signInWithIdToken]);

  // Apple verifies on-device and hands back an identity token; the server checks
  // its signature against Apple's keys before trusting anything inside it.
  const loginWithApple = useCallback(async (identityToken: string | null, fullName?: any, authorizationCode?: string | null) => {
    if (!identityToken) throw new Error("Apple sign-in did not return a token.");
    // The one-time code lets the server revoke Apple's tokens if the account is
    // ever deleted, which Apple requires.
    const res = await api.post("/auth/apple", {
      identity_token: identityToken, full_name: fullName ?? null, authorization_code: authorizationCode ?? null,
    });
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
    // Forget the Google session too, or the next person to tap Google on this
    // phone is signed straight back in as the previous account.
    if (NATIVE_GOOGLE_READY) NativeGoogle!.GoogleSignin.signOut().catch(() => {});
  }, []);

  // When the server says this sign-in is over, go to the sign-in screen rather
  // than leave the member on screens whose every save quietly fails.
  useEffect(() => {
    setSignedOutHandler(() => { storage.secureRemove(TOKEN_KEY); setUser(null); });
    return () => setSignedOutHandler(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refresh: loadMe, setUser, loginWithGoogle, loginWithApple }}>
      {children}
    </AuthContext.Provider>
  );
}

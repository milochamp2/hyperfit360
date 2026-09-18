import { useState } from "react";
import { View, Pressable, ImageBackground, Platform } from "react-native";
import * as AppleAuthentication from "expo-apple-authentication";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { LinearGradient } from "expo-linear-gradient";
import { useAuth, GOOGLE_AVAILABLE } from "@/src/auth";
import { AppText, Button, Field, Logo, Motto } from "@/src/ui";
import { colors, space } from "@/src/theme";

export default function Login() {
  const { login, loginWithGoogle, loginWithApple } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [appleLoading, setAppleLoading] = useState(false);

  // Guideline 4.8: Apple sign-in must be offered wherever Google is. iOS only -
  // the native button does not exist elsewhere, and Apple does not require it there.
  const onApple = async () => {
    setAppleLoading(true); setError("");
    try {
      const cred = await AppleAuthentication.signInAsync({
        requestedScopes: [
          AppleAuthentication.AppleAuthenticationScope.FULL_NAME,
          AppleAuthentication.AppleAuthenticationScope.EMAIL,
        ],
      });
      await loginWithApple(cred.identityToken, cred.fullName, cred.authorizationCode);
    } catch (e: any) {
      // Cancelling is a normal outcome, not an error worth showing.
      if (e?.code !== "ERR_REQUEST_CANCELED") setError(e?.message || "Apple sign-in failed.");
    } finally { setAppleLoading(false); }
  };

  const onSubmit = async () => {
    setError("");
    setLoading(true);
    try {
      await login(email.trim(), password);
      // AuthGate handles redirect.
    } catch (e: any) {
      setError(e?.message || "Login failed");
    } finally {
      setLoading(false);
    }
  };

  const onGoogle = async () => {
    setError("");
    setGoogleLoading(true);
    try {
      await loginWithGoogle();
      // AuthGate handles redirect once the user is set.
    } catch (e: any) {
      setError(e?.message || "Google sign-in failed");
    } finally {
      setGoogleLoading(false);
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="login-screen">
      <ImageBackground
        // Bundled, not fetched: the first screen of the app should not depend on
        // someone else's CDN, a slow connection, or having signal at all.
        source={require("../assets/images/login-bg.jpg")}
        style={{ height: 300 }}
      >
        <LinearGradient
          colors={["rgba(8,11,13,0.4)", "rgba(8,11,13,0.85)", colors.surface]}
          style={{ flex: 1, justifyContent: "flex-end", padding: space.xl }}
        >
          <Logo size={30} />
          <Motto style={{ marginTop: 6 }} />
        </LinearGradient>
      </ImageBackground>

      <KeyboardAwareScrollView
        contentContainerStyle={{ padding: space.xl, paddingBottom: 40 }}
        bottomOffset={24}
        keyboardShouldPersistTaps="handled"
      >
        <AppText variant="h1">Welcome back</AppText>
        <AppText variant="body" style={{ marginBottom: space.xl }}>
          Log in to train with purpose and stay accountable.
        </AppText>

        <Field
          label="Email"
          placeholder="you@email.com"
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          keyboardType="email-address"
          testID="login-email"
        />
        <Field
          label="Password"
          placeholder="••••••••"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          testID="login-password"
        />
        {error ? <AppText variant="small" style={{ color: colors.error, marginBottom: space.sm }} testID="login-error">{error}</AppText> : null}

        <Button title="Log In" onPress={onSubmit} loading={loading} testID="login-submit" style={{ marginTop: space.sm }} />

        {/* Apple's button only exists on iOS, and Google's only once its client
            ids are in the build - a button that can only fail gets an app rejected. */}
        {Platform.OS === "ios" || GOOGLE_AVAILABLE ? (
        <View style={{ flexDirection: "row", alignItems: "center", gap: 12, marginVertical: space.lg }}>
          <View style={{ flex: 1, height: 1, backgroundColor: colors.border }} />
          <AppText variant="small" style={{ color: colors.faint }}>or</AppText>
          <View style={{ flex: 1, height: 1, backgroundColor: colors.border }} />
        </View>
        ) : null}

        {Platform.OS === "ios" ? (
          <AppleAuthentication.AppleAuthenticationButton
            buttonType={AppleAuthentication.AppleAuthenticationButtonType.CONTINUE}
            buttonStyle={AppleAuthentication.AppleAuthenticationButtonStyle.WHITE}
            cornerRadius={12}
            style={{ height: 48, marginBottom: space.md, opacity: appleLoading ? 0.7 : 1 }}
            onPress={onApple}
            testID="login-apple"
          />
        ) : null}

        {GOOGLE_AVAILABLE ? (
        <Pressable
          onPress={onGoogle}
          disabled={googleLoading}
          testID="login-google"
          style={{ flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 10, backgroundColor: "#fff", borderRadius: 12, paddingVertical: 13, opacity: googleLoading ? 0.7 : 1 }}
        >
          <Ionicons name="logo-google" size={18} color="#EA4335" />
          <AppText style={{ color: "#1F1F1F", fontFamily: "DMSans", fontWeight: "600", fontSize: 15 }}>
            {googleLoading ? "Connecting…" : "Continue with Google"}
          </AppText>
        </Pressable>
        ) : null}

        <Pressable onPress={() => router.push("/forgot-password")} style={{ marginTop: space.md, alignItems: "center" }} testID="go-forgot">
          <AppText variant="small" style={{ color: colors.brand }}>Forgot your password?</AppText>
        </Pressable>

        <Pressable onPress={() => router.push("/register")} style={{ marginTop: space.lg, alignItems: "center" }} testID="go-register">
          <AppText variant="body">
            New to HYPERFIT360? <AppText variant="body" style={{ color: colors.brand }}>Create account</AppText>
          </AppText>
        </Pressable>
      </KeyboardAwareScrollView>
    </View>
  );
}

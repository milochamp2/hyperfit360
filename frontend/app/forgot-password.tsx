import { useState } from "react";
import { View, Pressable } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Button, Field, Logo, Card } from "@/src/ui";
import { colors, space } from "@/src/theme";

export default function ForgotPassword() {
  const router = useRouter();
  const [step, setStep] = useState<"email" | "reset" | "done">("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [pw, setPw] = useState("");
  const [pw2, setPw2] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const requestCode = async () => {
    setError("");
    if (!email.trim()) { setError("Enter your email."); return; }
    setLoading(true);
    try {
      await api.post("/auth/forgot-password", { email: email.trim() });
      setStep("reset");
    } catch (e: any) {
      setError(e?.message || "Something went wrong.");
    } finally { setLoading(false); }
  };

  const submitReset = async () => {
    setError("");
    if (code.trim().length !== 6) { setError("Enter the 6-digit code from your email."); return; }
    if (pw.length < 6) { setError("Password must be at least 6 characters."); return; }
    if (pw !== pw2) { setError("Passwords do not match."); return; }
    setLoading(true);
    try {
      await api.post("/auth/reset-password", { email: email.trim(), code: code.trim(), new_password: pw });
      setStep("done");
    } catch (e: any) {
      setError(e?.message || "Could not reset your password.");
    } finally { setLoading(false); }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="forgot-screen">
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.xl, paddingTop: 72, paddingBottom: 40 }} bottomOffset={24} keyboardShouldPersistTaps="handled">
        <Pressable onPress={() => router.back()} testID="forgot-back" hitSlop={10} style={{ flexDirection: "row", alignItems: "center", gap: 6, marginBottom: space.xl }}>
          <Feather name="chevron-left" size={20} color={colors.subtle} />
          <AppText variant="small">Back to login</AppText>
        </Pressable>

        <Logo size={34} />

        {step === "email" ? (
          <>
            <AppText variant="h1" style={{ marginTop: space.xl }}>Forgot your password?</AppText>
            <AppText variant="body" style={{ marginTop: 6, marginBottom: space.xl }}>
              Enter your email and we&apos;ll send a 6-digit code to reset it.
            </AppText>
            <Field label="Email" placeholder="you@email.com" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" testID="forgot-email" />
            {error ? <AppText variant="small" style={{ color: colors.error, marginBottom: space.sm }} testID="forgot-error">{error}</AppText> : null}
            <Button title="Send Reset Code" icon="mail" onPress={requestCode} loading={loading} testID="forgot-send" style={{ marginTop: space.sm }} />
          </>
        ) : step === "reset" ? (
          <>
            <AppText variant="h1" style={{ marginTop: space.xl }}>Enter your code</AppText>
            <AppText variant="body" style={{ marginTop: 6, marginBottom: space.xl }}>
              We sent a 6-digit code to {email}. It expires in 15 minutes.
            </AppText>
            <Field label="6-digit code" placeholder="000000" value={code} onChangeText={(v: string) => setCode(v.replace(/[^0-9]/g, "").slice(0, 6))} keyboardType="number-pad" testID="forgot-code" />
            <Field label="New password" placeholder="At least 6 characters" value={pw} onChangeText={setPw} secureTextEntry testID="forgot-pw" />
            <Field label="Confirm new password" placeholder="Re-enter password" value={pw2} onChangeText={setPw2} secureTextEntry testID="forgot-pw2" />
            {error ? <AppText variant="small" style={{ color: colors.error, marginBottom: space.sm }} testID="forgot-error">{error}</AppText> : null}
            <Button title="Reset Password" icon="check" onPress={submitReset} loading={loading} testID="forgot-reset" style={{ marginTop: space.sm }} />
            <Pressable onPress={requestCode} disabled={loading} style={{ marginTop: space.lg, alignItems: "center" }} testID="forgot-resend">
              <AppText variant="small" style={{ color: colors.brand }}>Didn&apos;t get it? Resend code</AppText>
            </Pressable>
          </>
        ) : (
          <Card testID="forgot-done" style={{ marginTop: space.xxl, alignItems: "center", borderColor: colors.success }}>
            <Feather name="check-circle" size={34} color={colors.success} />
            <AppText variant="h2" style={{ marginTop: space.md, textAlign: "center" }}>Password updated</AppText>
            <AppText variant="body" style={{ textAlign: "center", marginTop: 6 }}>You can now log in with your new password.</AppText>
            <Button title="Back to Login" onPress={() => router.replace("/login")} testID="forgot-to-login" style={{ marginTop: space.lg, alignSelf: "stretch" }} />
          </Card>
        )}
      </KeyboardAwareScrollView>
    </View>
  );
}

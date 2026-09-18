import { useState } from "react";
import { View, Pressable } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter } from "expo-router";
import { useAuth } from "@/src/auth";
import { AppText, Button, Field, Header, Logo } from "@/src/ui";
import { colors, space } from "@/src/theme";

export default function Register() {
  const { register } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", mobile: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const set = (k: string) => (v: string) => setForm((f) => ({ ...f, [k]: v }));

  const onSubmit = async () => {
    setError("");
    if (!form.name.trim() || !form.email.trim() || form.password.length < 8) {
      setError("Add your name, email and a password of 8+ characters.");
      return;
    }
    setLoading(true);
    try {
      await register({ ...form, name: form.name.trim(), email: form.email.trim(), mobile: form.mobile.trim() });
      // AuthGate redirects to onboarding.
    } catch (e: any) {
      setError(e?.message || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="register-screen">
      <Header title="Create account" onBack={() => router.back()} />
      <KeyboardAwareScrollView
        contentContainerStyle={{ padding: space.xl, paddingBottom: 40 }}
        bottomOffset={24}
        keyboardShouldPersistTaps="handled"
      >
        <View style={{ alignItems: "center", marginBottom: space.xl }}>
          <Logo size={26} />
        </View>
        <AppText variant="body" style={{ marginBottom: space.lg }}>
          Sign up with your email. You&apos;ll complete a short screening and consent next.
        </AppText>

        <Field label="Full name" placeholder="Sam Carter" value={form.name} onChangeText={set("name")} testID="register-name" />
        <Field label="Email" placeholder="you@email.com" value={form.email} onChangeText={set("email")} autoCapitalize="none" keyboardType="email-address" testID="register-email" />
        <Field label="Mobile (optional)" placeholder="+61 400 000 000" value={form.mobile} onChangeText={set("mobile")} keyboardType="phone-pad" testID="register-mobile" />
        <Field label="Password" placeholder="Min 8 characters" value={form.password} onChangeText={set("password")} secureTextEntry testID="register-password" />

        {error ? <AppText variant="small" style={{ color: colors.error, marginBottom: space.sm }} testID="register-error">{error}</AppText> : null}

        <Button title="Continue" onPress={onSubmit} loading={loading} testID="register-submit" style={{ marginTop: space.sm }} />

        <Pressable onPress={() => router.back()} style={{ marginTop: space.xl, alignItems: "center" }} testID="go-login">
          <AppText variant="body">
            Already a member? <AppText variant="body" style={{ color: colors.brand }}>Log in</AppText>
          </AppText>
        </Pressable>
      </KeyboardAwareScrollView>
    </View>
  );
}

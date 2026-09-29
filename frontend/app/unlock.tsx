import { useState, useRef } from "react";
import { useRouter } from "expo-router";
import { View, ScrollView, Pressable, Platform, Linking } from "react-native";
import { CameraView, useCameraPermissions } from "expo-camera";
import { Feather, Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Button, Field, Card, Logo, Motto } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { DeleteAccountForm } from "@/src/DeleteAccount";

export default function Unlock() {
  const { refresh, logout } = useAuth();
  const router = useRouter();
  const [showDelete, setShowDelete] = useState(false);
  const [mode, setMode] = useState<"choose" | "scan" | "enter">("choose");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [permission, requestPermission] = useCameraPermissions();
  const scanned = useRef(false);

  const redeem = async (raw: string) => {
    const value = (raw || "").trim();
    if (!value) { setError("Enter a code first."); return; }
    setSubmitting(true);
    setError("");
    try {
      const res = await api.post("/access/redeem", { code: value });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      if (res.type === "app") {
        setSuccess("Access granted. Welcome to HYPERFIT360.");
        setTimeout(() => refresh(), 900);
      } else {
        setSuccess(`${res.program_name || "Program"} unlocked!`);
        setTimeout(() => { setSuccess(""); setMode("choose"); setCode(""); }, 1400);
      }
    } catch (e: any) {
      setError(e?.message || "Could not redeem this code.");
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error).catch(() => {});
    } finally {
      setSubmitting(false);
    }
  };

  const openScanner = async () => {
    setError("");
    if (Platform.OS === "web") { setError("Camera scanning isn't available on web — enter your code instead."); setMode("enter"); return; }
    if (!permission?.granted) {
      const res = await requestPermission();
      if (!res.granted) {
        if (!res.canAskAgain) {
          setError("Camera permission is blocked. Open Settings to enable it, or enter your code manually.");
        } else {
          setError("Camera access is needed to scan your code. You can also enter it manually.");
        }
        return;
      }
    }
    scanned.current = false;
    setMode("scan");
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="unlock-screen">
      <ScrollView contentContainerStyle={{ padding: space.xl, paddingTop: 72, paddingBottom: 60 }} keyboardShouldPersistTaps="handled">
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <Logo size={26} />
          <Pressable onPress={logout} testID="unlock-logout" hitSlop={10}><AppText variant="small">Sign out</AppText></Pressable>
        </View>

        <View style={{ alignItems: "center", marginTop: space.xxl }}>
          <View style={{ width: 76, height: 76, borderRadius: 38, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: colors.brandSecondary }}>
            <Ionicons name="lock-closed" size={34} color={colors.brand} />
          </View>
          <AppText variant="h1" style={{ marginTop: space.lg, textAlign: "center" }}>Members-only access</AppText>
          <AppText variant="body" style={{ textAlign: "center", marginTop: 6, maxWidth: 300 }}>
            Scan or enter the access code from your coach to unlock the app.
          </AppText>
          <Motto style={{ marginTop: space.md, fontSize: 12 }} />
        </View>

        {success ? (
          <Card testID="unlock-success" style={{ marginTop: space.xl, borderColor: colors.success, alignItems: "center" }}>
            <Feather name="check-circle" size={28} color={colors.success} />
            <AppText variant="h3" style={{ marginTop: 8, color: colors.success, textAlign: "center" }}>{success}</AppText>
          </Card>
        ) : mode === "scan" ? (
          <View style={{ marginTop: space.xl }}>
            <View style={{ width: "100%", aspectRatio: 1, borderRadius: radius.xl, overflow: "hidden", borderWidth: 1, borderColor: colors.brand }}>
              <CameraView
                style={{ flex: 1 }}
                facing="back"
                barcodeScannerSettings={{ barcodeTypes: ["qr"] }}
                onBarcodeScanned={({ data }) => {
                  if (scanned.current) return;
                  scanned.current = true;
                  redeem(data);
                }}
              />
              <View style={{ position: "absolute", top: "20%", left: "20%", width: "60%", height: "60%", borderWidth: 2, borderColor: colors.brand, borderRadius: radius.lg, pointerEvents: "none" }} />
            </View>
            <AppText variant="small" style={{ textAlign: "center", marginTop: space.md }}>Point your camera at the QR code</AppText>
            <Button title="Enter code manually" variant="ghost" icon="edit-2" onPress={() => setMode("enter")} testID="unlock-switch-enter" style={{ marginTop: space.md }} />
          </View>
        ) : mode === "enter" ? (
          <View style={{ marginTop: space.xl }}>
            <Field label="Access code" placeholder="e.g. HYPER-2026" value={code} onChangeText={(v: string) => setCode(v.toUpperCase())} autoCapitalize="characters" autoCorrect={false} testID="unlock-code-input" />
            <Button title="Unlock" icon="unlock" onPress={() => redeem(code)} loading={submitting} testID="unlock-submit" />
            {Platform.OS !== "web" ? (
              <Button title="Scan QR instead" variant="ghost" icon="camera" onPress={openScanner} testID="unlock-switch-scan" style={{ marginTop: space.md }} />
            ) : null}
          </View>
        ) : (
          <View style={{ marginTop: space.xl, gap: space.md }}>
            <Button title="Scan QR code" icon="camera" onPress={openScanner} testID="unlock-scan-btn" />
            <Button title="Enter code manually" variant="secondary" icon="edit-2" onPress={() => { setError(""); setMode("enter"); }} testID="unlock-enter-btn" />
          </View>
        )}

        {error ? (
          <View style={{ marginTop: space.lg }}>
            <AppText variant="small" style={{ color: colors.error, textAlign: "center" }} testID="unlock-error">{error}</AppText>
            {error.includes("Settings") ? (
              <Button title="Open Settings" variant="ghost" icon="settings" onPress={() => Linking.openSettings()} testID="unlock-open-settings" style={{ marginTop: space.md }} />
            ) : null}
          </View>
        ) : null}

        {/* Someone who installs the app without being a member lands here and
            nowhere else, so this screen has to explain how to get in, and let
            them read the policies and delete the account they just made. */}
        <Card style={{ marginTop: space.xxl }} testID="unlock-no-code">
          <AppText variant="h3">Don&apos;t have a code?</AppText>
          <AppText variant="body" style={{ marginTop: 6, color: colors.subtle }}>
            HYPERFIT360 is the member app for our gym in Mitcham, VIC. Your code comes with your
            membership. Ask your coach or the front desk, or get in touch and we&apos;ll help.
          </AppText>
          <Pressable onPress={() => Linking.openURL("tel:+61409732117").catch(() => {})} testID="unlock-call"
            style={{ flexDirection: "row", alignItems: "center", gap: 10, marginTop: space.md }}>
            <Feather name="phone" size={16} color={colors.brand} />
            <AppText variant="body" style={{ color: colors.brand }}>0409 732 117</AppText>
          </Pressable>
          <Pressable onPress={() => Linking.openURL("mailto:admin@hyperfit.com.au").catch(() => {})} testID="unlock-email"
            style={{ flexDirection: "row", alignItems: "center", gap: 10, marginTop: space.sm }}>
            <Feather name="mail" size={16} color={colors.brand} />
            <AppText variant="body" style={{ color: colors.brand }}>admin@hyperfit.com.au</AppText>
          </Pressable>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10, marginTop: space.sm }}>
            <Feather name="map-pin" size={16} color={colors.subtle} />
            <AppText variant="body" style={{ color: colors.subtle, flex: 1 }}>3/636 Whitehorse Road, Mitcham VIC 3132</AppText>
          </View>
        </Card>

        <View style={{ flexDirection: "row", justifyContent: "center", flexWrap: "wrap", gap: space.lg, marginTop: space.lg }}>
          {[["privacy", "Privacy"], ["terms", "Terms"], ["health", "Health & Safety"]].map(([slug, label]) => (
            <Pressable key={slug} onPress={() => router.push(`/legal/${slug}`)} testID={`unlock-legal-${slug}`} hitSlop={8}>
              <AppText variant="small" style={{ color: colors.subtle, textDecorationLine: "underline" }}>{label}</AppText>
            </Pressable>
          ))}
        </View>

        <Pressable onPress={() => setShowDelete((v) => !v)} testID="unlock-delete-toggle" hitSlop={8}
          style={{ alignItems: "center", marginTop: space.xl }}>
          <AppText variant="small" style={{ color: colors.faint }}>
            {showDelete ? "Keep my account" : "Delete this account"}
          </AppText>
        </Pressable>
        {showDelete ? (
          <Card style={{ marginTop: space.md, borderColor: colors.error + "66" }}>
            <DeleteAccountForm />
          </Card>
        ) : null}
      </ScrollView>
    </View>
  );
}

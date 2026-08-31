import { useState } from "react";
import { View, ScrollView, LayoutAnimation, Platform, UIManager, TextInput } from "react-native";
import { Ionicons, Feather } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

function Row({ icon, title, subtitle, open, onPress, testID, children }: any) {
  return (
    <Card testID={testID} onPress={onPress} style={{ padding: 0 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 14, padding: space.lg }}>
        <View style={{ width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center" }}>
          <Ionicons name={icon} size={20} color={colors.brand} />
        </View>
        <View style={{ flex: 1 }}>
          <AppText variant="h3" style={{ fontSize: 15 }}>{title}</AppText>
          <AppText variant="small">{subtitle}</AppText>
        </View>
        <Feather name={open ? "chevron-up" : "chevron-down"} size={18} color={colors.faint} />
      </View>
      {open ? (
        <View style={{ paddingHorizontal: space.lg, paddingBottom: space.lg, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: space.md, gap: 6 }}>
          {children}
        </View>
      ) : null}
    </Card>
  );
}

function Line({ label, value }: any) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 4 }}>
      <AppText variant="small">{label}</AppText>
      <AppText variant="body" style={{ color: colors.onSurface, flexShrink: 1, textAlign: "right" }}>{value || "—"}</AppText>
    </View>
  );
}

export default function Profile() {
  const { user, logout, refresh } = useAuth();
  const [open, setOpen] = useState<string | null>(null);
  const [delConfirm, setDelConfirm] = useState("");
  const [delPassword, setDelPassword] = useState("");
  const [delError, setDelError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const deleteAccount = async () => {
    setDeleting(true); setDelError(null);
    try {
      await api.del("/member/account", { confirm: delConfirm, password: delPassword || undefined });
      await logout();                       // no account left to stay signed in to
    } catch (e: any) {
      setDelError(e?.message || "Couldn't delete the account.");
    } finally { setDeleting(false); }
  };

  const p = user?.profile || {};
  const isYouth = user?.role === "youth_athlete";

  const [height, setHeight] = useState(p.height_cm != null ? String(p.height_cm) : "");
  const [weight, setWeight] = useState(p.weight_kg != null ? String(p.weight_kg) : "");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const bmi = (() => {
    const h = parseFloat(height), w = parseFloat(weight);
    if (h > 0 && w > 0) return (w / ((h / 100) * (h / 100))).toFixed(1);
    return null;
  })();

  const saveBody = async () => {
    setSaving(true); setSaved(false);
    try {
      const updated = await api.post("/member/profile", {
        height_cm: height ? parseFloat(height) : null,
        weight_kg: weight ? parseFloat(weight) : null,
      });
      if (updated) await refresh();
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch {} finally { setSaving(false); }
  };

  const expand = (k: string) => {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    setOpen(open === k ? null : k);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="profile-screen">
      <Header title="Profile & Settings" subtitle="Account, health and app preferences" />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card>
          <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
            <Avatar name={user?.name} size={60} />
            <View style={{ flex: 1 }}>
              <AppText variant="h2">{user?.name}</AppText>
              <AppText variant="small">{isYouth ? "Youth Athlete" : "Member"} · HYPERFIT360</AppText>
            </View>
          </View>
        </Card>

        <Row icon="person-outline" title="Personal Information" subtitle="Contact & emergency details" open={open === "personal"} onPress={() => expand("personal")} testID="profile-personal">
          <Line label="Email" value={user?.email} />
          <Line label="Mobile" value={user?.mobile} />
          <Line label="Emergency" value={(p.emergency_contact || {}).name} />
          {p.goals?.length ? <Line label="Goals" value={p.goals.join(", ")} /> : null}
        </Row>

        <Row icon="body-outline" title="Height & Weight" subtitle={`${p.height_cm ? p.height_cm + " cm" : "Add height"} · ${p.weight_kg ? p.weight_kg + " kg" : "Add weight"}`} open={open === "body"} onPress={() => expand("body")} testID="profile-body">
          <View style={{ flexDirection: "row", gap: 12 }}>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>Height (cm)</AppText>
              <TextInput testID="profile-height" value={height} onChangeText={setHeight} keyboardType="decimal-pad" placeholder="e.g. 178" placeholderTextColor={colors.faint}
                style={{ height: 44, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 }} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>Weight (kg)</AppText>
              <TextInput testID="profile-weight" value={weight} onChangeText={setWeight} keyboardType="decimal-pad" placeholder="e.g. 76" placeholderTextColor={colors.faint}
                style={{ height: 44, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 }} />
            </View>
          </View>
          {bmi ? <AppText variant="small" style={{ marginTop: 10, color: colors.subtle }}>BMI ≈ <AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{bmi}</AppText> — a rough guide only.</AppText> : null}
          <Button title={saved ? "Saved ✓" : "Save"} icon={saved ? "check" : "save"} small variant={saved ? "secondary" : "primary"} onPress={saveBody} loading={saving} testID="profile-body-save" style={{ marginTop: space.md }} />
        </Row>

        <Row icon="medkit-outline" title="Health & Limitations" subtitle="Injuries, warnings & consent" open={open === "health"} onPress={() => expand("health")} testID="profile-health">
          <Line label="Injuries" value={p.injuries} />
          <Line label="Restrictions" value={p.restrictions} />
          <Line label="Training history" value={p.training_history} />
        </Row>

        <Row icon="notifications-outline" title="Notifications" subtitle="Push, email & quiet hours" open={open === "notif"} onPress={() => expand("notif")} testID="profile-notif">
          <AppText variant="body">Notification preferences are managed by the club for now. More controls coming soon.</AppText>
        </Row>

        <Row icon="watch-outline" title="Connected Apps" subtitle="Wearables & future integrations" open={open === "apps"} onPress={() => expand("apps")} testID="profile-apps">
          <AppText variant="body">Wearable and watch integrations are coming soon — your runs can then sync automatically.</AppText>
        </Row>

        <Row icon="shield-checkmark-outline" title="Privacy & Consent" subtitle="Data access & sharing" open={open === "privacy"} onPress={() => expand("privacy")} testID="profile-privacy">
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><Feather name="check-circle" size={15} color={colors.success} /><AppText variant="body" style={{ color: colors.onSurface }}>Waiver & AU privacy accepted</AppText></View>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}><Feather name="check-circle" size={15} color={colors.success} /><AppText variant="body" style={{ color: colors.onSurface }}>Data sharing with coach: on</AppText></View>
          <AppText variant="small" style={{ marginTop: 4 }}>Consent is revocable. Contact the club to withdraw partner access or export/delete your data.</AppText>
        </Row>

        {isYouth ? (
          <Row icon="people-outline" title="Guardian / Parent" subtitle="Youth only" open={open === "guardian"} onPress={() => expand("guardian")} testID="profile-guardian">
            <Line label="Guardian" value={(p.guardian || {}).name} />
            <Line label="Guardian email" value={(p.guardian || {}).email} />
            <AppText variant="small" style={{ marginTop: 4 }}>Guardian communications are consent-controlled.</AppText>
          </Row>
        ) : null}

        <Row icon="help-circle-outline" title="Help & Support" subtitle="FAQs and contact" open={open === "help"} onPress={() => expand("help")} testID="profile-help">
          <AppText variant="body">Questions about your program? Message your coach from the Home screen, or ask the H360 AI assistant anytime.</AppText>
        </Row>

        <Row icon="information-circle-outline" title="About HYPERFIT360" subtitle="Version & legal" open={open === "about"} onPress={() => expand("about")} testID="profile-about">
          <Line label="App" value="HYPERFIT360" />
          <Line label="Version" value="1.0.0" />
          <AppText variant="small" style={{ marginTop: 4 }}>SELF. CARE. CLUB.</AppText>
        </Row>

        <Button title="Sign Out" variant="ghost" icon="log-out" onPress={logout} testID="profile-logout" style={{ marginTop: space.sm }} />

        {/* Deleting the account has to be possible from inside the app
            (App Store guideline 5.1.1(v)), and has to be hard to do by accident. */}
        <Row icon="trash-outline" title="Delete Account" subtitle="Permanently remove your account and data"
          open={open === "delete"} onPress={() => expand("delete")} testID="profile-delete">
          <AppText variant="small" style={{ color: colors.subtle, lineHeight: 19 }}>
            This erases your profile, training history, check-ins, nutrition and recovery
            logs, and disconnects Strava. Your posts in Community stay but are shown as
            "Former member". This cannot be undone.
          </AppText>
          <TextInput
            testID="delete-confirm"
            value={delConfirm}
            onChangeText={setDelConfirm}
            placeholder="Type DELETE to confirm"
            placeholderTextColor={colors.faint}
            autoCapitalize="characters"
            style={{ marginTop: space.md, height: 44, paddingHorizontal: 12, backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.body }}
          />
          <TextInput
            testID="delete-password"
            value={delPassword}
            onChangeText={setDelPassword}
            placeholder="Your password"
            placeholderTextColor={colors.faint}
            secureTextEntry
            style={{ marginTop: space.sm, height: 44, paddingHorizontal: 12, backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.body }}
          />
          {delError ? (
            <AppText testID="delete-error" variant="small" style={{ color: colors.error, marginTop: space.sm }}>{delError}</AppText>
          ) : null}
          <Button
            title="Delete my account"
            variant="danger"
            icon="trash-2"
            disabled={delConfirm !== "DELETE" || deleting}
            loading={deleting}
            onPress={deleteAccount}
            testID="delete-submit"
            style={{ marginTop: space.md }}
          />
        </Row>
      </ScrollView>
    </View>
  );
}

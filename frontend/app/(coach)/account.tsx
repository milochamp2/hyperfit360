import { useState } from "react";
import { View, ScrollView, Pressable, LayoutAnimation, Platform, UIManager } from "react-native";
import { useRouter } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { AppText, Header, Card, Button, Avatar } from "@/src/ui";
import { ChangePasswordForm } from "@/src/ChangePassword";
import { colors, space, radius, font } from "@/src/theme";

if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

const LEGAL_DOCS = [
  { slug: "privacy", title: "Privacy Policy" },
  { slug: "terms", title: "Terms of Use" },
  { slug: "health", title: "Health & Safety Disclaimer" },
];

const ROLE_LABEL: Record<string, string> = {
  admin: "Owner",
  coach: "Coach",
  external_partner: "Partner",
};

/** One expandable section. Only the header toggles it, so a tap on a field
 *  inside does not close the section and unmount what you are typing into. */
function Row({ icon, title, subtitle, open, onPress, testID, nav, children }: any) {
  return (
    <Card testID={testID} style={{ padding: 0 }}>
      <Pressable
        testID={`${testID}-toggle`}
        onPress={onPress}
        style={({ pressed }: any) => [
          { flexDirection: "row", alignItems: "center", gap: 14, padding: space.lg },
          pressed ? { opacity: 0.85 } : null,
        ]}
      >
        <View style={{ width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center" }}>
          <Ionicons name={icon} size={20} color={colors.brand} />
        </View>
        <View style={{ flex: 1 }}>
          <AppText variant="h3" style={{ fontSize: 15 }}>{title}</AppText>
          <AppText variant="small">{subtitle}</AppText>
        </View>
        <Feather name={nav ? "chevron-right" : open ? "chevron-up" : "chevron-down"}
          size={18} color={colors.faint} />
      </Pressable>
      {open ? (
        <View style={{ paddingHorizontal: space.lg, paddingBottom: space.lg, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: space.md, gap: 6 }}>
          {children}
        </View>
      ) : null}
    </Card>
  );
}

/**
 * The staff account screen.
 *
 * Coaches and owners had five tabs and none of them was their own account, so
 * the only password anyone on staff could change was somebody else's - and the
 * seeded owner password had no way of being changed at all.
 */
export default function CoachAccount() {
  const router = useRouter();
  const { user, logout } = useAuth();
  const [open, setOpen] = useState<string | null>(null);

  const expand = (k: string) => {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    setOpen(open === k ? null : k);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-account-screen">
      <Header title="Account" subtitle="Your sign-in and the club's documents" />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card>
          <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
            <Avatar name={user?.name} uri={user?.avatar} size={60} />
            <View style={{ flex: 1 }}>
              <AppText variant="h2">{user?.name}</AppText>
              <AppText variant="small">
                {ROLE_LABEL[user?.role || ""] || "Staff"} · HYPERFIT360
              </AppText>
              <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>{user?.email}</AppText>
            </View>
          </View>
        </Card>

        <Row icon="barbell-outline" title="Equipment" nav
          subtitle="Confirm what members can pick off the floor"
          onPress={() => router.push("/equipment")} testID="coach-equipment" />

        <Row icon="lock-closed-outline" title="Password"
          subtitle={user?.has_password === false ? "Set a password for email login" : "Change your password"}
          open={open === "password"} onPress={() => expand("password")} testID="coach-password">
          <ChangePasswordForm />
        </Row>

        <Row icon="document-text-outline" title="Legal" subtitle="Privacy, terms and health"
          open={open === "legal"} onPress={() => expand("legal")} testID="coach-legal">
          {LEGAL_DOCS.map((d) => (
            <Pressable
              key={d.slug}
              testID={`coach-legal-${d.slug}`}
              onPress={() => router.push(`/legal/${d.slug}`)}
              style={{ flexDirection: "row", alignItems: "center", paddingVertical: 10 }}
            >
              <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{d.title}</AppText>
              <Feather name="chevron-right" size={18} color={colors.faint} />
            </Pressable>
          ))}
        </Row>

        <Button title="Sign Out" variant="ghost" icon="log-out" onPress={logout}
          testID="coach-account-logout" style={{ marginTop: space.sm }} />

        <AppText variant="small" style={{ color: colors.faint, textAlign: "center", marginTop: space.sm, fontFamily: font.body }}>
          HYPERFIT360 · Hyper Fit Pty Ltd
        </AppText>
      </ScrollView>
    </View>
  );
}

import { useCallback, useState } from "react";
import { View, ScrollView, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function StatRow({ label, value, ok }: any) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.border }}>
      <AppText variant="body" style={{ color: colors.onSurface }}>{label}</AppText>
      <AppText style={{ fontFamily: font.displaySemi, fontSize: 16, color: ok ? colors.success : colors.brand }}>{value}</AppText>
    </View>
  );
}

export default function Youth() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState("");

  const load = useCallback(async () => {
    try { setData(await api.get("/member/home")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const emailParent = async () => {
    setSending(true); setSent("");
    try {
      const res = await api.post("/member/parent-email", {});
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSent(`Sent to ${res.sent_to}`);
    } catch (e: any) { setSent(e?.message || "No guardian email on file."); }
    finally { setSending(false); }
  };

  if (!data) return <Loading testID="youth-loading" />;
  const g = data.glance || {};

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="youth-screen">
      <Header title="Youth Athlete" subtitle="12-Week Personalised Program" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card style={{ borderColor: colors.brand }}>
          <AppText variant="label">Current focus</AppText>
          <AppText variant="h2" style={{ marginTop: 6, color: colors.brand }}>SPEED · POWER · CONFIDENCE</AppText>
          <AppText variant="small" style={{ marginTop: 4 }}>Personalised program based on your initial testing.</AppText>
        </Card>

        <Card>
          <AppText variant="label" style={{ marginBottom: 4 }}>This week</AppText>
          <StatRow label="Training completed" value={`${data.completed_this_week}/${data.weekly_target}`} ok={data.completed_this_week >= data.weekly_target} />
          <StatRow label="Readiness" value={g.readiness != null ? `${g.readiness}` : "—"} ok={g.readiness >= 65} />
          <StatRow label="Recovery sessions" value={g.recovery_this_week ?? 0} />
        </Card>

        <Card testID="youth-checkin" style={{ borderColor: data.checkin.due ? colors.brand : colors.border }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
            <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="clipboard" size={20} color={colors.brand} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="h3">Weekly check-in</AppText>
              <AppText variant="small">Training · Nutrition · Sleep · Recovery · Energy · Injuries</AppText>
            </View>
          </View>
          <Button
            title={data.checkin.due ? "Complete Check-in" : "Check-in Done ✓"}
            variant={data.checkin.due ? "primary" : "secondary"}
            small
            testID="youth-goto-checkin"
            style={{ marginTop: space.md }}
            onPress={() => router.push("/(member)/checkin")}
          />
        </Card>

        <Card testID="youth-assistant" onPress={() => router.push("/(member)/assistant")} style={{ borderColor: colors.brand }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
            <View style={{ width: 46, height: 46, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="sparkles" size={22} color={colors.brand} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="h3" style={{ fontSize: 16 }}>Assessment Assistant</AppText>
              <AppText variant="small">Get a progress report + target macros & training focus</AppText>
            </View>
            <Feather name="chevron-right" size={20} color={colors.faint} />
          </View>
        </Card>

        <Card>
          <AppText variant="label">Coach / guardian update</AppText>
          <AppText variant="body" style={{ marginTop: 6 }}>
            {data.checkin.last_reply || "Coach feedback will appear here after your check-in. A parent email can be sent on request."}
          </AppText>
          <Button title="Email progress to a parent" variant="secondary" icon="mail" small onPress={emailParent} loading={sending} testID="youth-parent-email" style={{ marginTop: space.md }} />
          {sent ? <AppText variant="small" style={{ color: colors.success, marginTop: 8 }} testID="youth-sent">{sent}</AppText> : null}
        </Card>

        <View style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", paddingHorizontal: 4 }}>
          <Feather name="shield" size={14} color={colors.faint} style={{ marginTop: 2 }} />
          <AppText variant="small" style={{ flex: 1, color: colors.faint }}>Guardian communication is consent-controlled. Talk to your coach about safety or any concerns.</AppText>
        </View>
      </ScrollView>
    </View>
  );
}

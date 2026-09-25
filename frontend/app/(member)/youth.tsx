import { useCallback, useState } from "react";
import { View, ScrollView, Platform, Pressable } from "react-native";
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
  const [plan, setPlan] = useState<any>(null);
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState("");

  const load = useCallback(async () => {
    try { setData(await api.get("/member/home")); } catch {}
    try { setPlan(await api.get("/member/youth")); } catch {}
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
      <Header title="Youth Athlete" subtitle="Youth Program" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card style={{ borderColor: colors.brand }}>
          <AppText variant="label">Current focus</AppText>
          <AppText variant="h2" style={{ marginTop: 6, color: colors.brand }}>SPEED · POWER · CONFIDENCE</AppText>
          <AppText variant="small" style={{ marginTop: 4 }}>Personalised program based on your initial testing.</AppText>
        </Card>

        {/* The coach's week, rest days included: a rest day is part of the plan,
            not a gap in it, so it is shown rather than left out. */}
        {plan ? (
          <Card testID="youth-week">
            <View style={{ flexDirection: "row", alignItems: "center" }}>
              <AppText variant="label" style={{ flex: 1 }}>Your week</AppText>
              <AppText variant="small" style={{ color: colors.brand, fontFamily: font.displaySemi }}>
                {plan.sessions_done}/{plan.sessions_planned} done
              </AppText>
            </View>

            {plan.week.map((d: any) => (
              <Pressable
                key={d.day}
                testID={`youth-day-${d.day}`}
                disabled={d.rest}
                onPress={() => router.push(`/session/${d.session_id}`)}
                style={{
                  flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 12,
                  borderTopWidth: 1, borderTopColor: colors.border, opacity: d.rest ? 0.65 : 1,
                }}
              >
                <View style={{
                  width: 44, height: 44, borderRadius: radius.md, alignItems: "center", justifyContent: "center",
                  backgroundColor: d.today ? colors.brandDim : colors.panel2,
                  borderWidth: d.today ? 1 : 0, borderColor: colors.brand,
                }}>
                  <AppText style={{ fontFamily: font.displaySemi, fontSize: 12, color: d.today ? colors.brand : colors.subtle }}>
                    {d.day.slice(0, 3).toUpperCase()}
                  </AppText>
                </View>

                <View style={{ flex: 1 }}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                    <AppText variant="h3" style={{ fontSize: 15 }}>{d.title}</AppText>
                    {d.duration_label ? (
                      <AppText variant="small" style={{ color: colors.subtle }}>· {d.duration_label}</AppText>
                    ) : null}
                  </View>
                  <AppText variant="small" style={{ marginTop: 2 }} numberOfLines={2}>
                    {d.subtitle || d.summary}
                  </AppText>
                  {!d.rest && !d.has_exercises ? (
                    <AppText variant="small" style={{ marginTop: 2, color: colors.warning }}>
                      Your coach is adding the exercises
                    </AppText>
                  ) : null}
                </View>

                {d.done ? (
                  <Feather name="check-circle" size={18} color={colors.success} />
                ) : d.rest ? (
                  <Feather name="moon" size={16} color={colors.faint} />
                ) : (
                  <Feather name="chevron-right" size={18} color={colors.faint} />
                )}
              </Pressable>
            ))}
          </Card>
        ) : null}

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


        {/* A youth athlete's coach is their mentor, and a question between
            sessions should not have to wait for the weekly check-in. */}
        <Card testID="youth-mentor">
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
            <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="chatbubbles" size={20} color={colors.brand} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="h3">Your mentor</AppText>
              <AppText variant="small">Ask a question about a session, a lift or how you are feeling.</AppText>
            </View>
          </View>
          <Button
            title="Message your mentor"
            icon="message-circle"
            variant="secondary"
            small
            testID="youth-message-mentor"
            style={{ marginTop: space.md }}
            onPress={() => router.push("/(member)/whatsapp?as=mentor")}
          />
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

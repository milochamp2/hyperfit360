import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, Modal, TextInput, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, ProgressBar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const STATUS: Record<string, { color: string; label: string }> = {
  complete: { color: colors.success, label: "Complete" },
  current: { color: colors.info, label: "Current" },
  upcoming: { color: colors.faint, label: "Upcoming" },
};

export default function TwelveWeek() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [enrolling, setEnrolling] = useState(false);
  const [parentModal, setParentModal] = useState(false);
  const [parentEmail, setParentEmail] = useState("");
  const [sending, setSending] = useState(false);
  const [sentMsg, setSentMsg] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try { setData(await api.get("/member/twelve-week")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const enroll = async () => {
    setEnrolling(true);
    try { await api.post("/member/twelve-week/enroll", {}); await load(); }
    catch {} finally { setEnrolling(false); }
  };

  const sendParent = async () => {
    setSending(true); setErr(""); setSentMsg("");
    try {
      const res = await api.post("/member/parent-email", parentEmail.trim() ? { email: parentEmail.trim() } : {});
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSentMsg(`Progress update sent to ${res.sent_to}`);
      setTimeout(() => { setParentModal(false); setSentMsg(""); setParentEmail(""); }, 1600);
    } catch (e: any) { setErr(e?.message || "Could not send."); }
    finally { setSending(false); }
  };

  if (!data) return <Loading testID="twelveweek-loading" />;

  if (!data.enrolled) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="twelveweek-screen">
        <Header title="12-Week Personalised" subtitle="Coach-led performance program" onBack={() => router.back()} />
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md }}>
          <Card style={{ alignItems: "center", paddingVertical: space.xxl }}>
            <View style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="ribbon" size={34} color={colors.brand} />
            </View>
            <AppText variant="h2" style={{ marginTop: space.lg, textAlign: "center" }}>Start your 12-week journey</AppText>
            <AppText variant="body" style={{ textAlign: "center", marginTop: 6 }}>
              A coached path: consult, program design, a baseline test, 12 weeks of tracked training, a final test and a final report.
            </AppText>
            <Button title="Enrol in the 12-Week Program" icon="ribbon" onPress={enroll} loading={enrolling} testID="twelveweek-enroll" style={{ marginTop: space.lg, alignSelf: "stretch" }} />
          </Card>
        </ScrollView>
      </View>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="twelveweek-screen">
      <Header title="12-Week Personalised" subtitle="Coach-led performance program" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        {/* Current phase banner */}
        <Card style={{ borderColor: colors.info }} testID="twelveweek-phase">
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ color: colors.info }}>Current phase</AppText>
              <AppText variant="display" style={{ fontSize: 34, marginTop: 2 }}>{data.phase}</AppText>
              {data.today_session ? <AppText variant="small">Today&apos;s session: {data.today_session}</AppText> : null}
            </View>
            {data.checkin_due ? (
              <View style={{ borderWidth: 1, borderColor: colors.warning, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
                <AppText style={{ color: colors.warning, fontFamily: font.displaySemi, fontSize: 10 }}>CHECK-IN DUE</AppText>
              </View>
            ) : null}
          </View>
          <ProgressBar value={data.progress_pct} color={colors.info} style={{ marginTop: space.md }} />
        </Card>

        {/* Program journey */}
        <AppText variant="label" style={{ marginTop: space.sm }}>Program journey</AppText>
        {data.stages.map((s: any, i: number) => {
          const st = STATUS[s.status] || STATUS.upcoming;
          const last = i === data.stages.length - 1;
          return (
            <View key={s.key} style={{ flexDirection: "row", gap: 12 }} testID={`stage-${s.key}`}>
              <View style={{ alignItems: "center" }}>
                <View style={{ width: 26, height: 26, borderRadius: 13, backgroundColor: s.status === "complete" ? colors.success : "transparent", borderWidth: 1.5, borderColor: st.color, alignItems: "center", justifyContent: "center" }}>
                  {s.status === "complete" ? <Ionicons name="checkmark" size={15} color={colors.onBrand} />
                    : s.status === "current" ? <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: colors.info }} /> : null}
                </View>
                {!last ? <View style={{ width: 2, flex: 1, backgroundColor: colors.border, marginVertical: 4 }} /> : null}
              </View>
              <Card style={{ flex: 1, marginBottom: space.xs, paddingVertical: space.md }}>
                <View style={{ flexDirection: "row", alignItems: "center" }}>
                  <AppText variant="h3" style={{ fontSize: 15, flex: 1 }}>{s.title}</AppText>
                  <View style={{ backgroundColor: st.color + "22", borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 3 }}>
                    <AppText style={{ color: st.color, fontFamily: font.displaySemi, fontSize: 10, letterSpacing: 0.4 }}>{st.label.toUpperCase()}</AppText>
                  </View>
                </View>
                {s.detail ? <AppText variant="small" style={{ marginTop: 4 }}>{s.detail}</AppText> : null}
                {s.cta && s.route ? (
                  <Pressable testID={`stage-cta-${s.key}`} onPress={() => router.push(s.route as any)} style={{ flexDirection: "row", alignItems: "center", gap: 4, marginTop: space.sm }}>
                    <AppText variant="small" style={{ color: colors.brand }}>{s.cta}</AppText>
                    <Feather name="arrow-right" size={13} color={colors.brand} />
                  </Pressable>
                ) : null}
              </Card>
            </View>
          );
        })}

        <Card testID="tw-assistant" onPress={() => router.push("/(member)/assistant")} style={{ borderColor: colors.brand, marginTop: space.sm }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
            <View style={{ width: 46, height: 46, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="sparkles" size={22} color={colors.brand} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="h3" style={{ fontSize: 16 }}>Assessment Assistant</AppText>
              <AppText variant="small">Progress report + target macros & training focus</AppText>
            </View>
            <Feather name="chevron-right" size={20} color={colors.faint} />
          </View>
        </Card>

        <Button title="Email my progress to a parent" variant="secondary" icon="mail" onPress={() => { setErr(""); setSentMsg(""); setParentModal(true); }} testID="twelveweek-parent-email" style={{ marginTop: space.sm }} />
      </ScrollView>

      <Modal visible={parentModal} transparent animationType="fade" onRequestClose={() => setParentModal(false)}>
        <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.7)", justifyContent: "center", padding: space.xl }}>
          <View style={{ backgroundColor: colors.panel, borderRadius: radius.xl, padding: space.xl, borderWidth: 1, borderColor: colors.border }}>
            <AppText variant="h2">Email progress to a parent</AppText>
            <AppText variant="small" style={{ marginTop: 6, marginBottom: space.lg }}>We&apos;ll send a short progress summary. Leave blank to use the guardian email on file.</AppText>
            <TextInput
              testID="parent-email-input" value={parentEmail} onChangeText={setParentEmail}
              placeholder="parent@email.com (optional)" placeholderTextColor={colors.faint}
              autoCapitalize="none" keyboardType="email-address"
              style={{ backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 12, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
            />
            {err ? <AppText variant="small" style={{ color: colors.error, marginTop: space.sm }}>{err}</AppText> : null}
            {sentMsg ? <AppText variant="small" style={{ color: colors.success, marginTop: space.sm }} testID="parent-sent">{sentMsg}</AppText> : null}
            <Button title="Send" icon="send" onPress={sendParent} loading={sending} testID="parent-send" style={{ marginTop: space.lg }} />
            <Button title="Cancel" variant="ghost" onPress={() => setParentModal(false)} style={{ marginTop: space.xs }} />
          </View>
        </View>
      </Modal>
    </View>
  );
}

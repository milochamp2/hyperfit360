import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, Modal, TextInput, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const STATUS = {
  complete: { color: colors.success, icon: "checkmark" },
  active: { color: colors.brand, icon: "ellipse" },
  locked: { color: colors.faint, icon: "lock-closed" },
} as const;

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
        <Header title="12 Week Program" subtitle="Your coached transformation" onBack={() => router.back()} />
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md }}>
          <Card style={{ alignItems: "center", paddingVertical: space.xxl }}>
            <View style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="ribbon" size={34} color={colors.brand} />
            </View>
            <AppText variant="h2" style={{ marginTop: space.lg, textAlign: "center" }}>Start your 12-week journey</AppText>
            <AppText variant="body" style={{ textAlign: "center", marginTop: 6 }}>
              A coached path: consult, program design, a Week 1 baseline test, 12 weeks of tracked training, and a final test to prove your progress.
            </AppText>
            <Button title="Enrol in the 12 Week Program" icon="ribbon" onPress={enroll} loading={enrolling} testID="twelveweek-enroll" style={{ marginTop: space.lg, alignSelf: "stretch" }} />
          </Card>
        </ScrollView>
      </View>
    );
  }

  const pct = Math.round((data.current_week / data.total_weeks) * 100);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="twelveweek-screen">
      <Header title="12 Week Program" subtitle={data.program || "Your coached journey"} onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        {/* Progress banner */}
        <Card style={{ borderColor: colors.brand }} testID="twelveweek-progress">
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-end" }}>
            <View>
              <AppText variant="label">Progression</AppText>
              <AppText variant="h1" style={{ color: colors.brand }}>Week {data.current_week}<AppText variant="small"> / {data.total_weeks}</AppText></AppText>
            </View>
            <AppText variant="body">{data.stages_done}/{data.stages_total} stages</AppText>
          </View>
          <View style={{ height: 8, borderRadius: 4, backgroundColor: colors.panel2, marginTop: space.md, overflow: "hidden" }}>
            <View style={{ width: `${pct}%`, height: "100%", backgroundColor: colors.brand }} />
          </View>
        </Card>

        {/* Stage journey */}
        <AppText variant="label" style={{ marginTop: space.sm }}>Your journey</AppText>
        {data.stages.map((s: any, i: number) => {
          const st = STATUS[s.status as keyof typeof STATUS] || STATUS.locked;
          const last = i === data.stages.length - 1;
          return (
            <View key={s.key} style={{ flexDirection: "row", gap: 12 }} testID={`stage-${s.key}`}>
              <View style={{ alignItems: "center" }}>
                <View style={{ width: 34, height: 34, borderRadius: 17, backgroundColor: s.status === "complete" ? st.color : colors.panel, borderWidth: 1.5, borderColor: st.color, alignItems: "center", justifyContent: "center" }}>
                  <Ionicons name={st.icon as any} size={s.status === "active" ? 10 : 16} color={s.status === "complete" ? colors.onBrand : st.color} />
                </View>
                {!last ? <View style={{ width: 2, flex: 1, backgroundColor: colors.border, marginVertical: 4 }} /> : null}
              </View>
              <Card style={{ flex: 1, marginBottom: space.xs }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <Ionicons name={s.icon} size={16} color={st.color} />
                  <AppText variant="h3" style={{ fontSize: 15, flex: 1 }}>{s.title}</AppText>
                  <AppText variant="small" style={{ color: st.color, textTransform: "capitalize" }}>{s.status}</AppText>
                </View>
                <AppText variant="small" style={{ marginTop: 4 }}>{s.detail}</AppText>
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

        <Button title="Email my progress to a parent" variant="secondary" icon="mail" onPress={() => { setErr(""); setSentMsg(""); setParentModal(true); }} testID="twelveweek-parent-email" style={{ marginTop: space.sm }} />
      </ScrollView>

      <Modal visible={parentModal} transparent animationType="fade" onRequestClose={() => setParentModal(false)}>
        <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.7)", justifyContent: "center", padding: space.xl }}>
          <View style={{ backgroundColor: colors.panel, borderRadius: radius.xl, padding: space.xl, borderWidth: 1, borderColor: colors.border }}>
            <AppText variant="h2">Email progress to a parent</AppText>
            <AppText variant="small" style={{ marginTop: 6, marginBottom: space.lg }}>We&apos;ll send a short progress summary. Leave blank to use the guardian email on file.</AppText>
            <TextInput
              testID="parent-email-input"
              value={parentEmail}
              onChangeText={setParentEmail}
              placeholder="parent@email.com (optional)"
              placeholderTextColor={colors.faint}
              autoCapitalize="none"
              keyboardType="email-address"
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

import { useCallback, useState } from "react";
import { View, ScrollView, Pressable } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useLocalSearchParams, useRouter, useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Field, Loading, Tag, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function CoachMemberDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [reply, setReply] = useState("");
  const [action, setAction] = useState("");
  const [sending, setSending] = useState(false);
  const [aiLoading, setAiLoading] = useState(false);
  const [summary, setSummary] = useState<string | null>(null);

  const load = useCallback(async () => { setData(await api.get(`/coach/member/${id}`)); }, [id]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="member-detail-loading" />;

  const openCheckin = data.checkins.find((c: any) => !c.coach_reply);

  const aiSuggest = async () => {
    if (!openCheckin) return;
    setAiLoading(true);
    try {
      const r = await api.post("/coach/ai/suggest-reply", { checkin_id: openCheckin.id });
      setReply(r.reply || "");
      setAction(r.action_item || "");
    } catch {} finally { setAiLoading(false); }
  };

  const send = async () => {
    if (!openCheckin || !reply.trim()) return;
    setSending(true);
    try {
      await api.post(`/coach/checkin/${openCheckin.id}/reply`, { message: reply, action_item: action || null });
      setReply(""); setAction("");
      await load();
    } catch {} finally { setSending(false); }
  };

  const loadSummary = async () => {
    setSummary("…");
    try { const r = await api.get(`/coach/ai/summary/${id}`); setSummary(r.summary); } catch { setSummary("Unavailable"); }
  };

  const m = data.member;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-member-detail">
      <Header title={m.name} subtitle={m.pathway} onBack={() => router.back()} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 60 }} bottomOffset={20} keyboardShouldPersistTaps="handled">
        <Card>
          <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
            <Avatar name={m.name} uri={m.avatar} size={52} />
            <View style={{ flex: 1 }}>
              <AppText variant="body" style={{ color: colors.onSurface }}>{m.sessions_logged} sessions · {m.weeks_logged} weeks logged</AppText>
              {data.profile?.injuries ? <AppText variant="small" style={{ color: colors.warning, marginTop: 2 }}>⚠ {data.profile.injuries}</AppText> : null}
            </View>
            <Pressable onPress={loadSummary} testID="ai-summary-btn" style={{ alignItems: "center", gap: 2 }}>
              <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="sparkles" size={18} color={colors.brand} />
              </View>
              <AppText variant="small" style={{ color: colors.brand, fontSize: 10 }}>AI recap</AppText>
            </Pressable>
          </View>
          {summary ? <AppText variant="body" style={{ marginTop: space.md, fontStyle: "italic" }}>{summary}</AppText> : null}
        </Card>

        {/* Progress report — always available */}
        <Card testID="detail-report-card">
          <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
            <View style={{ width: 42, height: 42, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Feather name="award" size={20} color={colors.brand} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="h3" style={{ fontSize: 15 }}>12-Week Progress Report</AppText>
              <AppText variant="small">View, share or send to the member or parent.</AppText>
            </View>
          </View>
          <Button title="Open Report" icon="arrow-right" small variant="secondary"
                  onPress={() => router.push(`/report?memberId=${id}`)} testID="open-member-report-main" style={{ marginTop: space.md }} />
        </Card>

        {/* Respond to open check-in */}
        {openCheckin ? (
          <Card testID="respond-card" style={{ borderColor: colors.brand }}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.sm }}>
              <AppText variant="label">Respond · Week {openCheckin.week}</AppText>
              <Button title="AI suggest" icon="zap" small variant="secondary" onPress={aiSuggest} loading={aiLoading} testID="ai-suggest-btn" />
            </View>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6, marginBottom: space.sm }}>
              {(openCheckin.flags || []).map((f: any, i: number) => <Tag key={i} label={f.label} severity={f.severity} />)}
            </View>
            <View style={{ backgroundColor: colors.panel2, borderRadius: 8, padding: 10, marginBottom: space.md }}>
              <AppText variant="small">Training {openCheckin.training_pct}% · E{openCheckin.energy} S{openCheckin.sleep} St{openCheckin.stress} N{openCheckin.nutrition}</AppText>
              {openCheckin.weekly_win ? <AppText variant="small" style={{ marginTop: 4 }}>Win: {openCheckin.weekly_win}</AppText> : null}
              {openCheckin.main_barrier ? <AppText variant="small" style={{ marginTop: 2 }}>Barrier: {openCheckin.main_barrier}</AppText> : null}
              {openCheckin.help_message ? <AppText variant="small" style={{ marginTop: 2, color: colors.brand }}>Help: {openCheckin.help_message}</AppText> : null}
            </View>
            <Field label="Reply" placeholder="Message to member" value={reply} onChangeText={setReply} multiline testID="reply-message" />
            <Field label="Action item" placeholder="One concrete next step" value={action} onChangeText={setAction} testID="reply-action" />
            <Button title="Send Response" icon="send" onPress={send} loading={sending} disabled={!reply.trim()} testID="reply-send" />
          </Card>
        ) : (
          <Card testID="all-answered"><View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}><Feather name="check-circle" size={18} color={colors.success} /><AppText variant="body">All check-ins answered.</AppText></View></Card>
        )}

        {/* Assessments */}
        {data.assessments?.has_baseline ? (
          <Card testID="detail-assessments">
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.sm }}>
              <AppText variant="label">Week 1 / Week 12 testing</AppText>
              <Button title="Report" icon="award" small variant="secondary"
                      onPress={() => router.push(`/report?memberId=${id}`)} testID="open-member-report" />
            </View>
            {data.assessments.comparison.map((c: any) => (
              <View key={c.key} style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 5 }}>
                <AppText variant="body" style={{ color: colors.onSurface, flex: 1 }}>{c.name}</AppText>
                <AppText variant="body">{c.week1}{c.week12 != null ? ` → ${c.week12}` : ""} {c.unit}</AppText>
                {c.change_pct != null ? <AppText variant="body" style={{ color: c.improved ? colors.success : colors.error, width: 56, textAlign: "right" }}>{c.change_pct > 0 ? "+" : ""}{c.change_pct}%</AppText> : <AppText variant="small" style={{ width: 56, textAlign: "right" }}>—</AppText>}
              </View>
            ))}
          </Card>
        ) : null}

        {/* Timeline */}
        <AppText variant="label" style={{ marginTop: space.sm }}>Timeline</AppText>
        {data.timeline.slice(0, 30).map((t: any, i: number) => (
          <View key={i} style={{ flexDirection: "row", gap: 12 }}>
            <View style={{ alignItems: "center" }}>
              <View style={{ width: 30, height: 30, borderRadius: 15, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" }}>
                <Feather name={t.type === "workout" ? "activity" : t.type === "checkin" ? "message-circle" : t.type === "test" ? "bar-chart-2" : "corner-up-left"} size={14} color={colors.brand} />
              </View>
              {i < data.timeline.length - 1 ? <View style={{ width: 1, flex: 1, backgroundColor: colors.border }} /> : null}
            </View>
            <View style={{ flex: 1, paddingBottom: space.md }}>
              <AppText variant="body" style={{ color: colors.onSurface }}>{t.title}</AppText>
              {t.detail ? <AppText variant="small">{t.detail}</AppText> : null}
              {t.flags?.length ? <View style={{ flexDirection: "row", gap: 4, marginTop: 4, flexWrap: "wrap" }}>{t.flags.map((f: any, j: number) => <Tag key={j} label={f.label} severity={f.severity} />)}</View> : null}
            </View>
          </View>
        ))}
      </KeyboardAwareScrollView>
    </View>
  );
}

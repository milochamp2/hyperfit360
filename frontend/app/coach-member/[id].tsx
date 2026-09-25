import { useCallback, useState } from "react";
import { View, ScrollView, Pressable } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useLocalSearchParams, useRouter, useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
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
  const { user } = useAuth();
  const [removeOpen, setRemoveOpen] = useState(false);
  const [removeWord, setRemoveWord] = useState("");
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState<string | null>(null);

  // Owners remove a member who has left, forgotten their password, or ended up
  // with two accounts. Coaches cannot: it erases training history for good.
  const removeMember = async () => {
    setRemoving(true); setRemoveError(null);
    try {
      await api.del(`/admin/members/${id}`, { confirm: "REMOVE" });
      router.back();
    } catch (e: any) {
      setRemoveError(e?.message || "That account could not be removed.");
    } finally { setRemoving(false); }
  };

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

  // Mirrors the member's own home screen. Deliberately the same fields, from
  // the same server-side computation, so a coach and a member discussing
  // "this week" are looking at one set of numbers.
  const onTrack = m.weekly_target ? m.completed_this_week >= m.weekly_target : false;
  const vital = (label: string, value: any, unit?: string, tone?: string) => (
    <View style={{ flex: 1 }}>
      <AppText style={{ fontFamily: font.displaySemi, fontSize: 17, color: tone || colors.onSurface }}>
        {value ?? "—"}
        <AppText style={{ fontSize: 11, color: colors.faint }}>{unit ? ` ${unit}` : ""}</AppText>
      </AppText>
      <AppText style={{ fontFamily: font.displaySemi, fontSize: 9, letterSpacing: 1, color: colors.faint, marginTop: 1 }}>
        {label}
      </AppText>
    </View>
  );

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

        {/* The member's own dashboard, as the coach sees it. */}
        <Card testID="detail-vitals">
          <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
            <AppText variant="label">This week</AppText>
            <AppText variant="small" style={{ color: colors.faint }}>
              Week {m.current_week ?? "—"} of {m.total_weeks ?? "—"}
            </AppText>
          </View>

          <View style={{ flexDirection: "row", gap: 10, marginTop: space.md }}>
            {vital("SESSIONS", `${m.completed_this_week ?? 0}/${m.weekly_target ?? 0}`, undefined,
              onTrack ? colors.success : colors.warning)}
            {vital("STREAK", m.streak, m.streak === 1 ? "wk" : "wks")}
            {vital("READINESS", m.readiness, "%",
              m.readiness_band === "Low" ? colors.error
                : m.readiness_band === "Great" ? colors.success : undefined)}
            {vital("RECOVERY", m.recovery_this_week, "days")}
          </View>

          <View style={{ flexDirection: "row", gap: 10, marginTop: space.md }}>
            {vital("NUTRITION", m.nutrition_has_plan ? m.nutrition_pct : null, "%")}
            {vital("VOLUME", m.total_volume, "kg")}
            {vital("MYZONE", m.myzone_connected ? "Linked" : "—")}
            <View style={{ flex: 1 }} />
          </View>

          {/* Say when a number is missing because nothing was logged, rather
              than letting a dash read as a zero. */}
          {m.readiness === null || m.readiness === undefined ? (
            <AppText variant="small" style={{ color: colors.faint, marginTop: space.md }}>
              No readiness logged today — the dash is missing data, not a low score.
            </AppText>
          ) : null}
          {!m.nutrition_has_plan ? (
            <AppText variant="small" style={{ color: colors.faint, marginTop: 4 }}>
              No nutrition plan set for this member yet.
            </AppText>
          ) : null}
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
        {user?.role === "admin" ? (
          <Card testID="member-remove" style={{ marginTop: space.xl, borderColor: colors.error + "55" }}>
            <Pressable onPress={() => { setRemoveOpen((v) => !v); setRemoveError(null); }} testID="member-remove-toggle"
              style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <Feather name="user-x" size={18} color={colors.error} />
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>Remove this member</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>Deletes the account and its training history</AppText>
              </View>
              <Feather name={removeOpen ? "chevron-up" : "chevron-down"} size={18} color={colors.faint} />
            </Pressable>

            {removeOpen ? (
              <View style={{ marginTop: space.md, gap: space.sm }}>
                <AppText variant="small" style={{ lineHeight: 19 }}>
                  {m.name}&rsquo;s account, workouts, check-ins, assessments, health and recovery logs
                  are deleted, and any MyZone connection is disconnected. This cannot be undone.
                  They can sign up again with an access code.
                </AppText>
                <Field label="Type REMOVE to confirm" value={removeWord} onChangeText={setRemoveWord}
                  autoCapitalize="characters" autoCorrect={false} testID="member-remove-confirm" />
                {removeError ? (
                  <AppText variant="small" style={{ color: colors.error }} testID="member-remove-error">{removeError}</AppText>
                ) : null}
                <Button title="Remove member" variant="danger" icon="user-x"
                  disabled={removeWord !== "REMOVE" || removing} loading={removing}
                  onPress={removeMember} testID="member-remove-submit" />
              </View>
            ) : null}
          </Card>
        ) : null}
      </KeyboardAwareScrollView>
    </View>
  );
}

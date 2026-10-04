import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, Tag, Avatar, EmptyState, Logo } from "@/src/ui";
import { colors, space, font } from "@/src/theme";

export default function Queue() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const [q, a] = await Promise.all([api.get("/coach/queue"), api.get("/coach/ai-alerts")]);
      setData(q); setAlerts(a.alerts || []);
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const resolveAlert = async (id: string) => {
    setAlerts((a) => a.filter((x) => x.id !== id));
    try { await api.post(`/coach/ai-alerts/${id}/resolve`, {}); } catch {}
  };

  if (!data) return <Loading testID="queue-loading" />;

  const sevColor = (s: string) => s === "emergency" ? colors.error : s === "urgent" ? colors.warning : colors.info;
  const sevLabel = (s: string) => s === "emergency" ? "EMERGENCY" : s === "urgent" ? "URGENT" : "REVIEW";

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-queue">
      <Header
        title={<View><Logo size={22} /><AppText variant="small" style={{ marginTop: 2 }}>Coach · {user?.name?.split(" ")[0]}</AppText></View>}
        right={
          <View style={{ flexDirection: "row", alignItems: "center", gap: 16 }}>
            <Pressable onPress={logout} testID="coach-logout" hitSlop={10}><Feather name="log-out" size={20} color={colors.subtle} /></Pressable>
          </View>
        }
      />
      <View style={{ paddingHorizontal: space.lg, paddingTop: space.md, flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
        <AppText variant="h2">Priority queue</AppText>
        <View style={{ backgroundColor: data.count ? colors.error + "22" : colors.success + "22", paddingHorizontal: 12, paddingVertical: 5, borderRadius: 999 }}>
          <AppText style={{ color: data.count ? colors.error : colors.success, fontFamily: font.displaySemi }}>{data.count} to action</AppText>
        </View>
      </View>

      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {/* Claude, briefed on this gym: the machines, the boards, the youth
            block. A drafting tool for staff, not something members see. */}
        <Pressable onPress={() => router.push("/assistant")} testID="coach-assistant-link">
          <Card style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
            <View style={{ width: 38, height: 38, borderRadius: 10, backgroundColor: colors.brand + "22",
                           alignItems: "center", justifyContent: "center" }}>
              <Feather name="message-square" size={18} color={colors.brand} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="h3" style={{ fontSize: 15 }}>Assistant</AppText>
              <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                Ask about the floor, or draft a program for a member
              </AppText>
            </View>
            <Feather name="chevron-right" size={18} color={colors.faint} />
          </Card>
        </Pressable>

        {alerts.length > 0 ? (
          <View testID="coach-ai-alerts" style={{ gap: space.sm }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              <Feather name="alert-triangle" size={14} color={colors.error} />
              <AppText variant="label" style={{ color: colors.error }}>AI SAFETY ALERTS</AppText>
            </View>
            {alerts.map((al) => (
              <Card key={al.id} testID={`ai-alert-${al.id}`} style={{ borderLeftWidth: 3, borderLeftColor: sevColor(al.severity) }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <View style={{ backgroundColor: sevColor(al.severity) + "22", paddingHorizontal: 8, paddingVertical: 3, borderRadius: 6 }}>
                    <AppText style={{ color: sevColor(al.severity), fontFamily: font.displaySemi, fontSize: 10 }}>{sevLabel(al.severity)}</AppText>
                  </View>
                  <AppText variant="h3" style={{ fontSize: 15, flex: 1 }}>{al.member_name}</AppText>
                </View>
                <AppText variant="small" style={{ marginTop: 6, color: colors.onSurface }}>{al.trigger}</AppText>
                {al.excerpt ? <AppText variant="small" style={{ marginTop: 4, fontStyle: "italic", color: colors.muted }}>&ldquo;{al.excerpt}&rdquo;</AppText> : null}
                <View style={{ flexDirection: "row", gap: 8, marginTop: space.sm }}>
                  <Pressable testID={`ai-alert-open-${al.id}`} onPress={() => router.push(`/coach-member/${al.member_id}`)} style={{ flex: 1, alignItems: "center", paddingVertical: 9, borderRadius: 8, borderWidth: 1, borderColor: colors.border }}>
                    <AppText variant="small" style={{ color: colors.brand }}>Open member</AppText>
                  </Pressable>
                  <Pressable testID={`ai-alert-resolve-${al.id}`} onPress={() => resolveAlert(al.id)} style={{ flex: 1, alignItems: "center", paddingVertical: 9, borderRadius: 8, backgroundColor: colors.panel2 }}>
                    <AppText variant="small" style={{ color: colors.subtle }}>Mark resolved</AppText>
                  </Pressable>
                </View>
              </Card>
            ))}
          </View>
        ) : null}

        {data.count === 0 ? (
          <EmptyState icon="check-circle" title="All clear" subtitle="No members need attention right now. Great coaching." testID="queue-empty" />
        ) : (
          data.items.map((it: any) => (
            <Card key={it.member.id} testID={`queue-item-${it.member.id}`} onPress={() => router.push(`/coach-member/${it.member.id}`)} style={{ borderLeftWidth: 3, borderLeftColor: it.severity === "high" ? colors.error : it.severity === "medium" ? colors.warning : colors.info }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
                <Avatar name={it.member.name} uri={it.member.avatar} />
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{it.member.name}</AppText>
                  <AppText variant="small">{it.week ? `Week ${it.week} check-in` : "Awaiting check-in"}</AppText>
                </View>
                <Feather name="chevron-right" size={20} color={colors.faint} />
              </View>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: space.sm }}>
                {it.tags.map((t: any, i: number) => <Tag key={i} label={t.label} severity={t.severity} />)}
              </View>
              {it.help_message ? (
                <View style={{ marginTop: space.sm, backgroundColor: colors.panel2, borderRadius: 8, padding: 10 }}>
                  <AppText variant="small" style={{ fontStyle: "italic", color: colors.muted }}>"{it.help_message}"</AppText>
                </View>
              ) : null}
            </Card>
          ))
        )}
      </ScrollView>
    </View>
  );
}

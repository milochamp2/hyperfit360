import { useCallback, useMemo, useState } from "react";
import { View, ScrollView, RefreshControl, TextInput } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, Tag, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Members() {
  const router = useRouter();
  const [data, setData] = useState<any[] | null>(null);
  const [q, setQ] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => { try { setData(await api.get("/coach/members")); } catch {} }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const filtered = useMemo(() => (data || []).filter((m) => m.name?.toLowerCase().includes(q.toLowerCase())), [data, q]);

  if (!data) return <Loading testID="members-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-members">
      <Header title="Members" subtitle={`${data.length} allocated`} />
      <View style={{ paddingHorizontal: space.lg, paddingTop: space.md }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: colors.panel, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 12 }}>
          <Feather name="search" size={16} color={colors.faint} />
          <TextInput placeholder="Search members" placeholderTextColor={colors.faint} value={q} onChangeText={setQ} style={{ flex: 1, paddingVertical: 12, color: colors.onSurface, fontFamily: font.body }} testID="members-search" />
        </View>
      </View>
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {filtered.map((m) => (
          <Card key={m.id} testID={`member-row-${m.id}`} onPress={() => router.push(`/coach-member/${m.id}`)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
              <Avatar name={m.name} uri={m.avatar} />
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 16 }}>{m.name}</AppText>
                <AppText variant="small">
                  {m.pathway} · Wk {m.current_week ?? "—"}/{m.total_weeks ?? "—"} · {m.sessions_logged} sessions
                </AppText>
                <View style={{ flexDirection: "row", gap: 6, marginTop: 6, flexWrap: "wrap" }}>
                  {/* This week's adherence, so the list answers "who is falling
                      behind" without opening every record. */}
                  {m.weekly_target ? (
                    <Tag
                      label={`${m.completed_this_week}/${m.weekly_target} this week`}
                      severity={m.completed_this_week >= m.weekly_target ? "low"
                        : m.completed_this_week === 0 ? "high" : "medium"}
                    />
                  ) : null}
                  {m.readiness_band === "Low" ? <Tag label="Low readiness" severity="high" /> : null}
                  {m.checkin ? (
                    m.checkin.answered ? <Tag label={`Wk ${m.checkin.week} answered`} severity="low" /> :
                    m.checkin.flags?.length ? m.checkin.flags.slice(0, 2).map((f: any, i: number) => <Tag key={i} label={f.label} severity={f.severity} />) :
                    <Tag label={`Wk ${m.checkin.week} check-in`} severity="low" />
                  ) : <Tag label="No check-in" severity="medium" />}
                </View>
              </View>
              <Feather name="chevron-right" size={20} color={colors.faint} />
            </View>
          </Card>
        ))}
      </ScrollView>
    </View>
  );
}

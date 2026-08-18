import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Card, Header, Button, Loading, Tag } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Train() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api.get("/member/week"));
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="train-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="train-screen">
      <Header
        title="Train"
        subtitle={`${data.program_name} · Week ${data.current_week}/${data.total_weeks}`}
        right={<Tag label={data.program_type === "pt" ? "Tailored" : "8-Week Block"} severity="low" />}
      />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        <AppText variant="label">Programs</AppText>
        <Card testID="train-hyrox-card" onPress={() => router.push("/hyrox")} style={{ borderColor: colors.brand }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
            <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="stopwatch" size={26} color={colors.brand} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="label">12-week simulation</AppText>
              <AppText variant="h3">HYROX Simulation</AppText>
              <AppText variant="small">15 stations · track every week</AppText>
            </View>
            <Feather name="chevron-right" size={20} color={colors.faint} />
          </View>
        </Card>

        <AppText variant="label" style={{ marginTop: space.sm }}>This week&apos;s sessions</AppText>
        {data.sessions.map((s: any) => (
          <Card key={s.session_id} testID={`train-session-${s.session_id}`}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name={s.title.includes("Lower") ? "walk" : "body"} size={26} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="label">{s.day}</AppText>
                <AppText variant="h3">{s.title}</AppText>
                <AppText variant="small">{s.focus} · {s.pods} pods</AppText>
              </View>
              {s.logged ? (
                <View style={{ flexDirection: "row", alignItems: "center", gap: 4 }}>
                  <Feather name="check-circle" size={16} color={colors.success} />
                  <AppText variant="small" style={{ color: colors.success }}>Done</AppText>
                </View>
              ) : null}
            </View>
            <Button
              title={s.logged ? "Review / Edit" : "Start Session"}
              icon={s.logged ? "edit-2" : "play"}
              variant={s.logged ? "secondary" : "primary"}
              small
              testID={`train-start-${s.session_id}`}
              style={{ marginTop: space.md }}
              onPress={() => router.push(`/session/${s.session_id}?week=${data.current_week}`)}
            />
          </Card>
        ))}

        <Card style={{ marginTop: space.sm }}>
          <View style={{ flexDirection: "row", gap: 10, alignItems: "center" }}>
            <Feather name="info" size={18} color={colors.subtle} />
            <AppText variant="body" style={{ flex: 1 }}>
              Log every set — load, reps and effort (RPE). Previous performance shows beside each pod so you know what to beat.
            </AppText>
          </View>
        </Card>
      </ScrollView>
    </View>
  );
}

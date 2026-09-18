import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, ProgressBar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function Chip({ label, color }: any) {
  return (
    <View style={{ backgroundColor: color + "22", borderColor: color + "66", borderWidth: 1, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 3 }}>
      <AppText style={{ fontFamily: font.displayMed, fontSize: 10, color, letterSpacing: 0.5 }}>{label}</AppText>
    </View>
  );
}

export default function StrengthLab() {
  const router = useRouter();
  const [week, setWeek] = useState<any>(null);
  const [session, setSession] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const w = await api.get("/member/week");
      setWeek(w);
      const primary = w.sessions.find((s: any) => !s.logged) || w.sessions[0];
      if (primary) setSession(await api.get(`/member/session/${primary.session_id}?week=${w.current_week}`));
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!week || !session) return <Loading testID="strength-loading" />;

  const s = session.session;
  const logged = !!session.existing_log;
  const pct = Math.round((week.current_week / week.total_weeks) * 100);

  // The core finisher is guidance, not a pod anyone logs sets against.
  const working = (s.pods || []).filter((p: any) => !p.finisher);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="strength-screen">
      <Header title="Strength Lab" subtitle={`${s.title} · Week ${week.current_week} of ${week.total_weeks}`} onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        <Card style={{ borderColor: colors.brand }}>
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
            <AppText variant="label">{working.length} PODS · {working[0]?.sets ?? 3} SETS EACH</AppText>
            <AppText style={{ fontFamily: font.display, fontSize: 22, color: colors.brand }}>{pct}%</AppText>
          </View>
          <AppText variant="h2" style={{ marginTop: 6 }}>{s.title} Progression</AppText>
          <AppText variant="small" style={{ marginTop: 2 }}>Previous results appear beside today&apos;s inputs.</AppText>
          <ProgressBar value={pct} style={{ marginTop: space.md }} />
          <Button
            title={logged ? "Review / Edit Session" : "Start Session"}
            icon={logged ? "edit-2" : "play"}
            variant={logged ? "secondary" : "primary"}
            testID="strength-start"
            style={{ marginTop: space.md }}
            onPress={() => router.push(`/session/${s.id}?week=${week.current_week}`)}
          />
        </Card>

        <AppText variant="label" style={{ marginTop: space.sm }}>Today&apos;s pods</AppText>
        {s.pods.map((p: any, i: number) => (
          <Card key={p.exercise_id} testID={`strength-pod-${p.exercise_id}`}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 34, height: 34, borderRadius: 17, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <AppText style={{ fontFamily: font.displaySemi, color: colors.brand }}>{i + 1}</AppText>
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>{p.exercise_name}</AppText>
                <AppText variant="small">
                  {p.finisher ? "Finisher" : `${p.sets} sets`}
                  {p.previous?.top_set ? ` · previous: ${p.previous.top_set.load}kg × ${p.previous.top_set.reps}` : ""}
                </AppText>
              </View>
              {logged ? <Chip label="COMPLETE" color={colors.success} /> : i === 0 ? <Chip label="UP NEXT" color={colors.brand} /> : null}
            </View>
          </Card>
        ))}

        {week.sessions.length > 1 ? (
          <>
            <AppText variant="label" style={{ marginTop: space.sm }}>This week&apos;s sessions</AppText>
            {week.sessions.map((ws: any) => (
              <Card key={ws.session_id} testID={`strength-session-${ws.session_id}`} onPress={() => router.push(`/session/${ws.session_id}?week=${week.current_week}`)}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                  <Ionicons name={ws.title.includes("Lower") ? "walk" : "body"} size={22} color={colors.brand} />
                  <View style={{ flex: 1 }}>
                    <AppText variant="label">{ws.day}</AppText>
                    <AppText variant="h3" style={{ fontSize: 15 }}>{ws.title}</AppText>
                  </View>
                  {ws.logged ? <Feather name="check-circle" size={18} color={colors.success} /> : <Feather name="chevron-right" size={18} color={colors.faint} />}
                </View>
              </Card>
            ))}
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}

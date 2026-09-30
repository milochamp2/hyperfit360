import { useCallback, useState } from "react";
import { View, ScrollView, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { LineChart } from "react-native-gifted-charts";
import { Dimensions } from "react-native";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const W = Dimensions.get("window").width - space.lg * 2 - space.lg * 2;

type Row = {
  session_id: string; title: string; week?: number; date?: string;
  volume: number; exercises: number; sets: number; top_load?: number | null;
  feel?: string | null; effort?: number | null; pain_flag?: boolean; notes?: string | null;
};

const when = (iso?: string) => {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
};

/**
 * Everything a member has logged.
 *
 * The app has been writing training down since the first release and giving
 * almost none of it back. This is the diary: every session, newest first, and
 * a tap on any lift shows that one lift over time.
 */
export default function History() {
  const router = useRouter();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [lift, setLift] = useState<any>(null);
  const [lifts, setLifts] = useState<{ id: string; name: string; pb: number }[]>([]);

  const load = useCallback(async () => {
    try {
      const [h, p] = await Promise.all([api.get("/member/history"), api.get("/member/progress")]);
      setRows(h.history || []);
      setLifts((p.pbs || []).map((x: any) => ({ id: x.exercise, name: x.exercise, pb: x.pb })));
    } catch { setRows([]); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!rows) return <Loading testID="history-loading" />;

  // ------------------------------------------------------------- one lift --
  if (lift) {
    const pts = lift.points || [];
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="lift-history">
        <Header title={lift.exercise_name || "Lift"} subtitle="Every time you have done it"
          onBack={() => setLift(null)} />
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
          {pts.length > 1 ? (
            <Card>
              <AppText variant="label" style={{ marginBottom: space.md }}>Top set (kg)</AppText>
              <LineChart
                data={pts.map((p: any) => ({ value: p.load, label: p.week ? `W${p.week}` : "" }))}
                width={W} height={150} thickness={3} color={colors.brand}
                hideDataPoints={pts.length > 12}
                yAxisTextStyle={{ color: colors.faint }} xAxisLabelTextStyle={{ color: colors.faint, fontSize: 10 }}
                rulesColor={colors.border} yAxisColor={colors.border} xAxisColor={colors.border}
              />
            </Card>
          ) : null}

          {lift.pb ? (
            <Card style={{ alignItems: "center" }}>
              <AppText variant="small" style={{ color: colors.faint }}>Personal best</AppText>
              <AppText style={{ fontFamily: font.display, fontSize: 30, color: colors.brand }}>{lift.pb} kg</AppText>
            </Card>
          ) : null}

          {pts.slice().reverse().map((p: any, i: number) => (
            <Card key={i}>
              <View style={{ flexDirection: "row", alignItems: "center" }}>
                <View style={{ flex: 1 }}>
                  <AppText variant="body" style={{ color: colors.onSurface }}>
                    {p.load} kg × {p.reps}
                  </AppText>
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                    {when(p.date)}{p.session ? ` · ${p.session}` : ""}{p.week ? ` · Week ${p.week}` : ""}
                  </AppText>
                </View>
                <AppText variant="small" style={{ color: colors.subtle }}>{p.sets} sets</AppText>
              </View>
            </Card>
          ))}
          {!pts.length ? (
            <AppText variant="small" style={{ color: colors.faint }}>Nothing logged with a weight yet.</AppText>
          ) : null}
        </ScrollView>
      </View>
    );
  }

  // ------------------------------------------------------------- the list --
  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="history-screen">
      <Header title="Training history" subtitle="Every session you have logged" onBack={() => router.back()} />
      {!rows.length ? (
        <EmptyState icon="calendar" title="Nothing logged yet"
          subtitle="Finish a session and it will show up here." testID="history-empty" />
      ) : (
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
          {lifts.length ? (
            <Card testID="history-lifts">
              <AppText variant="label" style={{ marginBottom: space.sm }}>Track one lift</AppText>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
                {lifts.map((l) => (
                  <Pressable
                    key={l.name}
                    testID={`lift-${l.name}`}
                    onPress={async () => {
                      // The chart is keyed by exercise id; progress returns the
                      // name, so find the id from the session the lift came from.
                      try {
                        const ex = (await api.get("/member/exercises")).exercises
                          .find((e: any) => e.name === l.name);
                        if (ex) setLift(await api.get(`/member/history/exercise/${ex.id}`));
                      } catch {}
                    }}
                    style={{ paddingHorizontal: 12, paddingVertical: 8, borderRadius: radius.pill,
                             backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border }}
                  >
                    <AppText variant="small" style={{ color: colors.onSurface }}>{l.name}</AppText>
                  </Pressable>
                ))}
              </View>
            </Card>
          ) : null}

          {rows.map((r, i) => (
            <Card key={`${r.session_id}-${r.date}-${i}`} testID={`history-row-${i}`}
              onPress={() => router.push(`/session/${r.session_id}?week=${r.week || 1}`)}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 15 }}>{r.title}</AppText>
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                    {when(r.date)}{r.week ? ` · Week ${r.week}` : ""}
                  </AppText>
                </View>
                {r.pain_flag ? <Feather name="alert-triangle" size={15} color={colors.error} /> : null}
                <Feather name="chevron-right" size={18} color={colors.faint} />
              </View>

              <View style={{ flexDirection: "row", gap: space.md, marginTop: space.sm }}>
                {r.volume > 0 ? (
                  <AppText variant="small" style={{ color: colors.subtle }}>
                    {r.volume.toLocaleString()} kg lifted
                  </AppText>
                ) : null}
                {r.exercises ? (
                  <AppText variant="small" style={{ color: colors.subtle }}>
                    {r.exercises} {r.exercises === 1 ? "exercise" : "exercises"}
                  </AppText>
                ) : null}
                {r.top_load ? (
                  <AppText variant="small" style={{ color: colors.subtle }}>top {r.top_load} kg</AppText>
                ) : null}
                {r.feel ? (
                  <AppText variant="small" style={{ color: colors.subtle }}>
                    {r.feel}{r.effort ? ` · effort ${r.effort}/10` : ""}
                  </AppText>
                ) : null}
              </View>

              {r.notes ? (
                <AppText variant="small" style={{ color: colors.faint, marginTop: 6 }} numberOfLines={2}>
                  {r.notes}
                </AppText>
              ) : null}
            </Card>
          ))}
        </ScrollView>
      )}
    </View>
  );
}

import { useCallback, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, Tag } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function StationIcon({ type }: { type: string }) {
  const name = type === "run" ? "walk" : type === "reps" ? "fitness" : "barbell";
  return <Ionicons name={name as any} size={18} color={colors.brand} />;
}

export default function Hyrox() {
  const router = useRouter();
  const [tab, setTab] = useState<"log" | "progress">("log");
  const [data, setData] = useState<any>(null);
  const [progress, setProgress] = useState<any>(null);
  const [week, setWeek] = useState<number>(0);
  const [values, setValues] = useState<Record<number, string>>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async (wk?: number) => {
    try {
      const d = await api.get(`/member/hyrox${wk ? `?week=${wk}` : ""}`);
      setData(d);
      setWeek(d.week);
      const v: Record<number, string> = {};
      d.stations.forEach((s: any) => { if (s.value != null) v[s.n] = String(s.value); });
      setValues(v);
    } catch {}
  }, []);

  const loadProgress = useCallback(async () => {
    try { setProgress(await api.get("/member/hyrox/progress")); } catch {}
  }, []);

  useFocusEffect(useCallback(() => { load(); loadProgress(); }, [load, loadProgress]));

  const save = async () => {
    setSaving(true);
    setSaved(false);
    const entries = Object.entries(values)
      .filter(([, v]) => v !== "" && v != null)
      .map(([n, v]) => ({ n: Number(n), value: Number(v) }));
    try {
      await api.post("/member/hyrox/log", { week, entries });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      await Promise.all([load(week), loadProgress()]);
      setTimeout(() => setSaved(false), 2000);
    } catch {} finally { setSaving(false); }
  };

  if (!data) return <Loading testID="hyrox-loading" />;

  const weeks = Array.from({ length: 12 }, (_, i) => i + 1);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="hyrox-screen">
      <Header title="HYROX Simulation" subtitle={`15 stations · ${data.target} per station`} onBack={() => router.back()} />

      {/* Segmented control */}
      <View style={{ flexDirection: "row", gap: 8, paddingHorizontal: space.lg, paddingTop: space.md }}>
        {(["log", "progress"] as const).map((t) => (
          <Pressable key={t} testID={`hyrox-tab-${t}`} onPress={() => setTab(t)} style={{ flex: 1, paddingVertical: 10, borderRadius: radius.md, alignItems: "center", backgroundColor: tab === t ? colors.brand : colors.panel, borderWidth: 1, borderColor: tab === t ? colors.brand : colors.border }}>
            <AppText style={{ fontFamily: font.displaySemi, color: tab === t ? colors.onBrand : colors.muted }}>{t === "log" ? "Log This Week" : "Progress"}</AppText>
          </Pressable>
        ))}
      </View>

      {tab === "log" ? (
        <>
          {/* Week chips with target time */}
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ maxHeight: 64, marginTop: space.md }} contentContainerStyle={{ gap: 8, paddingHorizontal: space.lg }}>
            {weeks.map((w) => {
              const active = w === week;
              const done = data.logged_weeks.includes(w);
              const secs = 180 + (w - 1) * 10;
              const t = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`;
              return (
                <Pressable key={w} testID={`hyrox-week-${w}`} onPress={() => load(w)} style={{ minWidth: 58, paddingVertical: 7, paddingHorizontal: 12, borderRadius: radius.lg, borderWidth: 1, alignItems: "center", justifyContent: "center", borderColor: active ? colors.brand : colors.borderStrong, backgroundColor: active ? colors.brand : colors.panel }}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 4 }}>
                    <AppText style={{ fontFamily: font.displayMed, fontSize: 13, color: active ? colors.onBrand : colors.muted }}>Wk {w}</AppText>
                    {done ? <Feather name="check" size={11} color={active ? colors.onBrand : colors.success} /> : null}
                  </View>
                  <AppText style={{ fontFamily: font.displaySemi, fontSize: 12, color: active ? colors.onBrand : colors.brand }}>{t}</AppText>
                </Pressable>
              );
            })}
          </ScrollView>

          <KeyboardAwareScrollView bottomOffset={90} keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: 130 }}>
            <Card style={{ borderColor: colors.brand, flexDirection: "row", alignItems: "center", gap: 12 }}>
              <Ionicons name="timer-outline" size={26} color={colors.brand} />
              <View style={{ flex: 1 }}>
                <AppText variant="label">Week {week} target</AppText>
                <AppText variant="h2" style={{ color: colors.brand }}>{data.target} <AppText variant="small">at every station</AppText></AppText>
              </View>
            </Card>

            {data.stations.map((s: any) => (
              <Card key={s.n} testID={`hyrox-station-${s.n}`}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <View style={{ width: 34, height: 34, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                    <StationIcon type={s.type} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <AppText variant="h3" style={{ fontSize: 15 }}>{s.n}. {s.name}</AppText>
                    <AppText variant="small">{s.track}{s.weight ? ` · ${s.weight}` : ""}</AppText>
                  </View>
                  <Tag label={data.target} severity="low" />
                </View>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10, marginTop: space.md }}>
                  <TextInput
                    testID={`hyrox-input-${s.n}`}
                    value={values[s.n] ?? ""}
                    onChangeText={(v) => setValues((cur) => ({ ...cur, [s.n]: v.replace(/[^0-9.]/g, "") }))}
                    placeholder="0"
                    placeholderTextColor={colors.faint}
                    keyboardType="decimal-pad"
                    style={{ flex: 1, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 12, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 18 }}
                  />
                  <AppText variant="body" style={{ width: 42 }}>{s.unit}</AppText>
                  {s.previous != null ? (
                    <View style={{ alignItems: "flex-end", width: 76 }}>
                      <AppText variant="small" style={{ color: colors.faint, fontSize: 10 }}>PREV</AppText>
                      <AppText variant="body" style={{ color: colors.subtle }}>{s.previous} {s.unit}</AppText>
                    </View>
                  ) : <View style={{ width: 76 }} />}
                </View>
              </Card>
            ))}
          </KeyboardAwareScrollView>

          <View style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 30 : 16, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
            <Button title={saved ? "Saved ✓" : `Save Week ${week}`} icon={saved ? "check" : "save"} onPress={save} loading={saving} testID="hyrox-save" />
          </View>
        </>
      ) : (
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: 40 }}>
          {!progress || progress.stations.length === 0 ? (
            <Card style={{ alignItems: "center", paddingVertical: space.xxl }}>
              <Feather name="bar-chart-2" size={30} color={colors.brand} />
              <AppText variant="h3" style={{ marginTop: space.md }}>No data yet</AppText>
              <AppText variant="body" style={{ textAlign: "center", marginTop: 4 }}>Log a couple of weeks to see your station progress.</AppText>
            </Card>
          ) : (
            <>
              <AppText variant="label">Station progress · {progress.weeks_logged.length} weeks logged</AppText>
              {progress.stations.map((s: any) => (
                <Card key={s.n} testID={`hyrox-progress-${s.n}`}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                    <View style={{ width: 30, height: 30, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                      <StationIcon type={s.type} />
                    </View>
                    <AppText variant="h3" style={{ flex: 1, fontSize: 15 }}>{s.n}. {s.name}</AppText>
                    {s.change_pct != null ? (
                      <View style={{ borderWidth: 1, borderColor: s.change_pct >= 0 ? colors.success : colors.warning, borderRadius: radius.sm, paddingHorizontal: 8, paddingVertical: 3 }}>
                        <AppText style={{ fontFamily: font.displaySemi, color: s.change_pct >= 0 ? colors.success : colors.warning, fontSize: 13 }}>{s.change_pct > 0 ? "+" : ""}{s.change_pct}%</AppText>
                      </View>
                    ) : null}
                  </View>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginTop: space.sm }}>
                    <AppText variant="body">{s.start} {s.unit}</AppText>
                    <Feather name="arrow-right" size={14} color={colors.brand} />
                    <AppText variant="body" style={{ color: colors.onSurface, fontFamily: font.displaySemi }}>{s.latest} {s.unit}</AppText>
                  </View>
                </Card>
              ))}
            </>
          )}
        </ScrollView>
      )}
    </View>
  );
}

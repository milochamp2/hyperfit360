import { useCallback, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, Tag } from "@/src/ui";
import { MyZoneMetrics, MyZoneValues, emptyMyZone, myZoneFromLog, myZonePayload } from "@/src/myzone";
import { colors, space, radius, font } from "@/src/theme";

function StationIcon({ type }: { type: string }) {
  const name = type === "run" ? "walk" : type === "reps" ? "fitness" : "barbell";
  return <Ionicons name={name as any} size={18} color={colors.brand} />;
}

export default function Hyrox() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [week, setWeek] = useState<number>(0);
  const [values, setValues] = useState<Record<number, string>>({});
  const [mz, setMz] = useState<MyZoneValues>(emptyMyZone());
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
      setMz(myZoneFromLog(d.metrics));
    } catch {}
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const save = async () => {
    setSaving(true);
    setSaved(false);
    const entries = Object.entries(values)
      .filter(([, v]) => v !== "" && v != null)
      .map(([n, v]) => ({ n: Number(n), value: Number(v) }));
    try {
      await api.post("/member/hyrox/log", { week, entries, ...myZonePayload(mz) });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      await load(week);
      setTimeout(() => setSaved(false), 2000);
    } catch {} finally { setSaving(false); }
  };

  if (!data) return <Loading testID="hyrox-loading" />;

  const weeks = Array.from({ length: 12 }, (_, i) => i + 1);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="hyrox-screen">
      <Header title="HYROX Simulation" subtitle={`15 stations · ${data.target} per station`} onBack={() => router.back()} />

      <KeyboardAwareScrollView bottomOffset={90} keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: 130 }}>
            <MyZoneMetrics values={mz} onChange={setMz} testID="hyrox-myzone" />
            {/* Weekly progression grid */}
            <Card testID="hyrox-progression">
              <AppText variant="label" style={{ marginBottom: space.md }}>Weekly progression</AppText>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
                {weeks.map((w) => {
                  const active = w === week;
                  const secs = 180 + (w - 1) * 10;
                  const t = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`;
                  return (
                    <Pressable key={w} testID={`hyrox-grid-${w}`} onPress={() => load(w)} style={{ width: "22.6%", paddingVertical: 8, borderRadius: radius.md, alignItems: "center", backgroundColor: active ? colors.brand : colors.panel2, borderWidth: 1, borderColor: active ? colors.brand : colors.border }}>
                      <AppText style={{ fontFamily: font.displayMed, fontSize: 11, color: active ? colors.onBrand : colors.faint }}>W{w}</AppText>
                      <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: active ? colors.onBrand : colors.muted }}>{t}</AppText>
                    </Pressable>
                  );
                })}
              </View>
            </Card>

            {/* Session order */}
            <Card testID="hyrox-order">
              <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.sm }}>
                <AppText variant="label">Session order</AppText>
                <AppText variant="small" style={{ color: colors.brand }}>{data.stations.length} activities</AppText>
              </View>
              <AppText variant="body">{data.stations.map((s: any) => s.name).join("  →  ")}</AppText>
              <AppText variant="small" style={{ color: colors.faint, marginTop: space.sm }}>Sled: 100kg · Sandbag 20kg · Farmers 24/16kg · Wall balls 6/4kg</AppText>
            </Card>

            <AppText variant="label" style={{ marginTop: space.sm }}>Log your week {week} results</AppText>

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
    </View>
  );
}

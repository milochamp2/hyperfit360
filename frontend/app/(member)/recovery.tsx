import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, TextInput, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Ring, Rating, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function fmtSleep(h: number) {
  if (!h) return "—";
  const hh = Math.floor(h);
  const mm = Math.round((h - hh) * 60);
  return `${hh}h ${String(mm).padStart(2, "0")}m`;
}
const DOW = ["S", "M", "T", "W", "T", "F", "S"];

export default function Recovery() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [m, setM] = useState<any>({ sleep_hours: 8, energy: 3, soreness: 2, stress: 2, mood: 4 });
  const [acts, setActs] = useState<string[]>([]);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/recovery/daily");
      setData(d);
      const mm = d.metrics || {};
      setM({
        sleep_hours: mm.sleep_hours ?? 8, energy: mm.energy ?? 3,
        soreness: mm.soreness ?? 2, stress: mm.stress ?? 2, mood: mm.mood ?? 4,
      });
      setActs(d.activities || []);
      setNotes(d.notes || "");
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const toggleAct = (k: string) => {
    if (Platform.OS !== "web") Haptics.selectionAsync().catch(() => {});
    setActs((a) => a.includes(k) ? a.filter((x) => x !== k) : [...a, k]);
  };
  const bumpSleep = (d: number) => setM((cur: any) => ({ ...cur, sleep_hours: Math.max(0, Math.min(14, +(cur.sleep_hours + d).toFixed(1))) }));

  const readiness = (() => {
    const sleep = Math.min((m.sleep_hours || 0) / 8, 1) * 100;
    const energy = (m.energy || 0) / 5 * 100;
    const mood = (m.mood || 0) / 5 * 100;
    const sore = (6 - (m.soreness || 3)) / 5 * 100;
    const stress = (6 - (m.stress || 3)) / 5 * 100;
    return Math.round((sleep + energy + mood + sore + stress) / 5);
  })();

  const save = async () => {
    setSaving(true); setSaved(false);
    try {
      await api.post("/member/recovery/daily-log", { ...m, activities: acts, notes });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      await load();
      setTimeout(() => setSaved(false), 2000);
    } catch {} finally { setSaving(false); }
  };

  if (!data) return <Loading testID="recovery-loading" />;
  const maxTrend = Math.max(100, ...data.trend.map((t: any) => t.readiness || 0));

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="recovery-screen">
      <Header title="Recovery" subtitle="Track readiness and recovery work" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 130 }}>
        {/* Readiness */}
        <Card style={{ flexDirection: "row", alignItems: "center", gap: space.lg }} testID="recovery-readiness">
          <Ring value={readiness} max={100} size={92} label={`${readiness}`} sublabel="readiness" />
          <View style={{ flex: 1 }}>
            <AppText variant="label">Today&apos;s readiness</AppText>
            <AppText variant="h2" style={{ color: readiness >= 65 ? colors.success : colors.warning, marginTop: 2 }}>
              {readiness >= 80 ? "Great" : readiness >= 65 ? "Good" : readiness >= 45 ? "Fair" : "Low"}
            </AppText>
            <AppText variant="small" style={{ marginTop: 4 }}>Based on your sleep, energy, soreness, stress and mood.</AppText>
          </View>
        </Card>

        {/* Metrics */}
        <Card>
          <AppText variant="label" style={{ marginBottom: space.md }}>How are you feeling?</AppText>
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.md }}>
            <AppText variant="body" style={{ color: colors.onSurface }}>Sleep</AppText>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <Pressable testID="sleep-minus" onPress={() => bumpSleep(-0.5)} style={{ width: 38, height: 38, borderRadius: 19, borderWidth: 1, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" }}>
                <Feather name="minus" size={16} color={colors.onSurface} />
              </Pressable>
              <AppText style={{ fontFamily: font.displaySemi, fontSize: 16, color: colors.onSurface, width: 72, textAlign: "center" }}>{fmtSleep(m.sleep_hours)}</AppText>
              <Pressable testID="sleep-plus" onPress={() => bumpSleep(0.5)} style={{ width: 38, height: 38, borderRadius: 19, backgroundColor: colors.brand, alignItems: "center", justifyContent: "center" }}>
                <Feather name="plus" size={16} color={colors.onBrand} />
              </Pressable>
            </View>
          </View>
          {[
            { k: "energy", label: "Energy" },
            { k: "soreness", label: "Soreness" },
            { k: "stress", label: "Stress" },
            { k: "mood", label: "Mood" },
          ].map((row) => (
            <View key={row.k} style={{ marginBottom: space.md }}>
              <AppText variant="body" style={{ color: colors.onSurface, marginBottom: 8 }}>{row.label}</AppText>
              <Rating value={m[row.k]} onChange={(v: number) => setM((cur: any) => ({ ...cur, [row.k]: v }))} testID={`rec-${row.k}`} />
            </View>
          ))}
        </Card>

        {/* Activities */}
        <Card>
          <AppText variant="label" style={{ marginBottom: space.md }}>Recovery tools used</AppText>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: space.sm }}>
            {data.activities_catalog.map((a: any) => {
              const on = acts.includes(a.key);
              return (
                <Pressable key={a.key} testID={`rec-act-${a.key}`} onPress={() => toggleAct(a.key)}
                  style={{ width: "31%", alignItems: "center", paddingVertical: space.md, borderRadius: radius.md, borderWidth: 1, borderColor: on ? a.accent : colors.border, backgroundColor: on ? a.accent + "22" : colors.panel2, gap: 6 }}>
                  <Ionicons name={a.icon} size={22} color={on ? a.accent : colors.subtle} />
                  <AppText variant="small" style={{ color: on ? colors.onSurface : colors.subtle, textAlign: "center", fontSize: 11 }}>{a.name}</AppText>
                </Pressable>
              );
            })}
          </View>
        </Card>

        {/* Notes */}
        <Card>
          <AppText variant="label" style={{ marginBottom: 8 }}>Notes (optional)</AppText>
          <TextInput
            testID="recovery-notes" value={notes} onChangeText={setNotes}
            placeholder="Anything about how you feel today…" placeholderTextColor={colors.faint}
            multiline style={{ minHeight: 54, color: colors.onSurface, fontFamily: font.body, fontSize: 14, textAlignVertical: "top" }}
          />
        </Card>

        {/* Trend */}
        <Card testID="recovery-trend">
          <AppText variant="label" style={{ marginBottom: space.md }}>7-day readiness trend</AppText>
          <View style={{ flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between", height: 90 }}>
            {data.trend.map((t: any, i: number) => {
              const h = t.readiness ? Math.max(6, (t.readiness / maxTrend) * 80) : 4;
              const d = new Date(t.date);
              return (
                <View key={i} style={{ alignItems: "center", flex: 1, gap: 6 }}>
                  <AppText variant="small" style={{ fontSize: 9, color: t.readiness ? colors.brand : colors.faint }}>{t.readiness ?? ""}</AppText>
                  <View style={{ width: 14, height: h, borderRadius: 7, backgroundColor: t.readiness ? colors.brand : colors.panel2 }} />
                  <AppText variant="small" style={{ fontSize: 10, color: colors.faint }}>{DOW[d.getDay()]}</AppText>
                </View>
              );
            })}
          </View>
        </Card>

        <AppText variant="small" style={{ color: colors.faint, paddingHorizontal: 4 }}>
          Recovery tracking is supportive guidance — not a medical diagnosis.
        </AppText>
      </ScrollView>

      <View style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 30 : 16, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
        <Button title={saved ? "Saved ✓" : "Log Recovery"} icon={saved ? "check" : "save"} onPress={save} loading={saving} testID="recovery-save" />
      </View>
    </View>
  );
}

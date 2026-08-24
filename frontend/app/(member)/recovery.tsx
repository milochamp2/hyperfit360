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
  const [actLog, setActLog] = useState<Record<string, { rounds: number; minutes: string }>>({});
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
      const al: Record<string, { rounds: number; minutes: string }> = {};
      Object.entries(d.activity_log || {}).forEach(([k, v]: any) => {
        al[k] = { rounds: v.rounds || 0, minutes: v.minutes ? String(v.minutes) : "" };
      });
      setActLog(al);
      setNotes(d.notes || "");
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const setRounds = (k: string, target: number, delta: number) => {
    if (Platform.OS !== "web") Haptics.selectionAsync().catch(() => {});
    setActLog((a) => {
      const cur = a[k] || { rounds: 0, minutes: "" };
      const rounds = Math.max(0, Math.min(target, cur.rounds + delta));
      return { ...a, [k]: { ...cur, rounds } };
    });
  };
  const setMinutes = (k: string, v: string) =>
    setActLog((a) => ({ ...a, [k]: { rounds: a[k]?.rounds || 0, minutes: v.replace(/[^0-9]/g, "") } }));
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
      const activity_log: Record<string, { rounds: number; minutes: number }> = {};
      Object.entries(actLog).forEach(([k, v]) => {
        if (v.rounds || v.minutes) activity_log[k] = { rounds: v.rounds, minutes: parseInt(v.minutes) || 0 };
      });
      await api.post("/member/recovery/daily-log", { ...m, activity_log, notes });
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

        {/* Recovery activities: mark rounds done + log time */}
        <Card>
          <AppText variant="label" style={{ marginBottom: 4 }}>Recovery tools</AppText>
          <AppText variant="small" style={{ color: colors.faint, marginBottom: space.md }}>Mark each round done and log the time you spent.</AppText>
          {data.activities_catalog.map((a: any) => {
            const entry = actLog[a.key] || { rounds: 0, minutes: "" };
            const complete = entry.rounds >= a.target;
            return (
              <View key={a.key} testID={`rec-act-${a.key}`} style={{ paddingVertical: space.sm, borderBottomWidth: 1, borderBottomColor: colors.border }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <View style={{ width: 36, height: 36, borderRadius: radius.sm, backgroundColor: (complete ? a.accent : colors.panel2), alignItems: "center", justifyContent: "center" }}>
                    <Ionicons name={a.icon} size={18} color={complete ? "#04110F" : a.accent} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <AppText variant="body" style={{ color: colors.onSurface }}>{a.name}</AppText>
                    <AppText variant="small" style={{ color: colors.faint }}>{`Target: ${a.target}× round${a.target > 1 ? "s" : ""}`}</AppText>
                  </View>
                  {complete ? <Feather name="check-circle" size={18} color={a.accent} /> : null}
                </View>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10, marginTop: 10 }}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                    <Pressable testID={`rec-round-minus-${a.key}`} onPress={() => setRounds(a.key, a.target, -1)} style={{ width: 32, height: 32, borderRadius: 16, borderWidth: 1, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" }}>
                      <Feather name="minus" size={14} color={colors.onSurface} />
                    </Pressable>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 15, color: colors.onSurface, width: 44, textAlign: "center" }}>{entry.rounds}/{a.target}</AppText>
                    <Pressable testID={`rec-round-plus-${a.key}`} onPress={() => setRounds(a.key, a.target, 1)} style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: a.accent, alignItems: "center", justifyContent: "center" }}>
                      <Feather name="plus" size={14} color="#04110F" />
                    </Pressable>
                  </View>
                  <View style={{ flex: 1, flexDirection: "row", alignItems: "center", gap: 6 }}>
                    <TextInput
                      testID={`rec-min-${a.key}`} value={entry.minutes} onChangeText={(v) => setMinutes(a.key, v)}
                      keyboardType="number-pad" placeholder="0" placeholderTextColor={colors.faint}
                      style={{ flex: 1, height: 40, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 15 }}
                    />
                    <AppText variant="small" style={{ color: colors.faint }}>min</AppText>
                  </View>
                </View>
              </View>
            );
          })}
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

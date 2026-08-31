import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, TextInput, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Ring, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function fmtSleep(h: number) {
  if (!h) return "—";
  const hh = Math.floor(h);
  const mm = Math.round((h - hh) * 60);
  return `${hh}h ${String(mm).padStart(2, "0")}m`;
}
const DOW = ["S", "M", "T", "W", "T", "F", "S"];

const FIELD_LABEL = {
  fontFamily: font.displaySemi, fontSize: 10, letterSpacing: 1,
  color: colors.faint,
} as const;

const FIELD_INPUT = {
  height: 40, textAlign: "center", backgroundColor: colors.panel2,
  borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border,
  color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 15,
} as const;

export default function Recovery() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [m, setM] = useState<any>({ sleep_hours: 8 });
  // temp_c is only set for the plunges and sauna; the boots have no temperature.
  const [actLog, setActLog] = useState<Record<string, { rounds: number; minutes: string; temp_c?: string }>>({});
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/recovery/daily");
      setData(d);
      const mm = d.metrics || {};
      setM({ sleep_hours: mm.sleep_hours ?? 8 });
      const al: Record<string, { rounds: number; minutes: string; temp_c: string }> = {};
      Object.entries(d.activity_log || {}).forEach(([k, v]: any) => {
        al[k] = {
          rounds: v.rounds || 0,
          minutes: v.minutes ? String(v.minutes) : "",
          temp_c: v.temp_c || v.temp_c === 0 ? String(v.temp_c) : "",
        };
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
  const setTemp = (key: string, v: string) =>
    setActLog((cur: any) => ({ ...cur, [key]: { ...(cur[key] || { rounds: 0, minutes: "" }), temp_c: v.replace(/[^0-9]/g, "") } }));
  const bumpSleep = (d: number) => setM((cur: any) => ({ ...cur, sleep_hours: Math.max(0, Math.min(14, +(cur.sleep_hours + d).toFixed(1))) }));

  const readiness = (() => {
    return Math.round(Math.min((m.sleep_hours || 0) / 8, 1) * 100);
  })();

  const save = async () => {
    setSaving(true); setSaved(false);
    try {
      const activity_log: Record<string, any> = {};
      Object.entries(actLog).forEach(([k, v]: any) => {
        if (v.rounds || v.minutes || v.temp_c) {
          activity_log[k] = { rounds: v.rounds, minutes: parseInt(v.minutes) || 0 };
          if (v.temp_c !== "" && v.temp_c != null) activity_log[k].temp_c = parseInt(v.temp_c);
        }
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
            <AppText variant="small" style={{ marginTop: 4 }}>Based on your sleep.</AppText>
          </View>
        </Card>

        {/* Metrics */}
        <Card>
          <AppText variant="label" style={{ marginBottom: space.md }}>How are you feeling?</AppText>
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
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
        </Card>

        {/* Recovery activities: mark rounds done + log time */}
        <Card>
          <AppText variant="label" style={{ marginBottom: 4 }}>Recovery tools</AppText>
          <AppText variant="small" style={{ color: colors.faint, marginBottom: space.md }}>Mark each round done and log the time you spent.</AppText>
          {data.activities_catalog.map((a: any) => {
            const entry = actLog[a.key] || { rounds: 0, minutes: "", temp_c: "" };
            const complete = entry.rounds >= a.target;
            return (
              <View key={a.key} testID={`rec-act-${a.key}`} style={{ paddingVertical: space.sm, borderBottomWidth: 1, borderBottomColor: colors.border }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <View style={{ width: 36, height: 36, borderRadius: radius.sm, backgroundColor: (complete ? a.accent : colors.panel2), alignItems: "center", justifyContent: "center" }}>
                    <Ionicons name={a.icon} size={18} color={complete ? "#04110F" : a.accent} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <AppText variant="body" style={{ color: colors.onSurface }}>{a.name}</AppText>
                    <AppText variant="small" style={{ color: colors.faint }}>
                      {`Target: ${a.target}× round${a.target > 1 ? "s" : ""}`}{a.temp_hint ? ` · usually ${a.temp_hint}` : ""}
                    </AppText>
                  </View>
                  {complete ? <Feather name="check-circle" size={18} color={a.accent} /> : null}
                </View>
                {/* Three labelled columns. The old row put two identical boxes
                    side by side with only a trailing "min" / "°C" to tell them
                    apart, which is exactly the thing you had to stop and decode. */}
                <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, marginTop: 12 }}>
                  <View style={{ gap: 5 }}>
                    <AppText style={FIELD_LABEL}>ROUNDS</AppText>
                    <View style={{ flexDirection: "row", alignItems: "center", gap: 8, height: 40 }}>
                      <Pressable testID={`rec-round-minus-${a.key}`} onPress={() => setRounds(a.key, a.target, -1)} style={{ width: 30, height: 30, borderRadius: 15, borderWidth: 1, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" }}>
                        <Feather name="minus" size={13} color={colors.onSurface} />
                      </Pressable>
                      <AppText style={{ fontFamily: font.displaySemi, fontSize: 15, color: colors.onSurface, width: 34, textAlign: "center" }}>{entry.rounds}/{a.target}</AppText>
                      <Pressable testID={`rec-round-plus-${a.key}`} onPress={() => setRounds(a.key, a.target, 1)} style={{ width: 30, height: 30, borderRadius: 15, backgroundColor: a.accent, alignItems: "center", justifyContent: "center" }}>
                        <Feather name="plus" size={13} color="#04110F" />
                      </Pressable>
                    </View>
                  </View>

                  <View style={{ flex: 1, gap: 5 }}>
                    <AppText style={FIELD_LABEL}>MINUTES</AppText>
                    <TextInput
                      testID={`rec-min-${a.key}`} value={entry.minutes} onChangeText={(v) => setMinutes(a.key, v)}
                      keyboardType="number-pad" placeholder="0" placeholderTextColor={colors.faint}
                      style={FIELD_INPUT}
                    />
                  </View>

                  {/* Temperature is part of the dose for the plunges and sauna. */}
                  {a.temp_c ? (
                    <View style={{ flex: 1, gap: 5 }}>
                      <AppText style={[FIELD_LABEL, { color: a.accent }]}>TEMP °C</AppText>
                      <TextInput
                        testID={`rec-temp-${a.key}`} value={entry.temp_c} onChangeText={(v) => setTemp(a.key, v)}
                        keyboardType="number-pad"
                        placeholder={a.temp_hint ? a.temp_hint.replace(/[^0-9–-]/g, "").split(/[–-]/)[0] : ""}
                        placeholderTextColor={colors.faint}
                        style={[FIELD_INPUT, { borderColor: entry.temp_c ? a.accent + "66" : colors.border }]}
                      />
                    </View>
                  ) : null}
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

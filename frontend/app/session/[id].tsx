import { useEffect, useState, useCallback } from "react";
import { View, Pressable, TextInput, StyleSheet } from "react-native";
import { KeyboardAwareScrollView, KeyboardStickyView } from "react-native-keyboard-controller";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { Platform } from "react-native";
import { api } from "@/src/api";
import { AppText, Header, Button, Loading, Card } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

type SetV = { load: string; reps: string; rpe: string };
type EntryV = { sets: SetV[]; completed: boolean; pain_flag: boolean; substitution: string };

function Stepper({ value, onChange, step = 2.5, testID }: any) {
  const num = parseFloat(value) || 0;
  return (
    <View style={styles.stepper}>
      <Pressable testID={`${testID}-minus`} onPress={() => onChange(String(Math.max(0, +(num - step).toFixed(1))))} style={styles.stepBtn}>
        <Feather name="minus" size={14} color={colors.subtle} />
      </Pressable>
      <TextInput
        testID={testID}
        value={value}
        onChangeText={onChange}
        keyboardType="decimal-pad"
        style={styles.stepInput}
        placeholderTextColor={colors.faint}
        placeholder="0"
      />
      <Pressable testID={`${testID}-plus`} onPress={() => onChange(String(+(num + step).toFixed(1)))} style={styles.stepBtn}>
        <Feather name="plus" size={14} color={colors.brand} />
      </Pressable>
    </View>
  );
}

export default function SessionLog() {
  const { id, week } = useLocalSearchParams<{ id: string; week: string }>();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [entries, setEntries] = useState<Record<string, EntryV>>({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    const d = await api.get(`/member/session/${id}?week=${week || 0}`);
    setData(d);
    const init: Record<string, EntryV> = {};
    for (const pod of d.session.pods) {
      const existing = d.existing_log?.entries?.find((e: any) => e.exercise_id === pod.exercise_id);
      const prevLoad = pod.previous?.top_set?.load;
      const count = pod.sets || 3;
      init[pod.exercise_id] = existing
        ? {
            sets: existing.sets.map((s: any) => ({ load: String(s.load), reps: String(s.reps), rpe: s.rpe ? String(s.rpe) : "" })),
            completed: existing.completed, pain_flag: existing.pain_flag, substitution: existing.substitution || "",
          }
        : {
            sets: Array.from({ length: count }, () => ({ load: prevLoad ? String(prevLoad) : "", reps: String(parseInt(pod.reps) || 0), rpe: "" })),
            completed: false, pain_flag: false, substitution: "",
          };
    }
    setEntries(init);
  }, [id, week]);

  useEffect(() => { load().catch(() => {}); }, [load]);

  if (!data) return <Loading testID="session-loading" />;

  const setSet = (ex: string, i: number, k: keyof SetV, v: string) =>
    setEntries((cur) => {
      const e = { ...cur[ex] };
      e.sets = e.sets.map((s, idx) => (idx === i ? { ...s, [k]: v } : s));
      return { ...cur, [ex]: e };
    });

  const togglePain = (ex: string) =>
    setEntries((cur) => ({ ...cur, [ex]: { ...cur[ex], pain_flag: !cur[ex].pain_flag } }));
  const toggleDone = (ex: string) =>
    setEntries((cur) => ({ ...cur, [ex]: { ...cur[ex], completed: !cur[ex].completed } }));

  const save = async () => {
    setSaving(true);
    try {
      const payload = {
        session_id: data.session.id,
        session_title: data.session.title,
        week: data.week,
        day: data.session.day,
        session_rpe: null,
        entries: data.session.pods.map((pod: any) => {
          const e = entries[pod.exercise_id];
          return {
            exercise_id: pod.exercise_id,
            exercise_name: pod.exercise_name,
            completed: e.completed,
            pain_flag: e.pain_flag,
            substitution: e.substitution || null,
            notes: null,
            sets: e.sets
              .filter((s) => s.load !== "" || s.reps !== "")
              .map((s) => ({ load: parseFloat(s.load) || 0, reps: parseInt(s.reps) || 0, rpe: s.rpe ? parseFloat(s.rpe) : null })),
          };
        }),
      };
      await api.post("/member/workout-log", payload);
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      setTimeout(() => router.back(), 700);
    } catch {
      setSaving(false);
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="session-screen">
      <Header title={data.session.title} subtitle={`Week ${data.week} · ${data.session.focus}`} onBack={() => router.back()} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, paddingBottom: 120, gap: space.md }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        {data.session.pods.map((pod: any, idx: number) => {
          const e = entries[pod.exercise_id];
          if (!e) return null;
          return (
            <Card key={pod.exercise_id} testID={`pod-${pod.exercise_id}`} style={e.completed ? { borderColor: colors.success } : e.pain_flag ? { borderColor: colors.error } : undefined}>
              <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}>
                <View style={{ flex: 1 }}>
                  <AppText variant="label">Pod {pod.pod}</AppText>
                  <AppText variant="h3">{pod.exercise_name}</AppText>
                  <AppText variant="small">{`${pod.sets} × ${pod.reps} · tempo ${pod.tempo} · RPE ${pod.target_rpe}`}</AppText>
                </View>
                <Pressable onPress={() => toggleDone(pod.exercise_id)} testID={`pod-done-${pod.exercise_id}`} hitSlop={8}>
                  <Feather name={e.completed ? "check-circle" : "circle"} size={26} color={e.completed ? colors.success : colors.faint} />
                </Pressable>
              </View>

              {pod.previous ? (
                <View style={styles.prevBadge}>
                  <Feather name="rotate-ccw" size={11} color={colors.subtle} />
                  <AppText variant="small">{`Last (Wk ${pod.previous.week}): ${pod.previous.top_set?.load}kg × ${pod.previous.top_set?.reps}`}</AppText>
                </View>
              ) : (
                <View style={styles.prevBadge}><AppText variant="small">No previous data — set your baseline.</AppText></View>
              )}

              {/* Column headers */}
              <View style={styles.setHeader}>
                <AppText variant="label" style={{ width: 34 }}>Set</AppText>
                <AppText variant="label" style={{ flex: 1, textAlign: "center" }}>Load (kg)</AppText>
                <AppText variant="label" style={{ flex: 1, textAlign: "center" }}>Reps</AppText>
                <AppText variant="label" style={{ width: 54, textAlign: "center" }}>RPE</AppText>
              </View>

              {e.sets.map((s, i) => (
                <View key={i} style={styles.setRow}>
                  <View style={styles.setNum}><AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{i + 1}</AppText></View>
                  <View style={{ flex: 1 }}>
                    <Stepper value={s.load} step={2.5} onChange={(v: string) => setSet(pod.exercise_id, i, "load", v)} testID={`set-load-${pod.exercise_id}-${i}`} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <Stepper value={s.reps} step={1} onChange={(v: string) => setSet(pod.exercise_id, i, "reps", v)} testID={`set-reps-${pod.exercise_id}-${i}`} />
                  </View>
                  <TextInput
                    testID={`set-rpe-${pod.exercise_id}-${i}`}
                    value={s.rpe}
                    onChangeText={(v) => setSet(pod.exercise_id, i, "rpe", v)}
                    keyboardType="decimal-pad"
                    placeholder="-"
                    placeholderTextColor={colors.faint}
                    style={styles.rpeInput}
                  />
                </View>
              ))}

              <Pressable onPress={() => togglePain(pod.exercise_id)} testID={`pod-pain-${pod.exercise_id}`} style={styles.painRow}>
                <Feather name="alert-triangle" size={14} color={e.pain_flag ? colors.error : colors.faint} />
                <AppText variant="small" style={{ color: e.pain_flag ? colors.error : colors.subtle }}>
                  {e.pain_flag ? "Pain flagged — coach will be notified" : "Flag pain / discomfort"}
                </AppText>
              </Pressable>
            </Card>
          );
        })}
      </KeyboardAwareScrollView>

      <KeyboardStickyView>
        <View style={styles.footer}>
          <Button
            title={saved ? "Saved ✓" : "Save Session"}
            icon={saved ? "check" : "save"}
            loading={saving}
            onPress={save}
            testID="session-save"
            variant={saved ? "secondary" : "primary"}
          />
        </View>
      </KeyboardStickyView>
    </View>
  );
}

const styles = StyleSheet.create({
  prevBadge: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.sm, marginBottom: space.sm, backgroundColor: colors.panel2, paddingHorizontal: 10, paddingVertical: 6, borderRadius: radius.sm, alignSelf: "flex-start" },
  setHeader: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 6, marginTop: 2 },
  setRow: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 8 },
  setNum: { width: 34, height: 34, borderRadius: radius.sm, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" },
  stepper: { flexDirection: "row", alignItems: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  stepBtn: { paddingHorizontal: 8, paddingVertical: 9 },
  stepInput: { flex: 1, textAlign: "center", color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16, paddingVertical: 8 },
  rpeInput: { width: 54, height: 36, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.body },
  painRow: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: space.sm, paddingTop: space.sm, borderTopWidth: 1, borderTopColor: colors.border },
  footer: { padding: space.lg, paddingBottom: 34, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface },
});

import { useCallback, useState } from "react";
import { View, TextInput, Platform, Pressable, StyleSheet } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const EFFORT_SCALE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];

/** Pick exactly one; tapping the chosen one clears it again. */
function PickRow({ options, value, onPick, testID }: {
  options: (string | number)[];
  value: string | number | null;
  onPick: (v: any) => void;
  testID: string;
}) {
  return (
    <View style={styles.pickRow}>
      {options.map((o) => {
        const on = value === o;
        return (
          <Pressable
            key={String(o)}
            testID={`${testID}-${o}`}
            onPress={() => onPick(on ? null : o)}
            style={[styles.pickChip, on && { backgroundColor: colors.brand, borderColor: colors.brand }]}
            hitSlop={4}
          >
            <AppText variant="small" style={{ color: on ? colors.surface : colors.onSurface, fontFamily: font.displaySemi }}>
              {o}
            </AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

export default function Boxing() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [feel, setFeel] = useState<string | null>(null);
  const [effort, setEffort] = useState<number | null>(null);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/boxing");
      setData(d);
      setFeel(d.existing?.feel ?? null);
      setEffort(d.existing?.effort_scale != null ? Number(d.existing.effort_scale) : null);
      setNotes(d.existing?.notes || "");
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="boxing-loading" />;

  const save = async () => {
    setSaving(true); setSaved(false);
    try {
      await api.post("/member/boxing/log", {
        week: data.week,
        feel,
        effort_scale: effort,
        notes: notes.trim() || null,
      });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      await load();
      setTimeout(() => setSaved(false), 1800);
    } catch {} finally { setSaving(false); }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="boxing-screen">
      <Header title="Boxing" subtitle={`Week ${data.week} · The Hyper Chamber`} onBack={() => router.back()} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 120 }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        <Card style={{ alignItems: "center", paddingVertical: space.lg, borderColor: "#F472B655" }}>
          <View style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: "#F472B622", alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="hand-left-outline" size={30} color="#F472B6" />
          </View>
          <AppText variant="body" style={{ textAlign: "center", marginTop: space.md }}>
            Coach-led or automated rounds on the bag and the pads. Nothing to count — just tell your coach how it went.
          </AppText>
        </Card>

        <Card testID="boxing-checkin">
          <AppText variant="label" style={{ marginBottom: 6 }}>{data.feel_prompt || "How did it feel?"}</AppText>
          <PickRow options={data.feel_options || []} value={feel} onPick={setFeel} testID="boxing-feel" />

          <AppText variant="label" style={{ marginTop: space.md, marginBottom: 6 }}>
            {data.effort_prompt || "Effort (1-10)"}
          </AppText>
          <PickRow options={EFFORT_SCALE} value={effort} onPick={setEffort} testID="boxing-effort" />
          <AppText variant="small" style={{ color: colors.faint, marginTop: 6 }}>
            1 is easy, 10 is everything you had.
          </AppText>
        </Card>

        <Card testID="boxing-notes-card">
          <AppText variant="label" style={{ marginBottom: 6 }}>Anything you want to add</AppText>
          <TextInput
            testID="boxing-notes" value={notes} onChangeText={setNotes}
            placeholder="Rounds, drills, how it felt…" placeholderTextColor={colors.faint}
            multiline style={{ minHeight: 54, backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, padding: 10, color: colors.onSurface, fontFamily: font.body, fontSize: 14, textAlignVertical: "top" }}
          />
        </Card>

        {data.history?.length ? (
          <Card testID="boxing-history">
            <AppText variant="label" style={{ marginBottom: space.sm }}>Recent sessions</AppText>
            {data.history.map((h: any) => (
              <View key={h.week} style={{ flexDirection: "row", alignItems: "center", paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: colors.border }}>
                <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>Week {h.week}</AppText>
                <AppText variant="small" style={{ color: colors.subtle }}>
                  {h.feel ?? "—"} · Effort {h.effort_scale ?? "—"}/10
                </AppText>
              </View>
            ))}
          </Card>
        ) : null}
      </KeyboardAwareScrollView>

      <View style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 30 : 16, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
        <Button title={saved ? "Saved ✓" : "Save Session"} icon={saved ? "check" : "save"} onPress={save} loading={saving} testID="boxing-save" />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  pickRow: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  pickChip: {
    paddingHorizontal: 12, paddingVertical: 8, borderRadius: radius.sm, minWidth: 38,
    alignItems: "center", backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border,
  },
});

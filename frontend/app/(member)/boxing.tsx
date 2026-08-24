import { useCallback, useState } from "react";
import { View, TextInput, Platform } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Boxing() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [avg, setAvg] = useState("");
  const [max, setMax] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/boxing");
      setData(d);
      setAvg(d.existing?.avg_bpm != null ? String(d.existing.avg_bpm) : "");
      setMax(d.existing?.max_bpm != null ? String(d.existing.max_bpm) : "");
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
        avg_bpm: avg ? parseInt(avg) : null,
        max_bpm: max ? parseInt(max) : null,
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
      <Header title="Boxing" subtitle={`Week ${data.week} · heart rate`} onBack={() => router.back()} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 120 }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        <Card style={{ alignItems: "center", paddingVertical: space.lg, borderColor: "#F472B655" }}>
          <View style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: "#F472B622", alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="hand-left-outline" size={30} color="#F472B6" />
          </View>
          <AppText variant="body" style={{ textAlign: "center", marginTop: space.md }}>
            Boxing is tracked by heart rate only — no machines. Enter your average and max BPM for this session.
          </AppText>
        </Card>

        <Card testID="boxing-hr">
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <Feather name="heart" size={16} color={colors.error} />
            <AppText variant="h3" style={{ fontSize: 15 }}>Heart rate · Week {data.week}</AppText>
          </View>
          <View style={{ flexDirection: "row", gap: 12, marginTop: space.md }}>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>Avg BPM</AppText>
              <TextInput testID="boxing-avg" value={avg} onChangeText={setAvg} keyboardType="number-pad" placeholder="0" placeholderTextColor={colors.faint} style={styles_metric} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>Max BPM</AppText>
              <TextInput testID="boxing-max" value={max} onChangeText={setMax} keyboardType="number-pad" placeholder="0" placeholderTextColor={colors.faint} style={styles_metric} />
            </View>
          </View>
          <AppText variant="label" style={{ marginTop: space.md, marginBottom: 6 }}>Notes</AppText>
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
                  Avg {h.avg_bpm ?? "—"} · Max {h.max_bpm ?? "—"} BPM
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

const styles_metric = { height: 44, textAlign: "center" as const, backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 };

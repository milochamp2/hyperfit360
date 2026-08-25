import { useCallback, useState } from "react";
import { View, TextInput, Platform } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { MyZoneMetrics, MyZoneValues, emptyMyZone, myZoneFromLog, myZonePayload } from "@/src/myzone";
import { colors, space, radius, font } from "@/src/theme";

export default function Boxing() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [mz, setMz] = useState<MyZoneValues>(emptyMyZone());
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/boxing");
      setData(d);
      setMz(myZoneFromLog(d.existing));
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
        ...myZonePayload(mz),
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
      <Header title="Boxing" subtitle={`Week ${data.week} · MyZone`} onBack={() => router.back()} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 120 }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        <Card style={{ alignItems: "center", paddingVertical: space.lg, borderColor: "#F472B655" }}>
          <View style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: "#F472B622", alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="hand-left-outline" size={30} color="#F472B6" />
          </View>
          <AppText variant="body" style={{ textAlign: "center", marginTop: space.md }}>
            Boxing conditioning — no machines. Enter your MyZone belt data for this session.
          </AppText>
        </Card>

        <MyZoneMetrics values={mz} onChange={setMz} testID="boxing-myzone" />

        <Card testID="boxing-notes-card">
          <AppText variant="label" style={{ marginBottom: 6 }}>Notes</AppText>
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
                  {h.meps ?? "—"} MEPs · {h.effort ?? "—"}% · {h.kcal ?? "—"} kcal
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

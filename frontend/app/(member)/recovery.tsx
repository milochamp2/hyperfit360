import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, TextInput, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const STEP = 3;

export default function Recovery() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [vals, setVals] = useState<Record<string, number>>({});
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/recovery");
      setData(d);
      const v: Record<string, number> = {};
      d.modalities.forEach((m: any) => { v[m.key] = m.minutes || 0; });
      setVals(v);
      setNotes(d.notes || "");
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const bump = (key: string, delta: number) => {
    if (Platform.OS !== "web") Haptics.selectionAsync().catch(() => {});
    setVals((v) => ({ ...v, [key]: Math.max(0, (v[key] || 0) + delta) }));
  };

  const save = async () => {
    setSaving(true); setSaved(false);
    try {
      await api.post("/member/recovery/log", { entries: vals, notes });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      await load();
      setTimeout(() => setSaved(false), 2000);
    } catch {} finally { setSaving(false); }
  };

  if (!data) return <Loading testID="recovery-loading" />;
  const total = Object.values(vals).reduce((a, b) => a + (b || 0), 0);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="recovery-screen">
      <Header title="Recovery" subtitle="1 session per week" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 130 }}>
        <Card style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", borderColor: data.this_week_done ? colors.success : colors.border }} testID="recovery-summary">
          <View>
            <AppText variant="label">This week</AppText>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: 2 }}>
              <Ionicons name={data.this_week_done ? "checkmark-circle" : "ellipse-outline"} size={20} color={data.this_week_done ? colors.success : colors.faint} />
              <AppText variant="h3">{data.this_week_done ? "Session logged" : "Not logged yet"}</AppText>
            </View>
          </View>
          <View style={{ alignItems: "flex-end" }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.brandDim, paddingHorizontal: 12, paddingVertical: 7, borderRadius: radius.pill }}>
              <Ionicons name="flame" size={15} color={colors.brand} />
              <AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{data.streak} wk streak</AppText>
            </View>
            <AppText variant="small" style={{ fontSize: 10, marginTop: 4 }}>{data.weeks_completed} weeks total</AppText>
          </View>
        </Card>

        <AppText variant="label" style={{ marginTop: space.sm }}>Log your session · {total} min</AppText>
        {data.modalities.map((m: any) => {
          const val = vals[m.key] || 0;
          const active = val > 0;
          return (
            <Card key={m.key} testID={`recovery-${m.key}`} style={active ? { borderColor: m.accent } : undefined}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                <View style={{ width: 44, height: 44, borderRadius: radius.md, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: active ? m.accent : colors.border }}>
                  <Ionicons name={m.icon} size={22} color={active ? m.accent : colors.subtle} />
                </View>
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{m.name}</AppText>
                  <AppText variant="small">{m.hint}</AppText>
                </View>
                {active ? <Feather name="check-circle" size={18} color={m.accent} /> : null}
              </View>
              <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginTop: space.md }}>
                <Pressable testID={`recovery-minus-${m.key}`} onPress={() => bump(m.key, -STEP)} disabled={val === 0} style={{ width: 46, height: 46, borderRadius: 23, borderWidth: 1, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center", opacity: val === 0 ? 0.4 : 1 }}>
                  <Feather name="minus" size={20} color={colors.onSurface} />
                </Pressable>
                <View style={{ alignItems: "center" }}>
                  <AppText style={{ fontFamily: font.display, fontSize: 30, color: active ? colors.onSurface : colors.faint }}>{val}</AppText>
                  <AppText variant="small" style={{ fontSize: 10, marginTop: -2 }}>minutes</AppText>
                </View>
                <Pressable testID={`recovery-plus-${m.key}`} onPress={() => bump(m.key, STEP)} style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: colors.brand, alignItems: "center", justifyContent: "center" }}>
                  <Feather name="plus" size={20} color={colors.onBrand} />
                </Pressable>
              </View>
            </Card>
          );
        })}

        <Card>
          <AppText variant="label" style={{ marginBottom: 8 }}>Notes (optional)</AppText>
          <TextInput
            testID="recovery-notes"
            value={notes}
            onChangeText={setNotes}
            placeholder="How did it feel? Contrast rounds, temp, etc."
            placeholderTextColor={colors.faint}
            multiline
            style={{ minHeight: 60, color: colors.onSurface, fontFamily: font.body, fontSize: 14, textAlignVertical: "top" }}
          />
        </Card>

        {data.recent?.length ? (
          <>
            <AppText variant="label" style={{ marginTop: space.sm }}>Recent weeks</AppText>
            {data.recent.map((r: any) => (
              <Card key={r.week} testID={`recovery-recent-${r.week}`} style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: space.md }}>
                <AppText variant="body" style={{ color: colors.onSurface }}>{r.week.replace("-W", " · Week ")}</AppText>
                <AppText variant="body" style={{ color: colors.brand, fontFamily: font.displaySemi }}>{r.total} min</AppText>
              </Card>
            ))}
          </>
        ) : null}
      </ScrollView>

      <View style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 30 : 16, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
        <Button title={saved ? "Saved ✓" : "Save This Week's Session"} icon={saved ? "check" : "save"} onPress={save} loading={saving} testID="recovery-save" />
      </View>
    </View>
  );
}

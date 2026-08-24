import { useCallback, useState } from "react";
import { View, TextInput, Platform, Pressable } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const MM = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function shortDate(iso: string) {
  const d = new Date(iso);
  return `${d.getDate()} ${MM[d.getMonth()]}`;
}

function Metric({ label, unit, value, onChange, testID }: any) {
  return (
    <View style={{ flex: 1 }}>
      <AppText variant="label" style={{ marginBottom: 6 }}>{label}{unit ? ` (${unit})` : ""}</AppText>
      <TextInput
        testID={testID} value={value} onChangeText={onChange} keyboardType="decimal-pad"
        placeholder="—" placeholderTextColor={colors.faint}
        style={{ height: 46, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 }}
      />
    </View>
  );
}

export default function HealthTracking() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [form, setForm] = useState<any>({ weight: "", height: "", sleep: "", water: "", steps: "", hr: "" });
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/health-tracking");
      setData(d);
      const m = d.metrics || {};
      setForm({
        weight: m.weight_kg != null ? String(m.weight_kg) : "",
        height: d.height_cm != null ? String(d.height_cm) : "",
        sleep: m.sleep_hours != null ? String(m.sleep_hours) : "",
        water: m.water_glasses != null ? String(m.water_glasses) : "",
        steps: m.steps != null ? String(m.steps) : "",
        hr: m.resting_hr != null ? String(m.resting_hr) : "",
      });
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="health-tracking-loading" />;

  const bmi = (() => {
    const h = parseFloat(form.height), w = parseFloat(form.weight);
    if (h > 0 && w > 0) return (w / ((h / 100) * (h / 100))).toFixed(1);
    return data.bmi != null ? String(data.bmi) : null;
  })();

  const bumpWater = (delta: number) =>
    setForm((f: any) => ({ ...f, water: String(Math.max(0, (parseInt(f.water) || 0) + delta)) }));

  const save = async () => {
    setSaving(true); setSaved(false);
    try {
      await api.post("/member/health-tracking/log", {
        weight_kg: form.weight ? parseFloat(form.weight) : null,
        height_cm: form.height ? parseFloat(form.height) : null,
        sleep_hours: form.sleep ? parseFloat(form.sleep) : null,
        water_glasses: form.water ? parseInt(form.water) : null,
        steps: form.steps ? parseInt(form.steps) : null,
        resting_hr: form.hr ? parseInt(form.hr) : null,
      });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      await load();
      setTimeout(() => setSaved(false), 2000);
    } catch {} finally { setSaving(false); }
  };

  const trend = data.trend || [];
  const weights = trend.map((t: any) => t.weight_kg);
  const lo = weights.length ? Math.min(...weights) - 0.5 : 0;
  const hi = weights.length ? Math.max(...weights) + 0.5 : 1;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="health-tracking-screen">
      <Header title="Health & Tracking" subtitle="Body stats & daily health metrics" onBack={() => router.back()} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 120 }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        {/* Body stats */}
        <Card testID="ht-body">
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <Ionicons name="body-outline" size={16} color={colors.brand} />
            <AppText variant="h3" style={{ fontSize: 15 }}>Body stats</AppText>
          </View>
          <View style={{ flexDirection: "row", gap: 12, marginTop: space.md }}>
            <Metric label="Weight" unit="kg" value={form.weight} onChange={(v: string) => setForm((f: any) => ({ ...f, weight: v }))} testID="ht-weight" />
            <Metric label="Height" unit="cm" value={form.height} onChange={(v: string) => setForm((f: any) => ({ ...f, height: v }))} testID="ht-height" />
          </View>
          {bmi ? (
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.md, backgroundColor: colors.panel2, borderRadius: radius.sm, paddingHorizontal: 12, paddingVertical: 8, alignSelf: "flex-start" }}>
              <Feather name="activity" size={13} color={colors.brand} />
              <AppText variant="small">BMI ≈ <AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{bmi}</AppText> — a rough guide only</AppText>
            </View>
          ) : null}
        </Card>

        {/* Weight trend */}
        {trend.length >= 2 ? (
          <Card testID="ht-trend">
            <AppText variant="label" style={{ marginBottom: space.md }}>Weight trend</AppText>
            <View style={{ flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between", height: 110 }}>
              {trend.map((t: any, i: number) => {
                const h = hi > lo ? 20 + ((t.weight_kg - lo) / (hi - lo)) * 70 : 60;
                return (
                  <View key={i} style={{ alignItems: "center", flex: 1, gap: 5 }}>
                    <AppText variant="small" style={{ fontSize: 9, color: colors.brand }}>{t.weight_kg}</AppText>
                    <View style={{ width: 12, height: h, borderRadius: 6, backgroundColor: colors.brand }} />
                    <AppText variant="small" style={{ fontSize: 8, color: colors.faint }}>{shortDate(t.date)}</AppText>
                  </View>
                );
              })}
            </View>
          </Card>
        ) : null}

        {/* Daily metrics */}
        <Card testID="ht-daily">
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <Ionicons name="pulse-outline" size={16} color={colors.brand} />
            <AppText variant="h3" style={{ fontSize: 15 }}>Today&apos;s health</AppText>
          </View>
          <View style={{ flexDirection: "row", gap: 12, marginTop: space.md }}>
            <Metric label="Sleep" unit="hrs" value={form.sleep} onChange={(v: string) => setForm((f: any) => ({ ...f, sleep: v }))} testID="ht-sleep" />
            <Metric label="Steps" unit="" value={form.steps} onChange={(v: string) => setForm((f: any) => ({ ...f, steps: v }))} testID="ht-steps" />
          </View>
          <View style={{ flexDirection: "row", gap: 12, marginTop: space.md, alignItems: "flex-end" }}>
            <Metric label="Resting HR" unit="bpm" value={form.hr} onChange={(v: string) => setForm((f: any) => ({ ...f, hr: v }))} testID="ht-hr" />
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>Water (glasses)</AppText>
              <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", height: 46, backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 8 }}>
                <Pressable testID="ht-water-minus" onPress={() => bumpWater(-1)} hitSlop={8} style={{ padding: 6 }}>
                  <Feather name="minus" size={16} color={colors.subtle} />
                </Pressable>
                <AppText style={{ fontFamily: font.displaySemi, fontSize: 16, color: colors.onSurface }}>{form.water || "0"}</AppText>
                <Pressable testID="ht-water-plus" onPress={() => bumpWater(1)} hitSlop={8} style={{ padding: 6 }}>
                  <Feather name="plus" size={16} color={colors.brand} />
                </Pressable>
              </View>
            </View>
          </View>
        </Card>

        <AppText variant="small" style={{ color: colors.faint, paddingHorizontal: 4 }}>
          Health tracking is supportive guidance — not a medical diagnosis.
        </AppText>
      </KeyboardAwareScrollView>

      <View style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 30 : 16, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
        <Button title={saved ? "Saved ✓" : "Save Today"} icon={saved ? "check" : "save"} onPress={save} loading={saving} testID="ht-save" />
      </View>
    </View>
  );
}

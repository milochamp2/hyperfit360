import { useCallback, useEffect, useState } from "react";
import { View, Pressable, StyleSheet } from "react-native";
import { KeyboardAwareScrollView, KeyboardStickyView } from "react-native-keyboard-controller";
import { useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Field, Loading, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Tests() {
  const [members, setMembers] = useState<any[]>([]);
  const [batteries, setBatteries] = useState<any[]>([]);
  const [memberId, setMemberId] = useState<string>("");
  const [batteryId, setBatteryId] = useState<string>("");
  const [week, setWeek] = useState(1);
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  const load = useCallback(async () => {
    const [m, b] = await Promise.all([api.get("/coach/members"), api.get("/coach/test-batteries")]);
    setMembers(m);
    setBatteries(b);
    if (b[0]) setBatteryId(b[0].id);
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const battery = batteries.find((b) => b.id === batteryId);
  const member = members.find((m) => m.id === memberId);

  /**
   * Selecting an athlete pins the battery they were tested on before.
   *
   * The server now refuses a retest on a different battery, because comparing
   * a sprint time against a squat weight produced real percentages in a real
   * member's report. Defaulting it here means a coach never hits that error.
   */
  const pickMember = (m: any) => {
    setMemberId(m.id);
    setValues({});
    if (m.test_battery_id && batteries.some((b) => b.id === m.test_battery_id)) {
      setBatteryId(m.test_battery_id);
    }
  };

  // Locked once a baseline exists: changing it is the mistake, not the intent.
  const batteryLocked = !!(member?.test_battery_id
    && batteries.some((b) => b.id === member.test_battery_id));

  const submit = async () => {
    if (!memberId || !battery) { setMsg("Select a member and battery."); return; }
    const results = battery.tests
      .filter((t: any) => values[t.key] !== undefined && values[t.key] !== "")
      .map((t: any) => ({ key: t.key, name: t.name, unit: t.unit, value: parseFloat(values[t.key]) || 0 }));
    if (!results.length) { setMsg("Enter at least one measure."); return; }
    setSaving(true);
    setMsg("");
    try {
      await api.post("/coach/test", { member_id: memberId, battery_id: batteryId, week, results, complete: true });
      setMsg(`Recorded Week ${week} test for ${members.find((m) => m.id === memberId)?.name}.`);
      setValues({});
    } catch (e: any) { setMsg(e?.message || "Failed"); } finally { setSaving(false); }
  };

  if (!batteries.length) return <Loading testID="tests-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-tests">
      <Header title="Test recorder" subtitle="Week 1 / Week 12 · tailored & PT clients" />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 120 }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        <Card>
          <AppText variant="label" style={{ marginBottom: space.sm }}>Athlete</AppText>
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
            {members.map((m) => (
              <Pressable key={m.id} testID={`test-member-${m.id}`} onPress={() => pickMember(m)} style={[styles.pick, memberId === m.id && { backgroundColor: colors.brand, borderColor: colors.brand }]}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                  <AppText style={{ color: memberId === m.id ? colors.onBrand : colors.muted, fontFamily: font.displayMed, fontSize: 13 }}>{m.name}</AppText>
                  {/* Week 1/12 only means something on the 12-week program. */}
                  {!m.twelve_week_enrolled ? (
                    <Feather name="alert-circle" size={12}
                      color={memberId === m.id ? colors.onBrand : colors.warning} />
                  ) : null}
                </View>
              </Pressable>
            ))}
          </View>

          {member && !member.twelve_week_enrolled ? (
            <AppText testID="test-not-enrolled" variant="small" style={{ color: colors.warning, marginTop: space.sm }}>
              {member.name.split(" ")[0]} isn't on the 12-Week Program, so a Week 12 retest
              will never come around. You can still record a baseline.
            </AppText>
          ) : null}
        </Card>

        <Card>
          <AppText variant="label" style={{ marginBottom: space.sm }}>Battery</AppText>
          <View style={{ flexDirection: "row", gap: 8, marginBottom: space.md }}>
            {batteries.map((b) => (
              <Pressable key={b.id} testID={`test-battery-${b.id}`}
                onPress={() => !batteryLocked && setBatteryId(b.id)}
                disabled={batteryLocked && b.id !== batteryId}
                style={[styles.pick, batteryId === b.id && { backgroundColor: colors.brand, borderColor: colors.brand },
                  batteryLocked && b.id !== batteryId && { opacity: 0.35 }]}>
                <AppText style={{ color: batteryId === b.id ? colors.onBrand : colors.muted, fontFamily: font.displayMed, fontSize: 13 }}>{b.name}</AppText>
              </Pressable>
            ))}
          </View>

          {batteryLocked ? (
            <AppText testID="battery-locked-hint" variant="small" style={{ color: colors.faint, marginBottom: space.md }}>
              Locked to the battery {member.name.split(" ")[0]} was tested on at Week 1 — a
              retest has to measure the same things to compare.
            </AppText>
          ) : null}

          <AppText variant="label" style={{ marginBottom: space.sm }}>Testing point</AppText>
          <View style={{ flexDirection: "row", gap: 8 }}>
            {[1, 12].map((w) => (
              <Pressable key={w} testID={`test-week-${w}`} onPress={() => setWeek(w)} style={[styles.pick, { flex: 1, alignItems: "center" }, week === w && { backgroundColor: colors.brand, borderColor: colors.brand }]}>
                <AppText style={{ color: week === w ? colors.onBrand : colors.muted, fontFamily: font.displaySemi }}>Week {w}</AppText>
              </Pressable>
            ))}
          </View>
        </Card>

        <Card>
          <AppText variant="label" style={{ marginBottom: space.md }}>{battery?.name} measures</AppText>
          {battery?.tests.map((t: any) => (
            <Field
              key={t.key}
              label={`${t.name} (${t.unit})`}
              placeholder="0"
              keyboardType="decimal-pad"
              value={values[t.key] || ""}
              onChangeText={(v: string) => setValues((c) => ({ ...c, [t.key]: v }))}
              testID={`test-value-${t.key}`}
            />
          ))}
        </Card>

        {msg ? <AppText variant="body" style={{ color: msg.startsWith("Recorded") ? colors.success : colors.warning }} testID="test-msg">{msg}</AppText> : null}
      </KeyboardAwareScrollView>

      <KeyboardStickyView>
        <View style={styles.footer}>
          <Button title="Record Test" icon="save" onPress={submit} loading={saving} testID="test-submit" />
        </View>
      </KeyboardStickyView>
    </View>
  );
}

const styles = StyleSheet.create({
  pick: { paddingHorizontal: 14, paddingVertical: 9, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.panel2 },
  footer: { padding: space.lg, paddingBottom: 34, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface },
});

import { useCallback, useState } from "react";
import { View, Pressable, StyleSheet, Linking } from "react-native";
import { KeyboardAwareScrollView, KeyboardStickyView } from "react-native-keyboard-controller";
import { useFocusEffect, useRouter } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Button, Field, Card, Rating, Loading, Tag } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const PCTS = [0, 25, 50, 75, 100];
const WHATSAPP_GREEN = "#25D366";

export default function Checkin() {
  const router = useRouter();
  const [state, setState] = useState<any>(null);
  const [gym, setGym] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);

  const [training, setTraining] = useState(75);
  const [energy, setEnergy] = useState(3);
  const [sleep, setSleep] = useState(3);
  const [stress, setStress] = useState(3);
  const [nutrition, setNutrition] = useState(3);
  const [soreArea, setSoreArea] = useState("");
  const [soreSev, setSoreSev] = useState(0);
  const [win, setWin] = useState("");
  const [barrier, setBarrier] = useState("");
  const [help, setHelp] = useState(false);
  const [helpMsg, setHelpMsg] = useState("");

  const load = useCallback(async () => {
    setDone(false);
    setState(await api.get("/member/checkin/current"));
    try { setGym((await api.get("/member/gym")).gym); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!state) return <Loading testID="checkin-loading" />;

  const existing = state.existing;

  const submit = async () => {
    setSubmitting(true);
    try {
      await api.post("/member/checkin", {
        week: state.week, training_pct: training, energy, sleep, stress, nutrition,
        soreness: { area: soreArea || null, severity: soreSev },
        weekly_win: win, main_barrier: barrier, help_requested: help, help_message: help ? helpMsg : null,
      });
      setDone(true);
      await load();
    } catch {} finally {
      setSubmitting(false);
    }
  };

  // Already submitted -> summary view
  if (existing && !done) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="checkin-screen">
        <Header title="Weekly check-in" subtitle={`Week ${state.week}`} />
        <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, gap: space.md }}>
          <Card testID="checkin-completed" style={{ borderColor: colors.success }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <Ionicons name="checkmark-circle" size={26} color={colors.success} />
              <AppText variant="h3">Check-in submitted</AppText>
            </View>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: space.md }}>
              {(existing.flags || []).length === 0 ? <Tag label="All clear" severity="low" /> : existing.flags.map((f: any, i: number) => <Tag key={i} label={f.label} severity={f.severity} />)}
            </View>
          </Card>
          <Card>
            <AppText variant="label">Your week</AppText>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: space.lg, marginTop: space.sm }}>
              {[["Training", `${existing.training_pct}%`], ["Energy", `${existing.energy}/5`], ["Sleep", `${existing.sleep}/5`], ["Stress", `${existing.stress}/5`], ["Nutrition", `${existing.nutrition}/5`]].map(([l, v]) => (
                <View key={l}><AppText variant="h3" style={{ color: colors.brand }}>{v}</AppText><AppText variant="label">{l}</AppText></View>
              ))}
            </View>
          </Card>
          {existing.coach_reply ? (
            <Card testID="checkin-coach-reply">
              <AppText variant="label">Coach reply</AppText>
              <AppText variant="body" style={{ color: colors.onSurface, marginTop: 6 }}>{existing.coach_reply}</AppText>
              {existing.action_item ? (
                <View style={{ flexDirection: "row", gap: 8, marginTop: space.sm }}>
                  <Feather name="target" size={14} color={colors.brand} />
                  <AppText variant="small" style={{ color: colors.brand, flex: 1 }}>{existing.action_item}</AppText>
                </View>
              ) : null}
            </Card>
          ) : (
            <Card><AppText variant="body">Your coach will respond soon. You'll see their reply and action item here.</AppText></Card>
          )}

          {/* A check-in is not a conversation. If something needs saying now -
              a flare-up, a missed week - WhatsApp is the direct line. */}
          <Card
            testID="checkin-whatsapp"
            style={{ marginTop: space.md, borderColor: WHATSAPP_GREEN + "55" }}
            onPress={() => {
              if (!gym?.whatsapp) return;
              const msg = `Hi coach, about my week ${state.week} check-in - `;
              Linking.openURL(`https://wa.me/${gym.whatsapp}?text=${encodeURIComponent(msg)}`).catch(() => {});
            }}
          >
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 42, height: 42, borderRadius: radius.md, backgroundColor: WHATSAPP_GREEN + "22", alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="logo-whatsapp" size={21} color={WHATSAPP_GREEN} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>Chat with your coach</AppText>
                <AppText variant="small" style={{ marginTop: 2, color: colors.subtle }}>
                  {gym?.whatsapp ? "Message them on WhatsApp - quicker than waiting" : "WhatsApp isn't set up yet"}
                </AppText>
              </View>
              <Feather name="chevron-right" size={18} color={WHATSAPP_GREEN} />
            </View>
          </Card>
        </KeyboardAwareScrollView>
      </View>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="checkin-screen">
      <Header title="Weekly check-in" subtitle={`Week ${state.week} · under a minute`} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, paddingBottom: 120, gap: space.md }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        <Card>
          <AppText variant="label" style={{ marginBottom: space.sm }}>Training completion</AppText>
          <View style={{ flexDirection: "row", gap: 8 }}>
            {PCTS.map((p) => (
              <Pressable key={p} testID={`checkin-training-${p}`} onPress={() => setTraining(p)} style={[styles.pct, training === p && { backgroundColor: colors.brand, borderColor: colors.brand }]}>
                <AppText style={{ color: training === p ? colors.onBrand : colors.muted, fontFamily: font.displaySemi }}>{p}%</AppText>
              </Pressable>
            ))}
          </View>
        </Card>

        <Card>
          {[["Energy", energy, setEnergy, "checkin-energy"], ["Sleep", sleep, setSleep, "checkin-sleep"], ["Stress", stress, setStress, "checkin-stress"], ["Nutrition", nutrition, setNutrition, "checkin-nutrition"]].map(([label, val, setter, tid]: any) => (
            <View key={label} style={{ marginBottom: space.md }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>{label} (1–5)</AppText>
              <Rating value={val} onChange={setter} testID={tid} />
            </View>
          ))}
        </Card>

        <Card>
          <AppText variant="label" style={{ marginBottom: 6 }}>Soreness / pain</AppText>
          <Field placeholder="Area (e.g. Left shoulder) — leave blank if none" value={soreArea} onChangeText={setSoreArea} testID="checkin-sore-area" style={{ marginBottom: space.sm }} />
          <AppText variant="small" style={{ marginBottom: 6 }}>Severity</AppText>
          <View style={{ flexDirection: "row", gap: 8 }}>
            {[0, 1, 2, 3, 4].map((n) => (
              <Pressable key={n} testID={`checkin-sore-${n}`} onPress={() => setSoreSev(n)} style={[styles.sev, soreSev === n && { backgroundColor: n >= 3 ? colors.error : colors.brand, borderColor: n >= 3 ? colors.error : colors.brand }]}>
                <AppText style={{ color: soreSev === n ? "#fff" : colors.muted, fontFamily: font.displayMed, fontSize: 13 }}>{n}</AppText>
              </Pressable>
            ))}
          </View>
        </Card>

        <Field label="Weekly win" placeholder="What went well?" value={win} onChangeText={setWin} testID="checkin-win" multiline />
        <Field label="Main barrier" placeholder="What got in the way?" value={barrier} onChangeText={setBarrier} testID="checkin-barrier" multiline />

        <Card testID="checkin-help-card" style={help ? { borderColor: colors.brand } : undefined}>
          <Pressable onPress={() => setHelp((v) => !v)} testID="checkin-help-toggle" style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
            <View style={{ flex: 1 }}>
              <AppText variant="h3" style={{ fontSize: 16 }}>Request help from coach</AppText>
              <AppText variant="small">Prioritises your coach's response.</AppText>
            </View>
            <View style={[styles.switch, help && { backgroundColor: colors.brand }]}>
              <View style={[styles.knob, help && { transform: [{ translateX: 18 }] }]} />
            </View>
          </Pressable>
          {help ? <Field placeholder="What do you need help with?" value={helpMsg} onChangeText={setHelpMsg} testID="checkin-help-message" multiline style={{ marginTop: space.md, marginBottom: 0 }} /> : null}
        </Card>
      </KeyboardAwareScrollView>

      <KeyboardStickyView>
        <View style={styles.footer}>
          <Button title="Submit Check-in" icon="send" onPress={submit} loading={submitting} testID="checkin-submit" />
        </View>
      </KeyboardStickyView>
    </View>
  );
}

const styles = StyleSheet.create({
  pct: { flex: 1, height: 42, borderRadius: radius.md, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center" },
  sev: { width: 46, height: 42, borderRadius: radius.md, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center" },
  switch: { width: 44, height: 26, borderRadius: 13, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.borderStrong, justifyContent: "center", paddingHorizontal: 3 },
  knob: { width: 18, height: 18, borderRadius: 9, backgroundColor: colors.onSurface },
  footer: { padding: space.lg, paddingBottom: 34, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface },
});

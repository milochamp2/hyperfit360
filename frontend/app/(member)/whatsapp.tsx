import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, Field } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const WHATSAPP_GREEN = "#25D366";

/** What each approved template is actually for, in members' terms. */
const WHAT_WE_SEND: Record<string, string> = {
  session_reminder: "A reminder before a session you're booked into.",
  coach_checkin: "A nudge from your coach if you've drifted off your program.",
  report_ready: "A link when your Week 1 to Week 12 report is ready.",
};

export default function WhatsAppScreen() {
  const router = useRouter();
  const [status, setStatus] = useState<any>(null);
  const [number, setNumber] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const s = await api.get("/member/whatsapp/status");
      setStatus(s);
      if (s.number) setNumber(s.number);
    } catch {
      setStatus(null);
    }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const optIn = async () => {
    setBusy(true); setError(null);
    try {
      await api.post("/member/whatsapp/opt-in", number ? { number } : {});
      await load();
    } catch (e: any) {
      setError(e?.message || "Couldn't turn Coach Communications on.");
    } finally { setBusy(false); }
  };

  const optOut = async () => {
    setBusy(true); setError(null);
    try {
      await api.post("/member/whatsapp/opt-out");
      await load();
    } catch (e: any) {
      setError(e?.message || "Couldn't turn Coach Communications off.");
    } finally { setBusy(false); }
  };

  if (!status) return <Loading testID="whatsapp-loading" />;
  const on = !!status.opted_in;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="whatsapp-screen">
      <Header title="Coach Communications" subtitle="Sent to you on WhatsApp" onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.brand}
          onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}
      >
        <Card style={{ alignItems: "center", paddingVertical: space.xl, borderColor: WHATSAPP_GREEN + "55" }}>
          <View style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: WHATSAPP_GREEN + "22", alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="logo-whatsapp" size={34} color={WHATSAPP_GREEN} />
          </View>
          <AppText variant="h3" style={{ marginTop: space.md }}>
            {on ? "Coach Communications are on" : "Get coach updates on WhatsApp"}
          </AppText>
          <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
            {on
              ? `We'll message you on ${status.number}. You can turn this off any time.`
              : "Session reminders, coach check-ins and your progress report, sent to WhatsApp instead of buried in email."}
          </AppText>
        </Card>

        {/* Being explicit about what they're agreeing to receive. */}
        <AppText variant="label">What we'd send</AppText>
        <Card>
          {(status.templates || []).map((t: string, i: number) => (
            <View key={t} style={{ flexDirection: "row", gap: 10, marginTop: i ? space.sm : 0 }}>
              <Ionicons name="checkmark-circle-outline" size={17} color={WHATSAPP_GREEN} style={{ marginTop: 2 }} />
              <AppText variant="small" style={{ flex: 1, color: colors.muted, lineHeight: 19 }}>
                {WHAT_WE_SEND[t] || t}
              </AppText>
            </View>
          ))}
          <AppText variant="small" style={{ marginTop: space.md, color: colors.faint, lineHeight: 18 }}>
            Never marketing, and never more than these. Standard WhatsApp rates from your carrier may apply.
          </AppText>
        </Card>

        {status.configured === false ? (
          <Card testID="whatsapp-unconfigured">
            <AppText variant="small" style={{ color: colors.warning }}>
              Coach Communications aren't set up on this server yet. Let the team know and we'll switch it on.
            </AppText>
          </Card>
        ) : on ? (
          <Pressable
            testID="whatsapp-opt-out"
            onPress={optOut}
            disabled={busy}
            style={{ alignItems: "center", padding: space.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, opacity: busy ? 0.5 : 1 }}
          >
            <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <Feather name="bell-off" size={15} color={colors.faint} />
              <AppText style={{ fontFamily: font.displaySemi, fontSize: 14, color: colors.faint }}>
                Turn off Coach Communications
              </AppText>
            </View>
          </Pressable>
        ) : (
          <>
            <Field
              label="Mobile number"
              value={number}
              onChangeText={setNumber}
              placeholder="0421 327 425"
              keyboardType="phone-pad"
              testID="whatsapp-number"
            />
            <Button title="Turn on Coach Communications" icon="check" onPress={optIn}
              loading={busy} testID="whatsapp-opt-in" />
          </>
        )}

        {error ? (
          <AppText testID="whatsapp-error" variant="small" style={{ color: colors.error, textAlign: "center" }}>
            {error}
          </AppText>
        ) : null}
      </ScrollView>
    </View>
  );
}

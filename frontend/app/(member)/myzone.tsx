import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Linking, Platform, Image } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const MYZONE_RED = "#E11D2A";
const MYZONE_LOGO = require("@/assets/images/myzone.png");

/** MyZone reports a whole session; these are the four numbers the app tracks. */
function SessionCard({ s }: any) {
  const stat = (label: string, value: any, unit?: string) => (
    <View style={{ flex: 1 }}>
      <AppText style={{ fontFamily: font.displaySemi, fontSize: 17, color: colors.onSurface }}>
        {value ?? "—"}<AppText style={{ fontSize: 11, color: colors.faint }}>{unit ? ` ${unit}` : ""}</AppText>
      </AppText>
      <AppText style={{ fontFamily: font.displaySemi, fontSize: 9, letterSpacing: 1, color: colors.faint, marginTop: 1 }}>
        {label}
      </AppText>
    </View>
  );
  return (
    <Card testID={`mz-session-${s.id}`}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
        <View style={{ width: 34, height: 34, borderRadius: radius.sm, backgroundColor: MYZONE_RED + "22", alignItems: "center", justifyContent: "center" }}>
          <Ionicons name="heart-outline" size={17} color={MYZONE_RED} />
        </View>
        <View style={{ flex: 1 }}>
          <AppText variant="small" style={{ color: colors.subtle }}>
            {s.title || (s.date ? String(s.date).slice(0, 10) : "Recent session")}
          </AppText>
          {s.title && s.date ? (
            <AppText variant="small" style={{ color: colors.faint, fontSize: 11 }}>
              {String(s.date).slice(0, 10)}
            </AppText>
          ) : null}
        </View>
      </View>
      <View style={{ flexDirection: "row", gap: 10, marginTop: space.md }}>
        {stat("MEPS", s.meps)}
        {stat("EFFORT", s.effort, "%")}
        {stat("TIME", s.duration_min, "min")}
        {stat("KCAL", s.calories)}
      </View>
      {(s.avg_hr || s.peak_hr) ? (
        <View style={{ flexDirection: "row", gap: 10, marginTop: space.sm }}>
          {stat("AVG HR", s.avg_hr, "bpm")}
          {stat("PEAK HR", s.peak_hr, "bpm")}
          <View style={{ flex: 2 }} />
        </View>
      ) : null}
    </Card>
  );
}

export default function MyZone() {
  const router = useRouter();
  const [status, setStatus] = useState<any>(null);
  const [data, setData] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [confirmOff, setConfirmOff] = useState(false);

  // `force` skips the server-side cache. Opening the screen should be cheap;
  // deliberately pulling to refresh is the one time going to MyZone is right.
  const load = useCallback(async (force = false) => {
    try {
      const s = await api.get("/member/myzone/status");
      setStatus(s);
      if (s.connected) {
        try {
          setData(await api.get(`/member/myzone/sessions${force ? "?refresh=true" : ""}`));
          setError(null);
        } catch (e: any) { setError(e?.message || "Couldn't load your MyZone sessions."); }
      }
    } catch { setStatus(null); }
  }, []);
  useFocusEffect(useCallback(() => { load(); setConfirmOff(false); }, [load]));

  const connect = async () => {
    setBusy(true); setError(null);
    try {
      const { url } = await api.get("/member/myzone/authorize");
      await Linking.openURL(url);
    } catch (e: any) {
      setError(e?.message || "Couldn't start the MyZone connection.");
    } finally { setBusy(false); }
  };

  // Two taps: disconnecting throws away the link, and a mis-tap should not.
  const disconnect = async () => {
    if (!confirmOff) { setConfirmOff(true); return; }
    setBusy(true); setError(null);
    try {
      await api.del("/member/myzone");
      setData(null);
      await load();
    } catch (e: any) {
      setError(e?.message || "Couldn't disconnect MyZone.");
    } finally { setBusy(false); setConfirmOff(false); }
  };

  if (!status) return <Loading testID="myzone-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="myzone-screen">
      <Header title="MyZone" subtitle="Belt data in HYPERFIT360" onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.brand}
          onRefresh={async () => { setRefreshing(true); await load(true); setRefreshing(false); }} />}
      >
        {!status.connected ? (
          <>
            <Card style={{ alignItems: "center", paddingVertical: space.xl, borderColor: MYZONE_RED + "55" }}>
              <View style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: "#000", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
                <Image source={MYZONE_LOGO} style={{ width: 48, height: 48 }} resizeMode="contain" />
              </View>
              <AppText variant="h3" style={{ marginTop: space.md }}>Connect MyZone</AppText>
              <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
                Link your MyZone account and your belt data flows straight in — MEPs, effort,
                time and calories, on every session. No more typing them in.
              </AppText>
            </Card>

            {status.configured !== false && status.open === false ? (
              <Card testID="myzone-closed">
                <AppText variant="body" style={{ color: colors.onSurface }}>
                  {status.closed_note || "Your coach is still setting this up with MyZone."}
                </AppText>
                <AppText variant="small" style={{ color: colors.subtle, marginTop: 6 }}>
                  Nothing to do for now — it&apos;ll show up here when it&apos;s ready.
                </AppText>
              </Card>
            ) : status.configured === false ? (
              <Card testID="myzone-unconfigured">
                <AppText variant="small" style={{ color: colors.warning }}>
                  MyZone isn't set up on this server yet. Let the team know and we'll switch it on.
                </AppText>
              </Card>
            ) : (
              <Button title="Connect MyZone" icon="link" onPress={connect} loading={busy} testID="myzone-connect" />
            )}

            <AppText variant="small" style={{ color: colors.faint, lineHeight: 18 }}>
              We only read your sessions — nothing is ever written back to MyZone, and you can
              disconnect at any time.
            </AppText>
          </>
        ) : (
          <>
            <Card testID="myzone-account">
              <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                <View style={{ width: 44, height: 44, borderRadius: radius.sm, backgroundColor: "#000", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
                  <Image source={MYZONE_LOGO} style={{ width: 34, height: 34 }} resizeMode="contain" />
                </View>
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{status.account_name || "MyZone"}</AppText>
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                    {data?.last_sync ? `Synced ${String(data.last_sync).slice(11, 16)}` : "Connected"}
                  </AppText>
                </View>
                <Ionicons name="checkmark-circle" size={20} color={colors.success} />
              </View>
            </Card>

            {error ? (
              <Card testID="myzone-error">
                <AppText variant="small" style={{ color: colors.warning }}>{error}</AppText>
              </Card>
            ) : null}

            {data?.sessions?.length ? (
              <>
                <AppText variant="label">Recent sessions</AppText>
                {data.sessions.map((s: any) => <SessionCard key={s.id} s={s} />)}
              </>
            ) : !error ? (
              <EmptyState testID="myzone-empty" icon="heart" title="No sessions yet"
                subtitle="Wear your belt for a session and pull down to refresh." />
            ) : null}

            <Pressable
              testID="myzone-disconnect"
              onPress={disconnect}
              disabled={busy}
              style={{ marginTop: space.md, alignItems: "center", padding: space.md, borderRadius: radius.md, borderWidth: 1, borderColor: confirmOff ? colors.error : colors.border, opacity: busy ? 0.5 : 1 }}
            >
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <Feather name={confirmOff ? "alert-triangle" : "log-out"} size={15} color={confirmOff ? colors.error : colors.faint} />
                <AppText style={{ fontFamily: font.displaySemi, fontSize: 14, color: confirmOff ? colors.error : colors.faint }}>
                  {confirmOff ? "Tap again to disconnect" : "Disconnect MyZone"}
                </AppText>
              </View>
            </Pressable>
          </>
        )}
      </ScrollView>
    </View>
  );
}

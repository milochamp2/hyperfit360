import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Linking, Platform, Pressable, Image } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

// Strava's own orange. Their API agreement requires their colour and wording
// on the connect button and an attribution wherever their data is shown.
const STRAVA_ORANGE = "#FC4C02";

// Strava's own artwork, unaltered, from their brand pack. Their API agreement
// asks for their button and their attribution rather than ones we draw.
const STRAVA_CONNECT_BTN = require("@/assets/images/strava-connect.png");
const STRAVA_POWERED = require("@/assets/images/strava-powered.png");
const STRAVA_MARK = require("@/assets/images/strava-mark.png");

const when = (iso?: string) => {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
};

/** Strava's sport types run together ("WeightTraining"); split them for reading. */
const sportName = (type?: string) => (type || "").replace(/([a-z])([A-Z])/g, "$1 $2");

/**
 * Connect a member's own Strava account.
 *
 * Runs they already record on Strava fill in the timed pods here - the Youth
 * Program's runs and the race simulation - rather than being typed in twice.
 */
export default function Strava() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [runs, setRuns] = useState<any[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/strava/status");
      setData(d);
      if (d.connected) {
        // Every activity, not just runs: most members' Strava is walks and gym
        // sessions, and a runs-only list looked like nothing had synced.
        try {
          const r = await api.get("/member/strava/runs");
          setRuns(r.activities || r.runs || []);
          setError(null);
        } catch (e: any) {
          setRuns([]);
          setError(e?.message || "Couldn't load your Strava activities. Pull down to try again.");
        }
      } else {
        setRuns(null);
      }
    } catch { setData({ configured: false, connected: false }); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="strava-loading" />;

  const connect = async () => {
    setBusy(true); setError(null);
    try {
      const { url } = await api.get("/member/strava/authorize");
      if (Platform.OS === "web") window.location.href = url;
      else await Linking.openURL(url);
    } catch (e: any) { setError(e?.message || "Couldn't start the connection."); }
    finally { setBusy(false); }
  };

  const disconnect = async () => {
    setBusy(true); setError(null);
    try { await api.del("/member/strava"); await load(); }
    catch (e: any) { setError(e?.message || "Couldn't disconnect."); }
    finally { setBusy(false); }
  };

  const brand = data.brand || {};

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="strava-screen">
      <Header title="Strava" subtitle="Let your runs fill themselves in" onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={false} onRefresh={load} tintColor={colors.brand} />}
      >
        {data.configured && data.open === false ? (
          <Card testID="strava-closed">
            <AppText variant="body" style={{ color: colors.onSurface }}>
              {data.closed_note || "Your coach is still setting this up with Strava."}
            </AppText>
            <AppText variant="small" style={{ color: colors.subtle, marginTop: 6 }}>
              Nothing to do for now — it&apos;ll show up here when it&apos;s ready.
            </AppText>
          </Card>
        ) : !data.configured ? (
          <Card>
            <AppText variant="body" style={{ color: colors.subtle }}>
              Strava isn&apos;t switched on for the club yet. Your coach will let you know
              when it is.
            </AppText>
          </Card>
        ) : !data.connected ? (
          <>
            <Card style={{ alignItems: "center", paddingVertical: space.xl }}>
              <Image source={STRAVA_MARK} style={{ width: 150, height: 51 }} resizeMode="contain" />
              <AppText variant="h3" style={{ marginTop: space.md, textAlign: "center" }}>
                Connect your Strava
              </AppText>
              <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
                The runs in your program are logged as time and distance. Connect Strava and
                they fill in from the run you already recorded, instead of typing it twice.
              </AppText>
            </Card>

            {/* Their button, their artwork. Not one of ours tinted orange. */}
            <Pressable onPress={connect} disabled={busy} testID="strava-connect"
              style={({ pressed }: any) => [{ alignSelf: "center", opacity: pressed || busy ? 0.75 : 1 }]}>
              <Image source={STRAVA_CONNECT_BTN} style={{ width: 237, height: 48 }} resizeMode="contain" />
            </Pressable>

            <AppText variant="small" style={{ color: colors.faint, textAlign: "center" }}>
              We only ever read your activities, never post to Strava, and you can
              disconnect here at any time.
            </AppText>
          </>
        ) : (
          <>
            <Card>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                <View style={{ width: 40, height: 40, borderRadius: radius.sm, backgroundColor: STRAVA_ORANGE + "22",
                               alignItems: "center", justifyContent: "center" }}>
                  <Ionicons name="checkmark-circle" size={22} color={STRAVA_ORANGE} />
                </View>
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 15 }}>Connected</AppText>
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                    {data.athlete_name || "Your Strava account"}
                  </AppText>
                </View>
              </View>
              <Button title="Disconnect" variant="ghost" small loading={busy}
                onPress={disconnect} testID="strava-disconnect" style={{ marginTop: space.md }} />
            </Card>

            <AppText variant="label">Recent activities</AppText>
            {runs === null ? <Loading testID="strava-runs-loading" /> : null}
            {runs && !runs.length && !error ? (
              <EmptyState icon="activity" title="No activities in the last 30 days"
                subtitle="Record an activity on Strava and it will show up here. Runs also fill in the timed runs in your program."
                testID="strava-empty" />
            ) : null}
            {(runs || []).map((r) => (
              <Card key={r.id} testID={`strava-run-${r.id}`}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <View style={{ flex: 1 }}>
                    <AppText variant="body" style={{ color: colors.onSurface }} numberOfLines={1}>{r.name}</AppText>
                    <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                      {when(r.start)}{r.type ? ` · ${sportName(r.type)}` : ""}
                    </AppText>
                  </View>
                  <View style={{ alignItems: "flex-end" }}>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 15, color: colors.onSurface }}>
                      {r.distance_km ? `${r.distance_km} km` : "—"}
                    </AppText>
                    <AppText variant="small" style={{ color: colors.faint }}>
                      {r.minutes ? `${r.minutes} min` : ""}
                    </AppText>
                  </View>
                </View>
              </Card>
            ))}

            {/* Required by Strava's API agreement wherever their data appears. */}
            <Image source={STRAVA_POWERED} accessibilityLabel={brand.powered_by || "Powered by Strava"}
              style={{ width: 146, height: 15, alignSelf: "center", marginTop: space.sm, opacity: 0.8 }}
              resizeMode="contain" />
          </>
        )}

        {error ? <AppText variant="small" style={{ color: colors.error }} testID="strava-error">{error}</AppText> : null}
      </ScrollView>
    </View>
  );
}

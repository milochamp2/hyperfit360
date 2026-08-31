import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Linking, Platform, Image } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const STRAVA_ORANGE = "#FC4C02";
const STRAVA_LOGO = require("@/assets/images/strava.png");

/** Strava sport_type is a long enum (Run, TrailRun, VirtualRide, …) — match on a prefix. */
function sportIcon(type: string = ""): any {
  const t = type.toLowerCase();
  if (t.includes("ride") || t.includes("bike")) return "bicycle-outline";
  if (t.includes("run")) return "walk-outline";
  if (t.includes("swim")) return "water-outline";
  if (t.includes("walk") || t.includes("hike")) return "footsteps-outline";
  if (t.includes("weight") || t.includes("workout")) return "barbell-outline";
  return "fitness-outline";
}

function km(metres?: number | null) {
  if (!metres) return null;
  return `${(metres / 1000).toFixed(metres < 10000 ? 2 : 1)} km`;
}

function duration(sec?: number | null) {
  if (!sec) return null;
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = Math.round(sec % 60);
  return h > 0 ? `${h}h ${String(m).padStart(2, "0")}m` : `${m}:${String(s).padStart(2, "0")}`;
}

/** Pace only means something on foot; on a bike the useful number is speed. */
function pace(metres?: number | null, sec?: number | null, type: string = "") {
  if (!metres || !sec || metres < 100) return null;
  const t = type.toLowerCase();
  if (t.includes("ride") || t.includes("bike")) {
    return `${(metres / 1000 / (sec / 3600)).toFixed(1)} km/h`;
  }
  const secPerKm = sec / (metres / 1000);
  return `${Math.floor(secPerKm / 60)}:${String(Math.round(secPerKm % 60)).padStart(2, "0")} /km`;
}

function when(iso?: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return "";
  return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
}

function ActivityCard({ a }: any) {
  const stats = [
    km(a.distance_m),
    duration(a.moving_time_sec),
    pace(a.distance_m, a.moving_time_sec, a.type),
    a.elevation_m ? `${Math.round(a.elevation_m)} m elev` : null,
    a.avg_hr ? `${Math.round(a.avg_hr)} bpm avg` : null,
    a.calories ? `${Math.round(a.calories)} kcal` : null,
  ].filter(Boolean);

  return (
    <Card testID={`strava-activity-${a.id}`}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
        <View style={{ width: 42, height: 42, borderRadius: radius.sm, backgroundColor: STRAVA_ORANGE + "22", alignItems: "center", justifyContent: "center" }}>
          <Ionicons name={sportIcon(a.type)} size={21} color={STRAVA_ORANGE} />
        </View>
        <View style={{ flex: 1 }}>
          <AppText variant="h3" style={{ fontSize: 15 }} numberOfLines={1}>{a.name || a.type}</AppText>
          <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
            {[a.type, when(a.start_date)].filter(Boolean).join(" · ")}
          </AppText>
        </View>
      </View>
      {stats.length ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: space.sm }}>
          {stats.map((s) => (
            <View key={s as string} style={{ backgroundColor: colors.panel2, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 9, paddingVertical: 3 }}>
              <AppText style={{ fontFamily: font.displayMed, fontSize: 12, color: colors.subtle }}>{s}</AppText>
            </View>
          ))}
        </View>
      ) : null}
    </Card>
  );
}

export default function Strava() {
  const router = useRouter();
  const [status, setStatus] = useState<any>(null);
  const [feed, setFeed] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [confirmOff, setConfirmOff] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    let s: any = null;
    try {
      s = await api.get("/member/strava/status");
      setStatus(s);
    } catch {
      setStatus({ connected: false });
      return;
    }
    if (!s?.connected) return;
    // Strava can be down or the grant revoked from their side; show why rather than an
    // empty list that looks like "you haven't trained".
    try {
      setFeed(await api.get("/member/strava/activities"));
    } catch (e: any) {
      setError(e?.message || "Couldn't load your Strava activities.");
    }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const connect = async () => {
    setBusy(true);
    try {
      const { url } = await api.get("/member/strava/authorize");
      if (Platform.OS === "web") window.location.href = url;
      else await Linking.openURL(url);
    } catch (e: any) {
      setError(e?.message || "Strava isn't available right now.");
    } finally { setBusy(false); }
  };

  const disconnect = async () => {
    // Two-tap confirm instead of Alert.alert — Alert is a no-op on web.
    if (!confirmOff) { setConfirmOff(true); return; }
    setBusy(true);
    try {
      await api.del("/member/strava");
      setFeed(null);
      setConfirmOff(false);
      await load();
    } catch (e: any) {
      setError(e?.message || "Couldn't disconnect right now.");
    } finally { setBusy(false); }
  };

  if (!status) return <Loading testID="strava-loading" />;

  const activities = feed?.activities || [];

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="strava-screen">
      <Header
        title="Strava"
        subtitle={status.connected ? status.athlete_name : "Sync your runs and rides"}
        onBack={() => router.back()}
      />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {!status.connected ? (
          <>
            <Card style={{ alignItems: "center", paddingVertical: space.xl, borderColor: STRAVA_ORANGE + "55" }}>
              <View style={{ width: 64, height: 64, borderRadius: radius.md, overflow: "hidden" }}>
                <Image source={STRAVA_LOGO} style={{ width: 64, height: 64 }} resizeMode="cover" />
              </View>
              <AppText variant="h3" style={{ marginTop: space.md }}>Connect Strava</AppText>
              <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
                Bring your runs, rides and walks into HYPERFIT360 alongside your gym training.
                We only ever read your activities — nothing is posted to Strava.
              </AppText>
            </Card>
            {status.configured === false ? (
              <Card testID="strava-unconfigured">
                <AppText variant="small" style={{ color: colors.warning }}>
                  Strava isn't set up on this server yet. Let the team know and we'll switch it on.
                </AppText>
              </Card>
            ) : (
              <Button title="Connect Strava" icon="link" onPress={connect} loading={busy} testID="strava-connect" />
            )}
          </>
        ) : (
          <>
            <Card testID="strava-account">
              <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                <View style={{ width: 44, height: 44, borderRadius: radius.sm, overflow: "hidden" }}>
                  <Image source={STRAVA_LOGO} style={{ width: 44, height: 44 }} resizeMode="cover" />
                </View>
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{status.athlete_name}</AppText>
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                    {feed?.last_sync ? `Last synced ${when(feed.last_sync)}` : "Connected"}
                  </AppText>
                </View>
                <View style={{ backgroundColor: STRAVA_ORANGE + "22", borderRadius: radius.pill, paddingHorizontal: 12, paddingVertical: 6 }}>
                  <AppText style={{ fontFamily: font.displaySemi, fontSize: 11, color: STRAVA_ORANGE }}>CONNECTED</AppText>
                </View>
              </View>
            </Card>

            {status.can_read_activities === false ? (
              <Card testID="strava-scope-warning" style={{ borderColor: colors.warning + "55" }}>
                <View style={{ flexDirection: "row", gap: 10 }}>
                  <Ionicons name="alert-circle-outline" size={18} color={colors.warning} />
                  <AppText variant="small" style={{ flex: 1, color: colors.warning }}>
                    Activity access wasn't granted, so there's nothing to show. Disconnect and
                    reconnect, ticking "View data about your activities" on Strava's screen.
                  </AppText>
                </View>
              </Card>
            ) : null}

            {error ? (
              <Card testID="strava-error" style={{ borderColor: colors.error + "55" }}>
                <AppText variant="small" style={{ color: colors.error }}>{error}</AppText>
              </Card>
            ) : null}

            {activities.length ? (
              <>
                <AppText variant="label">Recent activities</AppText>
                {activities.map((a: any) => <ActivityCard key={a.id} a={a} />)}
              </>
            ) : !error && status.can_read_activities !== false ? (
              <EmptyState
                testID="strava-empty" icon="activity" title="No activities yet"
                subtitle="Record a run or ride on Strava and pull down to refresh."
              />
            ) : null}

            <Pressable
              testID="strava-disconnect"
              onPress={disconnect}
              disabled={busy}
              style={{ marginTop: space.md, alignItems: "center", padding: space.md, borderRadius: radius.md, borderWidth: 1, borderColor: confirmOff ? colors.error : colors.border, opacity: busy ? 0.5 : 1 }}
            >
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <Feather name={confirmOff ? "alert-triangle" : "log-out"} size={15} color={confirmOff ? colors.error : colors.faint} />
                <AppText style={{ fontFamily: font.displaySemi, fontSize: 14, color: confirmOff ? colors.error : colors.faint }}>
                  {confirmOff ? "Tap again to disconnect" : "Disconnect Strava"}
                </AppText>
              </View>
            </Pressable>
            <AppText testID="strava-attribution" variant="small"
              style={{ textAlign: "center", marginTop: space.md, color: colors.faint }}>
              Powered by Strava
            </AppText>
          </>
        )}
      </ScrollView>
    </View>
  );
}

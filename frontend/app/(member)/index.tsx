import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Card, Button, Ring, Loading, Logo, Avatar, ProgressBar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function greeting() {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}
const DATE_FMT = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });

function GlanceCard({ label, value, sub, accent }: any) {
  return (
    <Card style={{ flex: 1, padding: space.md }}>
      <AppText variant="label" style={{ fontSize: 10 }}>{label}</AppText>
      <AppText style={{ fontFamily: font.display, fontSize: 28, color: accent || colors.onSurface, marginTop: 4 }}>{value}</AppText>
      <AppText variant="small" style={{ fontSize: 10 }}>{sub}</AppText>
    </Card>
  );
}

function QuickAction({ icon, label, onPress, testID }: any) {
  return (
    <Pressable onPress={onPress} testID={testID} style={{ flex: 1 }}>
      {({ pressed }) => (
        <Card style={[{ alignItems: "center", paddingVertical: space.lg, gap: 8 }, pressed ? { opacity: 0.85 } : null]}>
          <View style={{ width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name={icon} size={20} color={colors.brand} />
          </View>
          <AppText variant="small" style={{ color: colors.onSurface }}>{label}</AppText>
        </Card>
      )}
    </Pressable>
  );
}

export default function Home() {
  const { user } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get("/member/home")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const onRefresh = async () => { setRefreshing(true); await load(); setRefreshing(false); };

  if (!data) return <Loading testID="home-loading" />;
  const first = (user?.name || "there").split(" ")[0];
  const g = data.glance || {};
  const weekPct = data.weekly_target ? Math.round((data.completed_this_week / data.weekly_target) * 100) : 0;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="member-home">
      <ScrollView
        contentContainerStyle={{ padding: space.lg, paddingTop: 56, paddingBottom: 40, gap: space.md }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.brand} />}
      >
        {/* Header */}
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <View style={{ flex: 1 }}>
            <Logo size={22} />
            <AppText variant="h1" style={{ marginTop: 10 }}>{`${greeting()}, ${first}`}</AppText>
            <AppText variant="small">{DATE_FMT}</AppText>
          </View>
          <Pressable onPress={() => router.push("/(member)/profile")} testID="home-avatar" hitSlop={8}>
            <Avatar name={user?.name} size={42} />
          </Pressable>
        </View>

        {/* Today */}
        <Card testID="home-today-card" style={{ borderColor: colors.brand }}>
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}>
            <View style={{ flex: 1 }}>
              <AppText variant="label">Today</AppText>
              <AppText variant="h2" style={{ marginTop: 4 }}>{data.today.title}</AppText>
              <AppText variant="body">{data.program_name} · Week {data.current_week} of {data.total_weeks}</AppText>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: 8 }}>
                <Ionicons name="stopwatch-outline" size={14} color={colors.brand} />
                <AppText variant="small" style={{ color: colors.brand, fontFamily: font.displaySemi }}>{data.interval} interval</AppText>
              </View>
            </View>
            <Ring value={data.completed_this_week} max={data.weekly_target} label={`${weekPct}%`} sublabel="this week" />
          </View>
          <Button
            title={data.today.logged ? "Session Logged ✓" : "Start Session"}
            icon={data.today.logged ? "check" : "play"}
            variant={data.today.logged ? "secondary" : "primary"}
            testID="home-start-session"
            style={{ marginTop: space.md }}
            onPress={() => router.push(`/session/${data.today.session_id}?week=${data.current_week}`)}
          />
        </Card>

        {/* At a glance */}
        <AppText variant="label" style={{ marginTop: space.sm }}>At a glance</AppText>
        <View style={{ flexDirection: "row", gap: space.sm }}>
          <GlanceCard label="Readiness" value={g.readiness ?? "—"} sub={g.readiness_band || "Not logged"} accent={g.readiness != null ? colors.success : colors.faint} />
          <GlanceCard label="Nutrition" value={g.nutrition_pct != null ? `${g.nutrition_pct}%` : "—"} sub={g.nutrition_has_plan ? "of target" : "No plan"} accent={colors.info} />
          <GlanceCard label="Recovery" value={g.recovery_this_week ?? 0} sub="this week" accent={colors.brand} />
        </View>

        {/* Quick actions */}
        <AppText variant="label" style={{ marginTop: space.sm }}>Quick actions</AppText>
        <View style={{ flexDirection: "row", gap: space.sm }}>
          <QuickAction icon="barbell" label="Strength Lab" testID="qa-strength" onPress={() => router.push("/(member)/strength")} />
          <QuickAction icon="nutrition" label="Nutrition" testID="qa-nutrition" onPress={() => router.push("/(member)/nutrition")} />
        </View>
        <View style={{ flexDirection: "row", gap: space.sm }}>
          <QuickAction icon="pulse" label="Recovery" testID="qa-recovery" onPress={() => router.push("/(member)/recovery")} />
          <QuickAction icon="chatbubbles" label="Message Coach" testID="qa-coach" onPress={() => router.push("/(member)/chat")} />
        </View>

        {/* Check-in due / Coach update */}
        {data.checkin.due ? (
          <Card testID="home-checkin-due" style={{ borderColor: colors.brand }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <View style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="chatbox-ellipses" size={20} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3">Weekly check-in due</AppText>
                <AppText variant="small">Takes under a minute. Your coach is watching.</AppText>
              </View>
            </View>
            <Button title="Complete Check-in" onPress={() => router.push("/(member)/checkin")} testID="home-goto-checkin" small style={{ marginTop: space.md }} />
          </Card>
        ) : data.checkin.last_reply ? (
          <Card testID="home-coach-reply">
            <AppText variant="label">Coach update</AppText>
            <AppText variant="body" style={{ color: colors.onSurface, marginTop: 6 }}>{data.checkin.last_reply}</AppText>
            {data.checkin.action_item ? (
              <View style={{ flexDirection: "row", gap: 8, marginTop: space.sm, alignItems: "center" }}>
                <Feather name="target" size={14} color={colors.brand} />
                <AppText variant="small" style={{ color: colors.brand, flex: 1 }}>{data.checkin.action_item}</AppText>
              </View>
            ) : null}
          </Card>
        ) : null}

        {/* Latest progress */}
        {data.latest_progress ? (
          <Card testID="home-latest-progress">
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <View>
                <AppText variant="label">Latest progress</AppText>
                <AppText variant="h3" style={{ marginTop: 4 }}>{data.latest_progress.name}</AppText>
                <AppText variant="body">{data.latest_progress.value}</AppText>
              </View>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 4 }}>
                <Feather name={data.latest_progress.change_pct >= 0 ? "trending-up" : "trending-down"} size={16} color={data.latest_progress.change_pct >= 0 ? colors.success : colors.error} />
                <AppText style={{ fontFamily: font.displaySemi, fontSize: 18, color: data.latest_progress.change_pct >= 0 ? colors.success : colors.error }}>
                  {data.latest_progress.change_pct >= 0 ? "+" : ""}{data.latest_progress.change_pct}%
                </AppText>
              </View>
            </View>
          </Card>
        ) : null}

        {/* Weekly consistency */}
        <Card>
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <AppText variant="label">This week</AppText>
            <AppText variant="small" style={{ color: colors.brand }}>{data.completed_this_week}/{data.weekly_target} sessions</AppText>
          </View>
          <ProgressBar value={weekPct} />
        </Card>

        {/* Explore showcase */}
        <AppText variant="label" style={{ marginTop: space.sm }}>Explore HYPERFIT360</AppText>
        {[
          { icon: "grid", title: "Programs", desc: "Engine, Hybrid, Strength, HYROX & Boxing — pick a class and track it.", accent: colors.brand, route: "/(member)/programs" },
          { icon: "ribbon", title: "12-Week Program", desc: "Coached journey: 6 sessions a week across strength, running & endurance.", accent: "#A78BFA", route: "/(member)/twelve-week" },
          { icon: "people", title: "Community", desc: "One room for members & coaches, plus upcoming events.", accent: "#34D399", route: "/(member)/community" },
          { icon: "pulse", title: "Recovery", desc: "Log recovery boots, plunges & sauna — rounds and time spent.", accent: "#22E4E4", route: "/(member)/recovery" },
          { icon: "nutrition", title: "Nutrition", desc: "Daily targets, meal logging and guided plans.", accent: colors.info, route: "/(member)/nutrition" },
        ].map((s) => (
          <Card key={s.title} testID={`showcase-${s.title.toLowerCase().replace(/\s+/g, "-")}`} onPress={() => router.push(s.route as any)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 44, height: 44, borderRadius: radius.md, backgroundColor: s.accent + "22", alignItems: "center", justifyContent: "center" }}>
                <Ionicons name={s.icon as any} size={22} color={s.accent} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>{s.title}</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>{s.desc}</AppText>
              </View>
              <Feather name="chevron-right" size={18} color={colors.faint} />
            </View>
          </Card>
        ))}
      </ScrollView>
    </View>
  );
}

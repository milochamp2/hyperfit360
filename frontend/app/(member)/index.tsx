import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, ImageBackground } from "react-native";
import { useRouter } from "expo-router";
import { useFocusEffect } from "expo-router";
import { LinearGradient } from "expo-linear-gradient";
import { Feather, Ionicons } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Card, Button, Ring, Stat, Loading, Logo, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Home() {
  const { user } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/home");
      setData(d);
    } catch {}
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const onRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  if (!data) return <Loading testID="home-loading" />;

  const first = (user?.name || "there").split(" ")[0];

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="member-home">
      <ScrollView
        contentContainerStyle={{ paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.brand} />}
      >
        {/* Hero header */}
        <ImageBackground
          source={{ uri: "https://images.unsplash.com/photo-1632077804406-188472f1a810?crop=entropy&cs=srgb&fm=jpg&q=85&w=1080" }}
          style={{ paddingTop: 60 }}
        >
          <LinearGradient colors={["rgba(8,11,13,0.65)", "rgba(8,11,13,0.9)", colors.surface]} style={{ padding: space.xl, paddingBottom: space.xl }}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <Logo size={24} />
              <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.brandDim, paddingHorizontal: 10, paddingVertical: 5, borderRadius: radius.pill }}>
                  <Ionicons name="flame" size={14} color={colors.brand} />
                  <AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{data.streak} wk streak</AppText>
                </View>
                <Pressable onPress={() => router.push("/(member)/profile")} testID="home-avatar" hitSlop={8}>
                  <Avatar name={user?.name} size={38} />
                </Pressable>
              </View>
            </View>
            <AppText variant="h1" style={{ marginTop: space.lg }}>{`Let's go, ${first}.`}</AppText>
            <AppText variant="body">{`${data.program_name} · Week ${data.current_week} of ${data.total_weeks}`}</AppText>
          </LinearGradient>
        </ImageBackground>

        <View style={{ padding: space.lg, gap: space.md, marginTop: -8 }}>
          {/* Today's session */}
          <Card testID="home-today-card">
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}>
              <View style={{ flex: 1 }}>
                <AppText variant="label">Today · {data.today.day}</AppText>
                <AppText variant="h2" style={{ marginTop: 4 }}>{data.today.title}</AppText>
                <AppText variant="body">{data.today.focus} · {data.today.pods} pods</AppText>
              </View>
              <Ring value={data.completed_this_week} max={data.weekly_target} label={`${data.completed_this_week}/${data.weekly_target}`} sublabel="this wk" />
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

          {/* Check-in due */}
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
              <AppText variant="label">Coach reply</AppText>
              <AppText variant="body" style={{ color: colors.onSurface, marginTop: 6 }}>{data.checkin.last_reply}</AppText>
              {data.checkin.action_item ? (
                <View style={{ flexDirection: "row", gap: 8, marginTop: space.sm, alignItems: "center" }}>
                  <Feather name="target" size={14} color={colors.brand} />
                  <AppText variant="small" style={{ color: colors.brand, flex: 1 }}>{data.checkin.action_item}</AppText>
                </View>
              ) : null}
            </Card>
          ) : null}

          {/* Snapshot */}
          <Card>
            <AppText variant="label" style={{ marginBottom: space.md }}>Progress snapshot</AppText>
            <View style={{ flexDirection: "row" }}>
              <Stat label="Squat best" value={data.snapshot.squat_best} unit="kg" accent />
              <Stat label="Total volume" value={`${(data.snapshot.total_volume / 1000).toFixed(1)}k`} unit="kg" />
              <Stat label="Sessions" value={data.snapshot.sessions_logged} />
            </View>
            <Pressable onPress={() => router.push("/(member)/progress")} style={{ flexDirection: "row", alignItems: "center", gap: 4, marginTop: space.md }} testID="home-view-progress">
              <AppText variant="small" style={{ color: colors.brand }}>View full progress</AppText>
              <Feather name="arrow-right" size={13} color={colors.brand} />
            </Pressable>
          </Card>

          {/* Announcements */}
          {data.announcements?.length ? (
            <View>
              <AppText variant="label" style={{ marginBottom: space.sm, marginTop: space.sm }}>From the club</AppText>
              {data.announcements.map((a: any) => (
                <Card key={a.id} style={{ marginBottom: space.sm }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{a.title}</AppText>
                  <AppText variant="body" style={{ marginTop: 2 }}>{a.body}</AppText>
                </Card>
              ))}
            </View>
          ) : null}
        </View>
      </ScrollView>
    </View>
  );
}

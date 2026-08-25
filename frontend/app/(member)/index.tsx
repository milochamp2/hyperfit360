import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Card, Loading, Logo, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function greeting() {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}
const DATE_FMT = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });

export default function Home() {
  const { user } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [coach, setCoach] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const [h, c] = await Promise.all([api.get("/member/home"), api.get("/member/home-coach")]);
      setData(h); setCoach(c);
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const onRefresh = async () => { setRefreshing(true); await load(); setRefreshing(false); };

  if (!data) return <Loading testID="home-loading" />;
  const first = (user?.name || "there").split(" ")[0];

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

        {/* AI coach — 24/7, account-aware */}
        {coach ? (
          <Pressable testID="home-coach" onPress={() => router.push("/(member)/assistant")}>
            <Card style={{ borderColor: colors.brand }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                <View style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                  <Ionicons name="sparkles" size={22} color={colors.brand} />
                  {coach.unread > 0 ? (
                    <View style={{ position: "absolute", top: -3, right: -3, minWidth: 18, height: 18, borderRadius: 9, backgroundColor: colors.error, alignItems: "center", justifyContent: "center", paddingHorizontal: 4 }}>
                      <AppText style={{ color: "#fff", fontSize: 10, fontFamily: font.displaySemi }}>{coach.unread}</AppText>
                    </View>
                  ) : null}
                </View>
                <View style={{ flex: 1 }}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                    <AppText variant="h3" style={{ fontSize: 15 }}>{coach.coach_name}</AppText>
                    <View style={{ flexDirection: "row", alignItems: "center", gap: 3 }}>
                      <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: colors.success }} />
                      <AppText variant="small" style={{ color: colors.success, fontSize: 10 }}>24/7</AppText>
                    </View>
                  </View>
                </View>
              </View>
              <AppText variant="body" style={{ marginTop: space.sm, color: colors.onSurface }}>{coach.message}</AppText>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.md }}>
                <Feather name="message-circle" size={14} color={colors.brand} />
                <AppText variant="small" style={{ color: colors.brand, fontFamily: font.displaySemi }}>Reply to your coach</AppText>
              </View>
            </Card>
          </Pressable>
        ) : null}

        {/* What we provide */}
        <AppText variant="label" style={{ marginTop: space.sm }}>What we provide</AppText>
        {[
          { icon: "grid", title: "Programs & Classes", desc: "Engine, Hybrid, Strength & HYROX — pick a class and track MEPs, effort, duration & calories.", accent: colors.brand, route: "/(member)/programs" },
          { icon: "ribbon", title: "12-Week Program", desc: "Coached journey with 6 sessions a week across strength, running & endurance.", accent: "#A78BFA", route: "/(member)/twelve-week" },
          { icon: "hand-left", title: "Boxing", desc: "Boxing conditioning tracked with MyZone — MEPs, effort, duration & calories.", accent: "#F472B6", route: "/(member)/boxing" },
          { icon: "fitness", title: "Health & Tracking", desc: "Log weight, height & BMI plus daily sleep, water, steps and resting heart rate.", accent: "#F59E0B", route: "/(member)/health-tracking" },
          { icon: "pulse", title: "Recovery", desc: "Track recovery boots, hot & cold plunges and sauna — rounds done and time spent.", accent: "#22E4E4", route: "/(member)/recovery" },
          { icon: "nutrition", title: "Nutrition", desc: "Daily calorie & macro targets, meal logging and guided nutrition plans.", accent: colors.info, route: "/(member)/nutrition" },
          { icon: "people", title: "Community", desc: "One room for members & coaches, plus upcoming club events.", accent: "#34D399", route: "/(member)/community" },
          { icon: "sparkles", title: "AI Coach Check-Ins", desc: "Weekly review, target macros, training focus and friendly follow-ups.", accent: "#60A5FA", route: "/(member)/assistant" },
          { icon: "trophy", title: "Progress Report", desc: "Your Week 1 → Week 12 transformation, ready to view and share.", accent: "#FBBF24", route: "/report" },
        ].map((s) => (
          <Card key={s.title} testID={`showcase-${s.title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "")}`} onPress={() => router.push(s.route as any)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 46, height: 46, borderRadius: radius.md, backgroundColor: s.accent + "22", alignItems: "center", justifyContent: "center" }}>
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

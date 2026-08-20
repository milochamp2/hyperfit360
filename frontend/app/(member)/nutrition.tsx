import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Platform, LayoutAnimation, UIManager } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

export default function Nutrition() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [plan, setPlan] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [open, setOpen] = useState<string | null>("meals");

  const load = useCallback(async () => {
    try {
      const [n, pl] = await Promise.all([api.get("/member/nutrition"), api.get("/member/nutrition-plans")]);
      setData(n); setPlan(pl.active);
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const toggle = async (key: string, done: boolean) => {
    if (Platform.OS !== "web") Haptics.selectionAsync().catch(() => {});
    setData((d: any) => ({
      ...d,
      habits: d.habits.map((h: any) => (h.key === key ? { ...h, done } : h)),
      completed: d.habits.filter((h: any) => (h.key === key ? done : h.done)).length,
    }));
    try { await api.post("/member/nutrition/habit", { habit_key: key, done }); } catch { load(); }
  };

  if (!data) return <Loading testID="nutrition-loading" />;

  const expand = (key: string) => {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    setOpen(open === key ? null : key);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="nutrition-screen">
      <Header title="Nutrition" subtitle="Fuel your training" onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {/* Nutrition plan */}
        {plan ? (
          <Card testID="active-plan" onPress={() => router.push(`/(member)/nutrition-plan?plan=${plan.plan_key}&goal=${plan.goal_key}&cal=${plan.calorie}`)} style={{ borderColor: colors.brand }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 46, height: 46, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="clipboard" size={22} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="label">Your plan · {plan.goal}</AppText>
                <AppText variant="h3" style={{ fontSize: 16 }}>{plan.plan_name}</AppText>
                <AppText variant="small">{plan.calorie.toLocaleString()} kcal · {plan.macros.protein_g}P / {plan.macros.carbs_g}C / {plan.macros.fat_g}F</AppText>
              </View>
              <Feather name="chevron-right" size={20} color={colors.faint} />
            </View>
            <Pressable onPress={() => router.push("/(member)/nutrition-plans")} testID="change-plan" style={{ marginTop: space.sm, alignSelf: "flex-start" }}>
              <AppText variant="small" style={{ color: colors.brand }}>Change plan</AppText>
            </Pressable>
          </Card>
        ) : (
          <Card testID="choose-plan" onPress={() => router.push("/(member)/nutrition-plans")} style={{ borderColor: colors.brand }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 46, height: 46, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="clipboard" size={22} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 16 }}>Choose your nutrition plan</AppText>
                <AppText variant="small">Fat loss, muscle, HYROX or everyday — with a calorie level to suit you</AppText>
              </View>
              <Feather name="chevron-right" size={20} color={colors.faint} />
            </View>
          </Card>
        )}

        {/* Habit tracker */}
        <Card testID="nutrition-habits">
          <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.md }}>
            <View>
              <AppText variant="label">Today&apos;s habits</AppText>
              <AppText variant="h3" style={{ marginTop: 2 }}>{data.completed}/{data.total} done</AppText>
            </View>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.brandDim, paddingHorizontal: 12, paddingVertical: 7, borderRadius: radius.pill }}>
              <Ionicons name="flame" size={15} color={colors.brand} />
              <AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{data.streak} day streak</AppText>
            </View>
          </View>
          {data.habits.map((h: any) => (
            <Pressable key={h.key} testID={`habit-${h.key}`} onPress={() => toggle(h.key, !h.done)} style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 10 }}>
              <View style={{ width: 26, height: 26, borderRadius: 8, borderWidth: 1.5, borderColor: h.done ? colors.brand : colors.borderStrong, backgroundColor: h.done ? colors.brand : "transparent", alignItems: "center", justifyContent: "center" }}>
                {h.done ? <Feather name="check" size={17} color={colors.onBrand} /> : null}
              </View>
              <AppText variant="body" style={{ flex: 1, color: h.done ? colors.onSurface : colors.muted }}>{h.label}</AppText>
            </Pressable>
          ))}
        </Card>

        <AppText variant="label" style={{ marginTop: space.sm }}>Healthy-eating guide</AppText>
        {data.sections.map((s: any) => {
          const isOpen = open === s.key;
          return (
            <Card key={s.key} testID={`nutrition-section-${s.key}`} onPress={() => expand(s.key)}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
                <View style={{ width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                  <Ionicons name={s.icon} size={20} color={colors.brand} />
                </View>
                <AppText variant="h3" style={{ flex: 1, fontSize: 16 }}>{s.title}</AppText>
                <Feather name={isOpen ? "chevron-up" : "chevron-down"} size={18} color={colors.faint} />
              </View>
              {isOpen ? (
                <View style={{ marginTop: space.md, paddingTop: space.md, borderTopWidth: 1, borderTopColor: colors.border, gap: 10 }}>
                  {s.items.map((it: string, i: number) => (
                    <View key={i} style={{ flexDirection: "row", gap: 10 }}>
                      <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: colors.brand, marginTop: 7 }} />
                      <AppText variant="body" style={{ flex: 1 }}>{it}</AppText>
                    </View>
                  ))}
                </View>
              ) : null}
            </Card>
          );
        })}

        <View style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: space.sm, paddingHorizontal: 4 }}>
          <Feather name="info" size={14} color={colors.faint} style={{ marginTop: 2 }} />
          <AppText variant="small" style={{ flex: 1, color: colors.faint }}>{data.disclaimer}</AppText>
        </View>
      </ScrollView>
    </View>
  );
}

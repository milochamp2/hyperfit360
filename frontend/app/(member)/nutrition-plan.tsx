import { useCallback, useState } from "react";
import { View, ScrollView, Platform } from "react-native";
import { useLocalSearchParams, useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function Macro({ label, value, unit, color }: any) {
  return (
    <View style={{ flex: 1, alignItems: "center", paddingVertical: space.md, backgroundColor: colors.panel2, borderRadius: radius.md }}>
      <AppText style={{ fontFamily: font.display, fontSize: 22, color }}>{value}</AppText>
      <AppText variant="small" style={{ fontSize: 10 }}>{unit}</AppText>
      <AppText variant="small" style={{ fontSize: 10, color: colors.faint }}>{label}</AppText>
    </View>
  );
}

function MealSection({ title, icon, items }: any) {
  if (!items?.length) return null;
  return (
    <Card testID={`meal-${title}`}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginBottom: space.sm }}>
        <Ionicons name={icon} size={18} color={colors.brand} />
        <AppText variant="h3" style={{ fontSize: 16 }}>{title}</AppText>
      </View>
      {items.map((m: any, i: number) => (
        <View key={i} style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: 7, borderTopWidth: i ? 1 : 0, borderTopColor: colors.border }}>
          <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{m.name}</AppText>
          <AppText variant="small" style={{ color: colors.brand, marginLeft: 8 }}>{m.kcal} kcal</AppText>
        </View>
      ))}
    </Card>
  );
}

export default function NutritionPlanDetail() {
  const { plan, goal, cal } = useLocalSearchParams<{ plan: string; goal: string; cal: string }>();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState(false);
  const [saving, setSaving] = useState(false);
  const [active, setActive] = useState(false);

  const load = useCallback(async () => {
    setErr(false);
    try {
      const d = await api.get(`/member/nutrition-plan?plan=${plan}&calorie=${cal}`);
      setData(d);
      setActive(d.is_active);
      if (!d.meals) setErr(true);
    } catch { setErr(true); }
  }, [plan, cal]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const select = async () => {
    setSaving(true);
    try {
      await api.post("/member/nutrition-plan/select", { goal_key: goal, plan_key: plan, calorie: Number(cal) });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setActive(true);
    } catch {} finally { setSaving(false); }
  };

  if (!data && !err) return <Loading testID="nutrition-plan-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="nutrition-plan-screen">
      <Header title={data?.plan?.name || "Plan"} subtitle={`${data?.goal || ""} · ${Number(cal).toLocaleString()} kcal`} onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 130 }}>
        {data?.macros ? (
          <Card testID="plan-macros">
            <AppText variant="label" style={{ marginBottom: space.sm }}>Daily targets</AppText>
            <View style={{ flexDirection: "row", gap: 8 }}>
              <Macro label="calories" value={data.macros.calories} unit="kcal" color={colors.onSurface} />
              <Macro label="protein" value={data.macros.protein_g} unit="g" color="#4ADE80" />
              <Macro label="carbs" value={data.macros.carbs_g} unit="g" color="#38BDF8" />
              <Macro label="fat" value={data.macros.fat_g} unit="g" color="#FB923C" />
            </View>
          </Card>
        ) : null}

        {err ? (
          <Card style={{ alignItems: "center", paddingVertical: space.xl }}>
            <Feather name="cloud-off" size={28} color={colors.faint} />
            <AppText variant="h3" style={{ marginTop: space.sm }}>Couldn&apos;t build the meals</AppText>
            <AppText variant="body" style={{ textAlign: "center", marginTop: 4 }}>The plan generator is busy. Please try again.</AppText>
            <Button title="Retry" icon="refresh-cw" onPress={load} testID="plan-retry" style={{ marginTop: space.md, alignSelf: "stretch" }} />
          </Card>
        ) : data?.meals ? (
          <>
            <MealSection title="Breakfast" icon="cafe-outline" items={data.meals.breakfast} />
            <MealSection title="Lunch" icon="restaurant-outline" items={data.meals.lunch} />
            <MealSection title="Dinner" icon="pizza-outline" items={data.meals.dinner} />
            <MealSection title="Snacks" icon="nutrition-outline" items={data.meals.snacks} />

            {data.meals.substitutions?.length ? (
              <Card testID="plan-subs">
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginBottom: space.sm }}>
                  <Ionicons name="swap-horizontal-outline" size={18} color={colors.brand} />
                  <AppText variant="h3" style={{ fontSize: 16 }}>Meal substitutions</AppText>
                </View>
                {data.meals.substitutions.map((s: any, i: number) => (
                  <View key={i} style={{ flexDirection: "row", alignItems: "center", gap: 8, paddingVertical: 6 }}>
                    <AppText variant="body" style={{ flex: 1, color: colors.subtle }}>{s.from}</AppText>
                    <Feather name="arrow-right" size={13} color={colors.brand} />
                    <AppText variant="body" style={{ flex: 1, color: colors.onSurface, textAlign: "right" }}>{s.to}</AppText>
                  </View>
                ))}
              </Card>
            ) : null}

            {data.meals.shopping_list?.length ? (
              <Card testID="plan-shopping">
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginBottom: space.sm }}>
                  <Ionicons name="cart-outline" size={18} color={colors.brand} />
                  <AppText variant="h3" style={{ fontSize: 16 }}>Shopping list</AppText>
                </View>
                <View style={{ flexDirection: "row", flexWrap: "wrap" }}>
                  {data.meals.shopping_list.map((it: string, i: number) => (
                    <View key={i} style={{ width: "50%", flexDirection: "row", gap: 8, paddingVertical: 5 }}>
                      <View style={{ width: 5, height: 5, borderRadius: 3, backgroundColor: colors.brand, marginTop: 7 }} />
                      <AppText variant="small" style={{ flex: 1, color: colors.onSurface }}>{it}</AppText>
                    </View>
                  ))}
                </View>
              </Card>
            ) : null}
          </>
        ) : null}

        <View style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", paddingHorizontal: 4 }}>
          <Feather name="info" size={14} color={colors.faint} style={{ marginTop: 2 }} />
          <AppText variant="small" style={{ flex: 1, color: colors.faint }}>{data?.disclaimer}</AppText>
        </View>
      </ScrollView>

      <View style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 30 : 16, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
        <Button title={active ? "This is your plan ✓" : "Set as my plan"} icon={active ? "check" : "bookmark"} onPress={select} loading={saving} disabled={active} testID="plan-select" />
      </View>
    </View>
  );
}

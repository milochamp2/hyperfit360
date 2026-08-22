import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Modal, TextInput, Platform } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Ring, ProgressBar, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function MacroBar({ label, value, target, color }: any) {
  const pct = target ? Math.round((value / target) * 100) : 0;
  return (
    <View style={{ flex: 1 }}>
      <AppText variant="small" style={{ fontSize: 10 }}>{label}</AppText>
      <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.onSurface, marginVertical: 3 }}>{value}/{target}g</AppText>
      <ProgressBar value={pct} color={color} height={6} />
    </View>
  );
}

export default function Nutrition() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [editSlot, setEditSlot] = useState<any>(null);
  const [kcal, setKcal] = useState("");

  const load = useCallback(async () => {
    try { setData(await api.get("/member/nutrition/today")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const openEdit = (slot: any) => { setEditSlot(slot); setKcal(slot.kcal ? String(slot.kcal) : ""); };
  const saveMeal = async () => {
    const n = parseInt(kcal) || 0;
    try {
      await api.post("/member/nutrition/log-meal", { slot: editSlot.key, kcal: n });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setEditSlot(null); setKcal("");
      await load();
    } catch {}
  };

  if (!data) return <Loading testID="nutrition-loading" />;

  if (!data.has_plan) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="nutrition-screen">
        <Header title="Nutrition" subtitle="Fuel your training" onBack={() => router.back()} />
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md }}>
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
          <AppText variant="small" style={{ color: colors.faint, paddingHorizontal: 4 }}>{data.disclaimer}</AppText>
        </ScrollView>
      </View>
    );
  }

  const plan = data.plan;
  const cm = data.consumed_macros || { protein_g: 0, carbs_g: 0, fat_g: 0 };
  const onTrack = data.remaining != null && data.remaining >= 0;
  const calPct = data.target ? Math.round((data.consumed / data.target) * 100) : 0;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="nutrition-screen">
      <Header title="Nutrition" subtitle={`${plan.plan_name} · ${data.target.toLocaleString()} kcal`} onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {/* Calories */}
        <Card style={{ flexDirection: "row", alignItems: "center", gap: space.lg }} testID="nutrition-calories">
          <Ring value={data.consumed} max={data.target} size={96} label={`${calPct}%`} />
          <View style={{ flex: 1 }}>
            <AppText variant="label">Calories</AppText>
            <AppText variant="h1" style={{ marginTop: 2 }}>{data.consumed.toLocaleString()}<AppText variant="small"> / {data.target.toLocaleString()}</AppText></AppText>
            <AppText variant="small" style={{ marginTop: 2 }}>{Math.abs(data.remaining).toLocaleString()} kcal {data.remaining >= 0 ? "remaining" : "over"}</AppText>
            <View style={{ alignSelf: "flex-start", marginTop: 8, backgroundColor: (onTrack ? colors.success : colors.warning) + "22", borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 4 }}>
              <AppText style={{ fontFamily: font.displaySemi, fontSize: 11, color: onTrack ? colors.success : colors.warning }}>{onTrack ? "ON TRACK" : "OVER TARGET"}</AppText>
            </View>
          </View>
        </Card>

        {/* Macros */}
        <Card>
          <AppText variant="label" style={{ marginBottom: space.md }}>Macros</AppText>
          <View style={{ flexDirection: "row", gap: space.md }}>
            <MacroBar label="PROTEIN" value={cm.protein_g} target={data.macros.protein_g} color={colors.info} />
            <MacroBar label="CARBS" value={cm.carbs_g} target={data.macros.carbs_g} color={colors.brand} />
            <MacroBar label="FATS" value={cm.fat_g} target={data.macros.fat_g} color="#A78BFA" />
          </View>
        </Card>

        {/* Meals */}
        <AppText variant="label" style={{ marginTop: space.sm }}>Meals</AppText>
        {data.meals.map((meal: any) => (
          <Card key={meal.key} testID={`meal-${meal.key}`}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 42, height: 42, borderRadius: radius.md, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name={meal.icon} size={20} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>{meal.name}</AppText>
                <AppText variant="small">{meal.kcal} kcal</AppText>
              </View>
              <Button
                title={meal.logged ? "LOGGED" : "ADD"}
                variant={meal.logged ? "secondary" : "primary"}
                small
                testID={`meal-add-${meal.key}`}
                onPress={() => openEdit(meal)}
              />
            </View>
          </Card>
        ))}

        <Pressable onPress={() => router.push("/(member)/nutrition-plans")} testID="change-plan" style={{ alignSelf: "center", marginTop: space.sm }}>
          <AppText variant="small" style={{ color: colors.brand }}>Change plan</AppText>
        </Pressable>
        <AppText variant="small" style={{ color: colors.faint, paddingHorizontal: 4, marginTop: 4 }}>{data.disclaimer}</AppText>
      </ScrollView>

      <Modal visible={!!editSlot} transparent animationType="fade" onRequestClose={() => setEditSlot(null)}>
        <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.7)", justifyContent: "center", padding: space.xl }}>
          <View style={{ backgroundColor: colors.panel, borderRadius: radius.xl, padding: space.xl, borderWidth: 1, borderColor: colors.border }}>
            <AppText variant="h2">Log {editSlot?.name}</AppText>
            <AppText variant="small" style={{ marginTop: 4, marginBottom: space.lg }}>Enter the calories for this meal.</AppText>
            <TextInput
              testID="meal-kcal-input" value={kcal} onChangeText={setKcal}
              placeholder="kcal" placeholderTextColor={colors.faint} keyboardType="number-pad"
              style={{ backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 14, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 20, textAlign: "center" }}
            />
            <Button title="Save" icon="check" onPress={saveMeal} testID="meal-save" style={{ marginTop: space.lg }} />
            <Button title="Cancel" variant="ghost" onPress={() => setEditSlot(null)} style={{ marginTop: space.xs }} />
          </View>
        </View>
      </Modal>
    </View>
  );
}

import { useCallback, useState } from "react";
import { View, ScrollView, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function HubCard({ icon, title, subtitle, stat, onPress, testID }: any) {
  return (
    <Card onPress={onPress} testID={testID}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
        <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
          <Ionicons name={icon} size={26} color={colors.brand} />
        </View>
        <View style={{ flex: 1 }}>
          <AppText variant="h3">{title}</AppText>
          <AppText variant="small">{subtitle}</AppText>
        </View>
        {stat ? (
          <View style={{ alignItems: "flex-end" }}>
            <AppText variant="h3" style={{ color: colors.brand }}>{stat.value}</AppText>
            <AppText variant="small" style={{ fontSize: 10, color: colors.faint }}>{stat.label}</AppText>
          </View>
        ) : <Feather name="chevron-right" size={20} color={colors.faint} />}
      </View>
    </Card>
  );
}

export default function Health() {
  const router = useRouter();
  const [nut, setNut] = useState<any>(null);
  const [rec, setRec] = useState<any>(null);

  const load = useCallback(async () => {
    try {
      const [n, r] = await Promise.all([api.get("/member/nutrition"), api.get("/member/recovery")]);
      setNut(n); setRec(r);
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="health-screen">
      <Header title="Health & Fitness" subtitle="Fuel · recover · thrive" />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <HubCard
          testID="health-nutrition"
          icon="nutrition"
          title="Nutrition"
          subtitle="Meal guidance & daily habits"
          stat={nut ? { value: `${nut.completed}/${nut.total}`, label: "habits today" } : null}
          onPress={() => router.push("/(member)/nutrition")}
        />
        <HubCard
          testID="health-recovery"
          icon="water"
          title="Recovery"
          subtitle="Baths, sauna & recovery boots"
          stat={rec ? { value: `${rec.week_total}m`, label: "this week" } : null}
          onPress={() => router.push("/(member)/recovery")}
        />
        <HubCard
          testID="health-partners"
          icon="storefront"
          title="Partners"
          subtitle="Osteo, Nutrition Warehouse & more"
          onPress={() => router.push("/(member)/partners")}
        />
      </ScrollView>
    </View>
  );
}

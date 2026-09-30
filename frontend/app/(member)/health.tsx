import { useCallback, useState } from "react";
import { View, ScrollView } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card } from "@/src/ui";
import { colors, space, radius } from "@/src/theme";

function HubCard({ icon, accent, title, subtitle, stat, onPress, testID }: any) {
  return (
    <Card onPress={onPress} testID={testID}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
        <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: accent + "55" }}>
          <Ionicons name={icon} size={26} color={accent} />
        </View>
        <View style={{ flex: 1 }}>
          <AppText variant="h3">{title}</AppText>
          <AppText variant="small">{subtitle}</AppText>
        </View>
        {stat ? (
          <View style={{ alignItems: "flex-end" }}>
            <AppText variant="h3" style={{ color: accent }}>{stat.value}</AppText>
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
  const [ht, setHt] = useState<any>(null);
  const [prog, setProg] = useState<any>(null);

  const load = useCallback(async () => {
    try {
      const [n, r, h, p] = await Promise.all([
        api.get("/member/nutrition/today"),
        api.get("/member/recovery/daily"),
        api.get("/member/health-tracking"),
        api.get("/member/progress"),
      ]);
      setNut(n); setRec(r); setHt(h); setProg(p?.summary || null);
    } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="health-screen">
      <Header title="Health" subtitle="Fuel · recover · thrive" />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <HubCard
          testID="training-progress-card" icon="trending-up" accent="#60A5FA"
          title="Training Progress"
          subtitle="PBs, volume and every session you have logged"
          stat={prog?.sessions ? { value: `${prog.sessions}`, label: "logged" } : null}
          onPress={() => router.push("/(member)/progress")}
        />
        <HubCard
          testID="training-history-card" icon="calendar" accent="#22E4E4"
          title="Training History"
          subtitle="What you did, session by session"
          onPress={() => router.push("/(member)/history")}
        />
        <HubCard
          testID="health-tracking-card" icon="fitness" accent="#F59E0B"
          title="Health & Tracking"
          subtitle="Weight, BMI, sleep, water, steps & HR"
          stat={ht?.latest_weight != null ? { value: `${ht.latest_weight}`, label: "kg" } : null}
          onPress={() => router.push("/(member)/health-tracking")}
        />
        <HubCard
          testID="health-nutrition" icon="nutrition" accent="#34D399"
          title="Nutrition"
          subtitle={nut?.has_plan ? nut.plan.plan_name : "Calories, macros & meals"}
          stat={nut?.has_plan ? { value: `${nut.consumed}`, label: `of ${nut.target}` } : null}
          onPress={() => router.push("/(member)/nutrition")}
        />
        <HubCard
          testID="health-recovery" icon="pulse" accent="#38BDF8"
          title="Recovery"
          subtitle="Readiness & recovery work"
          stat={rec?.readiness != null ? { value: rec.readiness, label: rec.band } : null}
          onPress={() => router.push("/(member)/recovery")}
        />
        <HubCard
          testID="health-partners" icon="storefront" accent="#F472B6"
          title="Partners"
          subtitle="Osteo, Nutrition Warehouse & more"
          onPress={() => router.push("/(member)/partners")}
        />
      </ScrollView>
    </View>
  );
}

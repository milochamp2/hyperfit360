import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, ProgressBar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Programs() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get("/member/programs")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="programs-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="programs-screen">
      <Header
        title="Programs"
        subtitle="Your active training pathways"
        right={
          <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 12, paddingVertical: 6 }}>
            <AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 12 }}>{data.active_count} ACTIVE</AppText>
          </View>
        }
      />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {data.programs.map((p: any) => (
          <Card key={p.key} testID={`program-${p.key}`} onPress={() => router.push(p.route)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: p.accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: p.accent + "55" }}>
                <Ionicons name={p.icon} size={26} color={p.accent} />
              </View>
              <View style={{ flex: 1 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{p.title}</AppText>
                  {p.active ? <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: colors.success }} /> : null}
                </View>
                <AppText variant="small" style={{ marginTop: 2 }}>{p.sub}</AppText>
              </View>
              <View style={{ alignItems: "flex-end", width: 52 }}>
                <AppText style={{ fontFamily: font.display, fontSize: 20, color: p.accent }}>{p.pct}%</AppText>
              </View>
            </View>
            <ProgressBar value={p.pct} color={p.accent} style={{ marginTop: space.md }} />
          </Card>
        ))}
        <View style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: space.sm, paddingHorizontal: 4 }}>
          <Feather name="info" size={14} color={colors.faint} style={{ marginTop: 2 }} />
          <AppText variant="small" style={{ flex: 1, color: colors.faint }}>Tap a pathway to open it. Nutrition, Recovery and Partners live under the Health tab.</AppText>
        </View>
      </ScrollView>
    </View>
  );
}

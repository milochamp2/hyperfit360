import { useCallback, useState } from "react";
import { View, ScrollView } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, ChipRow, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Partners() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [filter, setFilter] = useState("all");

  const load = useCallback(async () => {
    try { setData(await api.get("/member/partners")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="partners-loading" />;

  const filters = (data.filters || ["all"]).map((f: string) => ({ value: f, label: f.toUpperCase() }));
  const list = data.partners.filter((p: any) => filter === "all" || p.filter === filter);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="partners-screen">
      <Header
        title="Partners"
        subtitle="Trusted Hyperfit providers"
        onBack={() => router.back()}
        right={
          <View style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.success + "22", borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
            <Ionicons name="checkmark-circle" size={13} color={colors.success} />
            <AppText style={{ color: colors.success, fontFamily: font.displaySemi, fontSize: 11 }}>APPROVED</AppText>
          </View>
        }
      />
      <View style={{ paddingVertical: space.md }}>
        <ChipRow items={filters} value={filter} onChange={setFilter} testIDPrefix="partner-filter" />
      </View>
      <ScrollView contentContainerStyle={{ padding: space.lg, paddingTop: 0, gap: space.md, paddingBottom: 40 }}>
        {list.map((p: any) => (
          <Card key={p.id} testID={`partner-${p.id}`}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <View style={{ width: 54, height: 54, borderRadius: radius.md, backgroundColor: p.accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: p.accent }}>
                <Ionicons name={p.icon} size={26} color={p.accent} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 16 }}>{p.name}</AppText>
                <AppText variant="small" style={{ color: p.accent }}>{p.category}</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>{p.offer}</AppText>
              </View>
            </View>
            <AppText variant="body" style={{ marginTop: space.md }}>{p.blurb}</AppText>
          </Card>
        ))}
        <AppText variant="small" style={{ color: colors.faint, paddingHorizontal: 4, marginTop: space.sm }}>
          Referrals and data sharing require your explicit consent. Contact the club for details.
        </AppText>
      </ScrollView>
    </View>
  );
}

import { useCallback, useState } from "react";
import { View, ScrollView } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function Partners() {
  const router = useRouter();
  const [partners, setPartners] = useState<any[] | null>(null);

  const load = useCallback(async () => {
    try { const d = await api.get("/member/partners"); setPartners(d.partners); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!partners) return <Loading testID="partners-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="partners-screen">
      <Header title="Partners" subtitle="HYPERFIT360 partner benefits" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <AppText variant="body">Exclusive services and offers from our trusted local partners.</AppText>
        {partners.map((p) => (
          <Card key={p.id} testID={`partner-${p.id}`}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <View style={{ width: 54, height: 54, borderRadius: radius.md, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: p.accent }}>
                <Ionicons name={p.icon} size={26} color={p.accent} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3">{p.name}</AppText>
                <AppText variant="small" style={{ color: p.accent }}>{p.category}</AppText>
              </View>
            </View>
            <AppText variant="body" style={{ marginTop: space.md }}>{p.blurb}</AppText>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.md, alignSelf: "flex-start", backgroundColor: colors.panel2, paddingHorizontal: 12, paddingVertical: 7, borderRadius: radius.pill }}>
              <Feather name="clock" size={13} color={colors.faint} />
              <AppText variant="small" style={{ color: colors.subtle }}>{p.action}</AppText>
            </View>
          </Card>
        ))}
      </ScrollView>
    </View>
  );
}

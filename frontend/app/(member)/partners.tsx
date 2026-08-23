import { useCallback, useState } from "react";
import { View, ScrollView, Image, Linking, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, ChipRow, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const LOGOS: Record<string, any> = {
  hyform: require("@/assets/images/partner-hyform.png"),
  kaila: require("@/assets/images/partner-kaila.png"),
  adrian: require("@/assets/images/partner-adrian.png"),
  nutriwarehouse: require("@/assets/images/partner-nutriwarehouse.png"),
};

export default function Partners() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [filter, setFilter] = useState("all");

  const load = useCallback(async () => {
    try { setData(await api.get("/member/partners")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const open = async (url: string) => {
    if (!url) return;
    if (Platform.OS !== "web") Haptics.selectionAsync().catch(() => {});
    try { await Linking.openURL(url); } catch {}
  };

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
            {p.logo && LOGOS[p.logo] ? (
              <View style={{ backgroundColor: "#F5F5F3", borderRadius: radius.md, paddingVertical: space.lg, paddingHorizontal: space.md, alignItems: "center", marginBottom: space.md }}>
                <Image source={LOGOS[p.logo]} resizeMode="contain" style={{ width: "80%", height: 72 }} />
              </View>
            ) : null}
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              {!p.logo ? (
                <View style={{ width: 54, height: 54, borderRadius: radius.md, backgroundColor: p.accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: p.accent }}>
                  <Ionicons name={p.icon || "storefront-outline"} size={26} color={p.accent} />
                </View>
              ) : null}
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 16 }}>{p.name}</AppText>
                <AppText variant="small" style={{ color: p.accent }}>{p.category}</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>{p.offer}</AppText>
              </View>
            </View>
            <AppText variant="body" style={{ marginTop: space.md }}>{p.blurb}</AppText>
            {p.link ? (
              <Button
                title={p.action || "Visit"}
                icon={/book/i.test(p.action || "") ? "calendar" : "external-link"}
                small
                testID={`partner-cta-${p.id}`}
                onPress={() => open(p.link)}
                style={{ marginTop: space.md }}
              />
            ) : (
              <AppText variant="small" style={{ color: colors.faint, marginTop: space.sm }}>{p.action || "Details coming soon"}</AppText>
            )}
          </Card>
        ))}
        <View style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", paddingHorizontal: 4, marginTop: space.sm }}>
          <Feather name="info" size={14} color={colors.faint} style={{ marginTop: 2 }} />
          <AppText variant="small" style={{ flex: 1, color: colors.faint }}>
            Links open in your browser. Referrals and any data sharing require your explicit consent.
          </AppText>
        </View>
      </ScrollView>
    </View>
  );
}

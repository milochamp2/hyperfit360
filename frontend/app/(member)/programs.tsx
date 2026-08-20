import { useCallback, useState } from "react";
import { View, ScrollView, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const OPTIONS = [
  { key: "twelve", title: "12 Week Program", sub: "Consult → test → progress → final test", icon: "ribbon", route: "/(member)/twelve-week", featured: true },
  { key: "pt", title: "Personal Trainer Program", sub: "1:1 coaching built around you", icon: "person", route: "/(member)/pt" },
  { key: "class", title: "Class Progression", sub: "8-week strength · Tue & Thu", icon: "barbell", route: "/(member)/train" },
  { key: "hyrox", title: "HYROX Progression", sub: "15-station simulation, week by week", icon: "stopwatch", route: "/hyrox" },
  { key: "recovery", title: "Recovery", sub: "Cold/hot bath, sauna, boots — weekly", icon: "water", route: "/(member)/recovery" },
  { key: "nutrition", title: "Nutrition", sub: "Guidance + daily habit tracking", icon: "nutrition", route: "/(member)/nutrition" },
  { key: "partners", title: "Partners", sub: "Osteo, Nutrition Warehouse & more", icon: "storefront", route: "/(member)/partners" },
];

export default function Programs() {
  const router = useRouter();
  const [tw, setTw] = useState<any>(null);

  const load = useCallback(async () => {
    try { setTw(await api.get("/member/twelve-week")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!tw) return <Loading testID="programs-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="programs-screen">
      <Header title="Programs" subtitle="Everything you're training on" />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        {OPTIONS.map((o) => {
          const featured = o.featured;
          const badge = featured && tw.enrolled ? `Week ${tw.current_week}/12` : null;
          return (
            <Card key={o.key} testID={`program-${o.key}`} onPress={() => router.push(o.route as any)} style={featured ? { borderColor: colors.brand } : undefined}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
                <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                  <Ionicons name={o.icon as any} size={26} color={colors.brand} />
                </View>
                <View style={{ flex: 1 }}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                    <AppText variant="h3" style={{ fontSize: 16 }}>{o.title}</AppText>
                    {badge ? (
                      <View style={{ backgroundColor: colors.brand, borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 2 }}>
                        <AppText style={{ color: colors.onBrand, fontFamily: font.displaySemi, fontSize: 10 }}>{badge}</AppText>
                      </View>
                    ) : null}
                  </View>
                  <AppText variant="small" style={{ marginTop: 2 }}>{o.sub}</AppText>
                </View>
                <Feather name="chevron-right" size={20} color={colors.faint} />
              </View>
            </Card>
          );
        })}
      </ScrollView>
    </View>
  );
}

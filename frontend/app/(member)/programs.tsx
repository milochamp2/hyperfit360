import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Image } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { CLASS_LOGOS } from "@/src/class-logos";

export default function Programs() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get("/member/classes")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="programs-loading" />;

  const openClass = (c: any) => {
    if (c.route) router.push(c.route);
    else router.push(`/(member)/class-detail?key=${c.key}`);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="programs-screen">
      <Header title="Classes" subtitle="Choose a class to train & track" />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {data.classes.map((c: any) => {
          const logo = CLASS_LOGOS[c.logo];
          return (
            <Card key={c.key} testID={`class-${c.key}`} onPress={() => openClass(c)}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
                <View style={{ width: 58, height: 58, borderRadius: radius.md, backgroundColor: logo ? "#000" : c.accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: c.accent + "55", overflow: "hidden" }}>
                  {logo ? (
                    <Image source={logo} resizeMode="contain" style={{ width: 54, height: 54 }} />
                  ) : (
                    <Ionicons name={c.icon} size={28} color={c.accent} />
                  )}
                </View>
                <View style={{ flex: 1 }}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                    <AppText variant="h3" style={{ fontSize: 17 }}>{c.title}</AppText>
                    <View style={{ backgroundColor: c.accent + "22", borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 2 }}>
                      <AppText style={{ color: c.accent, fontFamily: font.displaySemi, fontSize: 10 }}>{c.tag.toUpperCase()}</AppText>
                    </View>
                  </View>
                  <AppText variant="small" style={{ marginTop: 3 }}>{c.blurb}</AppText>
                  <AppText variant="small" style={{ marginTop: 3, color: colors.faint }}>
                    {c.route ? "Tap to open tracker" : `${c.session_count} session${c.session_count === 1 ? "" : "s"}${c.logged_total ? ` · ${c.logged_total} logged` : ""}`}
                  </AppText>
                </View>
                <Feather name="chevron-right" size={20} color={colors.faint} />
              </View>
            </Card>
          );
        })}

        <AppText variant="label" style={{ marginTop: space.md }}>Coaching pathways</AppText>
        {data.pathways.map((p: any) => (
          <Card key={p.key} testID={`pathway-${p.key}`} onPress={() => router.push(p.route)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <View style={{ width: 48, height: 48, borderRadius: radius.md, backgroundColor: p.accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: p.accent + "55" }}>
                <Ionicons name={p.icon} size={24} color={p.accent} />
              </View>
              <View style={{ flex: 1 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <AppText variant="h3" style={{ fontSize: 15 }}>{p.title}</AppText>
                  {p.active ? <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: colors.success }} /> : null}
                </View>
                <AppText variant="small" style={{ marginTop: 2 }}>{p.sub}</AppText>
              </View>
              <Feather name="chevron-right" size={18} color={colors.faint} />
            </View>
          </Card>
        ))}

        <View style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: space.sm, paddingHorizontal: 4 }}>
          <Feather name="info" size={14} color={colors.faint} style={{ marginTop: 2 }} />
          <AppText variant="small" style={{ flex: 1, color: colors.faint }}>Engine, Hybrid, Strength & HYROX track MEPs, effort, duration and calories per session. Boxing tracks heart rate only. Nutrition, Recovery & Partners live under the Health tab.</AppText>
        </View>
      </ScrollView>
    </View>
  );
}

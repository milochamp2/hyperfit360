import { useCallback, useState } from "react";
import { View, ScrollView, Image, RefreshControl } from "react-native";
import { useRouter, useLocalSearchParams, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { CLASS_LOGOS } from "@/src/class-logos";

export default function ClassDetail() {
  const router = useRouter();
  const { key } = useLocalSearchParams<{ key: string }>();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get(`/member/classes/${key}`)); } catch {}
  }, [key]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="class-detail-loading" />;
  const logo = CLASS_LOGOS[data.logo];

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="class-detail-screen">
      <Header title={data.title} subtitle={data.tag} onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        <Card style={{ alignItems: "center", paddingVertical: space.lg, borderColor: data.accent + "55" }}>
          <View style={{ width: logo ? 168 : 84, height: 84, borderRadius: radius.md, backgroundColor: logo ? "#000" : data.accent + "22", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
            {logo ? <Image source={logo} resizeMode="contain" style={{ width: 160, height: 76 }} /> : <Ionicons name={data.icon} size={40} color={data.accent} />}
          </View>
          <AppText variant="body" style={{ textAlign: "center", marginTop: space.md }}>{data.blurb}</AppText>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.sm, backgroundColor: colors.panel2, borderRadius: radius.pill, paddingHorizontal: 12, paddingVertical: 6 }}>
            <Ionicons name="stats-chart" size={13} color={colors.brand} />
            <AppText variant="small">Log pods × 3 sets of 10 + MEPs, effort, duration & calories</AppText>
          </View>
        </Card>

        <AppText variant="label">Sessions</AppText>
        {data.sessions.map((s: any) => {
          const sLogo = CLASS_LOGOS[s.logo];
          return (
          <Card key={s.session_id} testID={`class-session-${s.session_id}`} onPress={() => router.push(`/session/${s.session_id}?week=${s.next_week}`)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: sLogo ? "#000" : data.accent + "22", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
                {sLogo ? <Image source={sLogo} resizeMode="contain" style={{ width: 48, height: 48 }} /> : <Ionicons name={data.icon} size={22} color={data.accent} />}
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>{s.title}</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>{s.focus}</AppText>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginTop: 4 }}>
                  <AppText variant="small" style={{ color: colors.faint }}>{s.pods} pods · Week {s.next_week}</AppText>
                  {s.machine_pods > 0 ? (
                    <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 7, paddingVertical: 1 }}>
                      <AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 9 }}>{s.machine_pods}× 2-MACHINE</AppText>
                    </View>
                  ) : null}
                </View>
              </View>
              {s.logged_weeks > 0 ? (
                <View style={{ alignItems: "center" }}>
                  <AppText style={{ fontFamily: font.display, fontSize: 18, color: data.accent }}>{s.logged_weeks}</AppText>
                  <AppText variant="small" style={{ color: colors.faint, fontSize: 10 }}>logged</AppText>
                </View>
              ) : <Feather name="chevron-right" size={18} color={colors.faint} />}
            </View>
          </Card>
          );
        })}
      </ScrollView>
    </View>
  );
}

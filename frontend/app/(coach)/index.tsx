import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, Tag, Avatar, EmptyState, Logo } from "@/src/ui";
import { colors, space, font } from "@/src/theme";

export default function Queue() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => { try { setData(await api.get("/coach/queue")); } catch {} }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="queue-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-queue">
      <Header
        title={<View><Logo size={22} /><AppText variant="small" style={{ marginTop: 2 }}>Coach · {user?.name?.split(" ")[0]}</AppText></View>}
        right={
          <View style={{ flexDirection: "row", alignItems: "center", gap: 16 }}>
            <Pressable onPress={() => router.push("/community")} testID="coach-community" hitSlop={10}><Feather name="users" size={20} color={colors.brand} /></Pressable>
            <Pressable onPress={logout} testID="coach-logout" hitSlop={10}><Feather name="log-out" size={20} color={colors.subtle} /></Pressable>
          </View>
        }
      />
      <View style={{ paddingHorizontal: space.lg, paddingTop: space.md, flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
        <AppText variant="h2">Priority queue</AppText>
        <View style={{ backgroundColor: data.count ? colors.error + "22" : colors.success + "22", paddingHorizontal: 12, paddingVertical: 5, borderRadius: 999 }}>
          <AppText style={{ color: data.count ? colors.error : colors.success, fontFamily: font.displaySemi }}>{data.count} to action</AppText>
        </View>
      </View>

      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {data.count === 0 ? (
          <EmptyState icon="check-circle" title="All clear" subtitle="No members need attention right now. Great coaching." testID="queue-empty" />
        ) : (
          data.items.map((it: any) => (
            <Card key={it.member.id} testID={`queue-item-${it.member.id}`} onPress={() => router.push(`/coach-member/${it.member.id}`)} style={{ borderLeftWidth: 3, borderLeftColor: it.severity === "high" ? colors.error : it.severity === "medium" ? colors.warning : colors.info }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
                <Avatar name={it.member.name} />
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{it.member.name}</AppText>
                  <AppText variant="small">{it.week ? `Week ${it.week} check-in` : "Awaiting check-in"}</AppText>
                </View>
                <Feather name="chevron-right" size={20} color={colors.faint} />
              </View>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6, marginTop: space.sm }}>
                {it.tags.map((t: any, i: number) => <Tag key={i} label={t.label} severity={t.severity} />)}
              </View>
              {it.help_message ? (
                <View style={{ marginTop: space.sm, backgroundColor: colors.panel2, borderRadius: 8, padding: 10 }}>
                  <AppText variant="small" style={{ fontStyle: "italic", color: colors.muted }}>"{it.help_message}"</AppText>
                </View>
              ) : null}
            </Card>
          ))
        )}
      </ScrollView>
    </View>
  );
}

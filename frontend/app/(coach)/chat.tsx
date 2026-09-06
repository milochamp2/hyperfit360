import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { api } from "@/src/api";
import { AppText, Header, Card, Avatar, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function timeAgo(iso?: string) {
  if (!iso) return "";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h`;
  return `${Math.floor(diff / 86400)}d`;
}

export default function CoachChat() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get("/coach/chat/threads")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => {
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [load]));

  if (!data) return <Loading testID="coach-chat-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-chat-screen">
      <Header title="Messages" subtitle="Your athletes" />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: 40, flexGrow: 1 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {data.threads.length === 0 ? (
          <EmptyState icon="message-circle" title="No athletes yet" testID="coach-chat-empty" />
        ) : data.threads.map((t: any) => (
          <Card key={t.member.id} testID={`thread-${t.member.id}`} onPress={() => router.push(`/coach-chat/${t.member.id}`)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <Avatar name={t.member.name} uri={t.member.avatar} size={46} />
              <View style={{ flex: 1 }}>
                <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                  <AppText variant="h3" style={{ fontSize: 16 }}>{t.member.name}</AppText>
                  <AppText variant="small" style={{ color: colors.faint }}>{timeAgo(t.last?.created_at)}</AppText>
                </View>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginTop: 2 }}>
                  <AppText variant="small" style={{ flex: 1, color: t.unread ? colors.onSurface : colors.subtle }} numberOfLines={1}>
                    {t.last ? `${t.last.from === "coach" ? "You: " : ""}${t.last.text}` : "No messages yet"}
                  </AppText>
                  {t.unread ? (
                    <View style={{ minWidth: 20, height: 20, borderRadius: 10, backgroundColor: colors.brand, alignItems: "center", justifyContent: "center", paddingHorizontal: 5 }}>
                      <AppText style={{ color: colors.onBrand, fontFamily: font.displaySemi, fontSize: 11 }}>{t.unread}</AppText>
                    </View>
                  ) : null}
                </View>
              </View>
            </View>
          </Card>
        ))}
      </ScrollView>
    </View>
  );
}

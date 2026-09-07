import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Image, Alert } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const REASON_LABEL: Record<string, string> = {
  harassment: "Bullying or harassment",
  nudity: "Nudity or sexual content",
  violence: "Violence or threats",
  spam: "Spam or a scam",
  other: "Something else",
};

function when(iso?: string) {
  if (!iso) return "";
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 60) return `${Math.max(mins, 0)}m ago`;
  if (mins < 1440) return `${Math.round(mins / 60)}h ago`;
  return `${Math.round(mins / 1440)}d ago`;
}

export default function Moderation() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setData(await api.get("/coach/reports")); } catch { setData({ reports: [], resolved: [] }); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const resolve = async (rep: any, action: "remove" | "dismiss") => {
    setBusy(rep.id);
    try {
      await api.post(`/coach/reports/${rep.id}/resolve`, { action });
      await load();
    } catch (e: any) {
      Alert.alert("Moderation", e?.message || "That report could not be resolved.");
    } finally { setBusy(null); }
  };

  const confirmRemove = (rep: any) =>
    Alert.alert("Remove this post?", "It disappears from the community for everyone. This cannot be undone.", [
      { text: "Cancel", style: "cancel" },
      { text: "Remove", style: "destructive", onPress: () => resolve(rep, "remove") },
    ]);

  if (!data) return <Loading testID="moderation-loading" />;

  const open = data.reports || [];
  const done = data.resolved || [];

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="moderation-screen">
      <Header title="Reported content" subtitle="Review within 24 hours" onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.brand}
          onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}
      >
        {open.length === 0 ? (
          <EmptyState testID="moderation-empty" icon="shield" title="Nothing to review"
            subtitle="Reported posts land here. Members can also block each other without involving you." />
        ) : (
          <>
            <AppText variant="label">{open.length} awaiting review</AppText>
            {open.map((rep: any) => (
              <Card key={rep.id} testID={`report-${rep.id}`} style={{ borderLeftWidth: 3, borderLeftColor: colors.warning }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <Ionicons name="flag" size={15} color={colors.warning} />
                  <AppText style={{ flex: 1, fontFamily: font.displaySemi, fontSize: 13, color: colors.onSurface }}>
                    {REASON_LABEL[rep.reason] || rep.reason}
                  </AppText>
                  <AppText variant="small" style={{ color: colors.faint }}>{when(rep.created_at)}</AppText>
                </View>

                <AppText variant="small" style={{ color: colors.faint, marginTop: 6 }}>
                  {rep.author_name || "A member"} posted · reported by {rep.reporter_name || "a member"}
                </AppText>

                {/* Snapshot, so the post being deleted later doesn't empty the queue. */}
                <View style={{ marginTop: space.sm, padding: space.md, borderRadius: radius.md, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border }}>
                  {rep.photo_url ? (
                    <Image source={{ uri: rep.photo_url }} testID={`report-photo-${rep.id}`}
                      style={{ width: "100%", height: 180, borderRadius: radius.sm, marginBottom: rep.text_snapshot ? 8 : 0, backgroundColor: colors.panel }}
                      resizeMode="cover" />
                  ) : null}
                  <AppText variant="body" style={{ color: colors.onSurface }}>{rep.text_snapshot || "(no text)"}</AppText>
                </View>

                {rep.detail ? (
                  <AppText variant="small" style={{ color: colors.subtle, marginTop: 8, fontStyle: "italic" }}>
                    "{rep.detail}"
                  </AppText>
                ) : null}

                <View style={{ flexDirection: "row", gap: 10, marginTop: space.md }}>
                  <Pressable testID={`report-dismiss-${rep.id}`} onPress={() => resolve(rep, "dismiss")} disabled={busy === rep.id}
                    style={{ flex: 1, alignItems: "center", paddingVertical: 10, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, opacity: busy === rep.id ? 0.5 : 1 }}>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.subtle }}>Keep post</AppText>
                  </Pressable>
                  <Pressable testID={`report-remove-${rep.id}`} onPress={() => confirmRemove(rep)} disabled={busy === rep.id}
                    style={{ flex: 1, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, paddingVertical: 10, borderRadius: radius.md, borderWidth: 1, borderColor: colors.error, opacity: busy === rep.id ? 0.5 : 1 }}>
                    <Feather name="trash-2" size={14} color={colors.error} />
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.error }}>Remove</AppText>
                  </Pressable>
                </View>
              </Card>
            ))}
          </>
        )}

        {done.length ? (
          <>
            <AppText variant="label" style={{ marginTop: space.md }}>Recently handled</AppText>
            {done.slice(0, 15).map((rep: any) => (
              <Card key={rep.id} testID={`resolved-${rep.id}`}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <Ionicons name={rep.status === "remove" ? "trash-outline" : "checkmark-circle-outline"}
                    size={15} color={rep.status === "remove" ? colors.error : colors.success} />
                  <AppText variant="small" style={{ flex: 1, color: colors.subtle }}>
                    {rep.status === "remove" ? "Removed" : "Kept"} · {REASON_LABEL[rep.reason] || rep.reason}
                  </AppText>
                  <AppText variant="small" style={{ color: colors.faint }}>{when(rep.resolved_at)}</AppText>
                </View>
                {rep.resolved_by_name ? (
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 3 }}>by {rep.resolved_by_name}</AppText>
                ) : null}
              </Card>
            ))}
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}

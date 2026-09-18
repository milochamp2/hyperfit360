import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Image, Pressable, Linking } from "react-native";
import { useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

/** Members see the day spelled out; coaches type the ISO date so it sorts. */
function prettyDate(iso?: string) {
  if (!iso) return "Date to be confirmed";
  const d = new Date(`${iso}T00:00:00`);
  if (isNaN(d.getTime())) return iso;             // free text from an older event
  return d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
}

function whenLabel(iso?: string) {
  if (!iso) return null;
  const d = new Date(`${iso}T00:00:00`);
  if (isNaN(d.getTime())) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const n = Math.round((d.getTime() - today.getTime()) / 86400000);
  if (n === 0) return "Today";
  if (n === 1) return "Tomorrow";
  if (n > 1 && n < 7) return `In ${n} days`;
  return null;
}

/**
 * What's on at the club: the events coaches post, for members to read.
 *
 * Read-only by design. Members do not post here - this is the club's
 * noticeboard, not a feed.
 */
export default function Community() {
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [showPast, setShowPast] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get("/community/events?include_past=true")); }
    catch { setData({ events: [], past: [] }); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="community-loading" />;

  // include_past=true returns both lists; past ones sit behind a toggle so the
  // page opens on what is actually coming up.
  const past = data.past || [];
  const upcoming = (data.events || []).filter((e: any) => !past.some((p: any) => p.id === e.id));

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="community-screen">
      <Header title="Community" subtitle="What's on at HYPERFIT360" />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={
          <RefreshControl refreshing={refreshing} tintColor={colors.brand}
            onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />
        }
      >
        {upcoming.length === 0 ? (
          <EmptyState
            icon="calendar"
            title="No upcoming events"
            subtitle="Your coaches post classes, challenges and club days here. Pull down to refresh."
            testID="community-empty"
          />
        ) : (
          <>
            <AppText variant="label">Upcoming</AppText>
            {upcoming.map((ev: any) => <EventCard key={ev.id} ev={ev} />)}
          </>
        )}

        {past.length ? (
          <>
            <Pressable onPress={() => setShowPast((v) => !v)} testID="community-past-toggle"
              style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.md }}>
              <AppText variant="label">{showPast ? "Hide past events" : `Past events (${past.length})`}</AppText>
              <Feather name={showPast ? "chevron-up" : "chevron-down"} size={16} color={colors.subtle} />
            </Pressable>
            {showPast ? past.map((ev: any) => <EventCard key={ev.id} ev={ev} past />) : null}
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}

function EventCard({ ev, past }: { ev: any; past?: boolean }) {
  const soon = past ? null : whenLabel(ev.date);
  return (
    <Card testID={`community-event-${ev.id}`} style={{ opacity: past ? 0.6 : 1, padding: 0, overflow: "hidden" }}>
      {ev.photo_url ? (
        <Image
          testID={`community-event-photo-${ev.id}`}
          source={{ uri: ev.photo_thumb || ev.photo_url }}
          style={{ width: "100%", aspectRatio: 16 / 9, backgroundColor: colors.panel2 }}
        />
      ) : null}
      <View style={{ padding: space.lg, gap: 6 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <AppText variant="h3" style={{ flex: 1, minWidth: 180 }}>{ev.title}</AppText>
          {soon ? (
            <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 3 }}>
              <AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 11 }}>{soon.toUpperCase()}</AppText>
            </View>
          ) : null}
        </View>

        <Row icon="calendar-outline" text={prettyDate(ev.date)} />
        {ev.time_label ? <Row icon="time-outline" text={ev.time_label} /> : null}
        {ev.location ? (
          <Row
            icon="location-outline"
            text={ev.location}
            onPress={() => Linking.openURL(`https://maps.google.com/?q=${encodeURIComponent(ev.location)}`).catch(() => {})}
          />
        ) : null}

        {ev.body ? (
          <AppText variant="body" style={{ marginTop: 6, lineHeight: 20 }}>{ev.body}</AppText>
        ) : null}
        {ev.author_name ? (
          <AppText variant="small" style={{ color: colors.faint, marginTop: 4 }}>Posted by {ev.author_name}</AppText>
        ) : null}
      </View>
    </Card>
  );
}

function Row({ icon, text, onPress }: { icon: any; text: string; onPress?: () => void }) {
  const body = (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
      <Ionicons name={icon} size={15} color={onPress ? colors.brand : colors.subtle} />
      <AppText variant="body" style={{ flex: 1, color: onPress ? colors.brand : colors.subtle }}>{text}</AppText>
    </View>
  );
  return onPress ? <Pressable onPress={onPress}>{body}</Pressable> : body;
}

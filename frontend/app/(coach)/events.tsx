import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Modal, TextInput, Platform, Alert } from "react-native";
import { useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const BLANK = { title: "", date: "", time_label: "", location: "", body: "" };

/** Members see the day spelled out; coaches type the ISO date so it sorts. */
function prettyDate(iso?: string) {
  if (!iso) return "Date to be confirmed";
  const d = new Date(`${iso}T00:00:00`);
  if (isNaN(d.getTime())) return iso;             // free text from an older event
  return d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
}

function daysAway(iso?: string) {
  if (!iso) return null;
  const d = new Date(`${iso}T00:00:00`);
  if (isNaN(d.getTime())) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.round((d.getTime() - today.getTime()) / 86400000);
}

function whenLabel(iso?: string) {
  const n = daysAway(iso);
  if (n === null) return null;
  if (n === 0) return "Today";
  if (n === 1) return "Tomorrow";
  if (n < 7) return `In ${n} days`;
  return null;
}

export default function CoachEvents() {
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [form, setForm] = useState<any>(BLANK);
  const [editing, setEditing] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try { setData(await api.get("/community/events?include_past=true")); }
    catch { setData({ events: [], past: [] }); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const startNew = () => { setForm(BLANK); setEditing(null); setError(null); setOpen(true); };
  const startEdit = (ev: any) => {
    setForm({
      title: ev.title || "", date: ev.date || "", time_label: ev.time_label || "",
      location: ev.location || "", body: ev.body || "",
    });
    setEditing(ev.id); setError(null); setOpen(true);
  };

  const save = async () => {
    if (!form.title.trim() || saving) return;
    // An ISO date is what makes ordering and "past" work, so refuse anything else
    // here rather than letting it silently sort to the bottom forever.
    if (form.date.trim() && !/^\d{4}-\d{2}-\d{2}$/.test(form.date.trim())) {
      setError("Date must look like 2026-10-12, or leave it blank.");
      return;
    }
    setSaving(true); setError(null);
    try {
      if (editing) await api.patch(`/community/events/${editing}`, form);
      else await api.post("/community/events", form);
      setOpen(false); setForm(BLANK); setEditing(null);
      await load();
    } catch (e: any) {
      setError(e?.message || "That event could not be saved.");
    } finally { setSaving(false); }
  };

  const remove = (ev: any) =>
    Alert.alert("Remove this event?", `"${ev.title}" disappears from every member's dashboard.`, [
      { text: "Cancel", style: "cancel" },
      {
        text: "Remove", style: "destructive",
        onPress: async () => {
          try { await api.del(`/community/events/${ev.id}`); await load(); }
          catch (e: any) { Alert.alert("Events", e?.message || "That event could not be removed."); }
        },
      },
    ]);

  if (!data) return <Loading testID="events-loading" />;

  const upcoming = (data.events || []).filter((e: any) => !(data.past || []).some((p: any) => p.id === e.id));
  const past = data.past || [];

  const field = (label: string, key: string, placeholder: string, multiline = false) => (
    <View style={{ marginTop: space.md }}>
      <AppText variant="label">{label}</AppText>
      <TextInput
        testID={`event-${key}`}
        value={form[key]}
        onChangeText={(t) => setForm((f: any) => ({ ...f, [key]: t }))}
        placeholder={placeholder}
        placeholderTextColor={colors.faint}
        multiline={multiline}
        style={{
          marginTop: 6, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border,
          borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 10, color: colors.onSurface,
          fontFamily: font.body, fontSize: 15, minHeight: multiline ? 88 : undefined,
          textAlignVertical: multiline ? "top" : "center",
        }}
      />
    </View>
  );

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-events">
      <Header
        title="Events"
        subtitle="Shown on every member's dashboard"
        right={
          <Pressable onPress={startNew} testID="event-new" hitSlop={10}>
            <Ionicons name="add-circle" size={26} color={colors.brand} />
          </Pressable>
        }
      />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.brand}
          onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}
      >
        {upcoming.length === 0 ? (
          <EmptyState testID="events-empty" icon="calendar" title="No upcoming events"
            subtitle="Post one and it appears on every member's home screen straight away." />
        ) : (
          <>
            <AppText variant="label">{upcoming.length} upcoming</AppText>
            {upcoming.map((ev: any) => {
              const soon = whenLabel(ev.date);
              return (
                <Card key={ev.id} testID={`event-${ev.id}`} style={{ borderLeftWidth: 3, borderLeftColor: colors.brand }}>
                  <View style={{ flexDirection: "row", alignItems: "flex-start", gap: 10 }}>
                    <View style={{ flex: 1 }}>
                      <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <AppText variant="h3" style={{ fontSize: 16 }}>{ev.title}</AppText>
                        {soon ? (
                          <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 2 }}>
                            <AppText style={{ fontFamily: font.displaySemi, fontSize: 10, color: colors.brand }}>{soon}</AppText>
                          </View>
                        ) : null}
                      </View>
                      <AppText variant="small" style={{ color: colors.subtle, marginTop: 3 }}>
                        {prettyDate(ev.date)}{ev.time_label ? ` · ${ev.time_label}` : ""}
                      </AppText>
                      {ev.location ? (
                        <View style={{ flexDirection: "row", alignItems: "center", gap: 5, marginTop: 3 }}>
                          <Ionicons name="location-outline" size={13} color={colors.faint} />
                          <AppText variant="small" style={{ color: colors.faint }}>{ev.location}</AppText>
                        </View>
                      ) : null}
                    </View>
                    <Pressable testID={`event-edit-${ev.id}`} onPress={() => startEdit(ev)} hitSlop={8}>
                      <Feather name="edit-2" size={17} color={colors.faint} />
                    </Pressable>
                    <Pressable testID={`event-delete-${ev.id}`} onPress={() => remove(ev)} hitSlop={8}>
                      <Feather name="trash-2" size={17} color={colors.error} />
                    </Pressable>
                  </View>
                  {ev.body ? (
                    <AppText variant="body" style={{ marginTop: space.sm }}>{ev.body}</AppText>
                  ) : null}
                </Card>
              );
            })}
          </>
        )}

        {past.length ? (
          <>
            <AppText variant="label" style={{ marginTop: space.md }}>Been and gone</AppText>
            {past.slice(0, 10).map((ev: any) => (
              <Card key={ev.id} testID={`past-event-${ev.id}`} style={{ opacity: 0.6 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <View style={{ flex: 1 }}>
                    <AppText variant="body" style={{ color: colors.onSurface }}>{ev.title}</AppText>
                    <AppText variant="small" style={{ color: colors.faint }}>{prettyDate(ev.date)}</AppText>
                  </View>
                  <Pressable testID={`past-delete-${ev.id}`} onPress={() => remove(ev)} hitSlop={8}>
                    <Feather name="trash-2" size={16} color={colors.faint} />
                  </Pressable>
                </View>
              </Card>
            ))}
            <AppText variant="small" style={{ color: colors.faint }}>
              Past events are hidden from members automatically — this list is only here so
              you can tidy them up.
            </AppText>
          </>
        ) : null}
      </ScrollView>

      <Modal visible={open} transparent animationType="slide" onRequestClose={() => setOpen(false)}>
        <Pressable style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }} onPress={() => setOpen(false)}>
          <Pressable style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 40 : space.lg, borderTopWidth: 1, borderColor: colors.border }}>
            <ScrollView keyboardShouldPersistTaps="handled" style={{ maxHeight: 460 }}>
              <AppText variant="h3">{editing ? "Edit event" : "New event"}</AppText>
              <AppText variant="small" style={{ color: colors.faint, marginTop: 4 }}>
                Members see this on their home screen the moment you save it.
              </AppText>

              {field("Title", "title", "HYROX simulation morning")}
              {field("Date", "date", "2026-10-12")}
              {field("Time", "time_label", "9am - 11am")}
              {field("Location", "location", "Hyperfit Mitcham")}
              {field("Details", "body", "What to bring, who it's for…", true)}

              {error ? (
                <AppText variant="small" style={{ color: colors.error, marginTop: space.md }}>{error}</AppText>
              ) : null}

              <Button title={editing ? "Save changes" : "Post event"} icon="check"
                onPress={save} loading={saving} disabled={!form.title.trim()}
                testID="event-save" style={{ marginTop: space.lg }} />
              <Pressable onPress={() => setOpen(false)} style={{ paddingVertical: 14, alignItems: "center" }}>
                <AppText variant="body" style={{ color: colors.faint }}>Cancel</AppText>
              </Pressable>
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

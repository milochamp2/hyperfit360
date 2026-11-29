import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Modal, TextInput, Platform, Alert, Image } from "react-native";
import { useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, EmptyState, ChipRow } from "@/src/ui";
import { UpdateCard } from "@/src/community-feed";
import { colors, space, radius, font } from "@/src/theme";
import { pickAndUpload } from "@/src/upload";

const BLANK = { title: "", date: "", time_label: "", location: "", body: "", photo_url: "" };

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
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [photosOn, setPhotosOn] = useState(true);
  const [tab, setTab] = useState<"updates" | "events">("updates");
  const [feed, setFeed] = useState<any>(null);
  const [stamp, setStamp] = useState(0);
  // The update composer: separate from the event form, which has its own fields.
  const [post, setPost] = useState({ body: "", photo_url: "" });
  const [postEditing, setPostEditing] = useState<string | null>(null);
  const [postOpen, setPostOpen] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get("/community/events?include_past=true")); }
    catch { setData({ events: [], past: [] }); }
    try { setFeed(await api.get("/community/posts")); }
    catch { setFeed({ posts: [] }); }
    setStamp((n) => n + 1);
    // Say photos are unavailable up front rather than after someone has gone
    // and chosen one from their library.
    try { setPhotosOn(!!(await api.get("/media/status")).configured); }
    catch { setPhotosOn(false); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const startNew = () => { setForm(BLANK); setEditing(null); setError(null); setOpen(true); };
  const startPost = () => { setPost({ body: "", photo_url: "" }); setPostEditing(null); setError(null); setPostOpen(true); };
  const editPost = (p: any) => {
    setPost({ body: p.body || "", photo_url: p.photo_url || "" });
    setPostEditing(p.id); setError(null); setPostOpen(true);
  };

  const savePost = async () => {
    if ((!post.body.trim() && !post.photo_url) || saving) return;
    setSaving(true); setError(null);
    try {
      if (postEditing) await api.patch(`/community/posts/${postEditing}`, post);
      else await api.post("/community/posts", { body: post.body, photo_url: post.photo_url || null });
      setPostOpen(false); setPostEditing(null);
      await load();
    } catch (e: any) {
      setError(e?.message || "That update could not be posted.");
    } finally { setSaving(false); }
  };

  const attachPostPhoto = async () => {
    if (uploading) return;
    setUploading(true); setError(null);
    try {
      const url = await pickAndUpload("event");
      if (url) setPost((f) => ({ ...f, photo_url: url }));
    } catch (e: any) {
      setError(e?.message || "That photo could not be added.");
    } finally { setUploading(false); }
  };
  const startEdit = (ev: any) => {
    setForm({
      title: ev.title || "", date: ev.date || "", time_label: ev.time_label || "",
      location: ev.location || "", body: ev.body || "", photo_url: ev.photo_url || "",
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
      else await api.post("/community/events", { ...form, photo_url: form.photo_url || null });
      setOpen(false); setForm(BLANK); setEditing(null);
      await load();
    } catch (e: any) {
      setError(e?.message || "That event could not be saved.");
    } finally { setSaving(false); }
  };

  const attachPhoto = async () => {
    if (uploading) return;
    setUploading(true); setError(null);
    try {
      const url = await pickAndUpload("event");
      if (url) setForm((f: any) => ({ ...f, photo_url: url }));
    } catch (e: any) {
      setError(e?.message || "That photo could not be added.");
    } finally { setUploading(false); }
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

  if (!data || !feed) return <Loading testID="events-loading" />;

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
        title="Community"
        subtitle={tab === "updates" ? "Members can react and comment, not post" : "Shown on every member's dashboard"}
        right={
          <Pressable onPress={tab === "updates" ? startPost : startNew}
            testID={tab === "updates" ? "update-new" : "event-new"} hitSlop={10}>
            <Ionicons name="add-circle" size={26} color={colors.brand} />
          </Pressable>
        }
      />
      <View style={{ paddingTop: space.sm }}>
        <ChipRow testIDPrefix="coach-community-tab" value={tab} onChange={setTab}
          items={[{ value: "updates", label: "Updates" }, { value: "events", label: "Events" }]} />
      </View>
      <ScrollView
        keyboardShouldPersistTaps="handled"
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.brand}
          onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}
      >
        {tab === "updates" ? (
          <>
            <Button title="Post an update" icon="edit-3" onPress={startPost} testID="update-compose" />
            {feed.posts.length === 0 ? (
              <EmptyState testID="updates-empty" icon="message-circle" title="No updates yet"
                subtitle="Post news, wins, reminders or photos. Every member sees it in their Community tab." />
            ) : feed.posts.map((p: any) => (
              <UpdateCard key={`${p.id}:${stamp}`} post={p} staff onEdit={editPost} onChanged={load} />
            ))}
          </>
        ) : null}

        {tab !== "events" ? null : upcoming.length === 0 ? (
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
                  {ev.photo_url ? (
                    <Image
                      testID={`event-photo-${ev.id}`}
                      source={{ uri: ev.photo_thumb || ev.photo_url }}
                      style={{ width: "100%", height: 130, borderRadius: radius.md, marginTop: space.sm, backgroundColor: colors.panel2 }}
                      resizeMode="cover"
                    />
                  ) : null}
                  {ev.body ? (
                    <AppText variant="body" style={{ marginTop: space.sm }}>{ev.body}</AppText>
                  ) : null}
                </Card>
              );
            })}
          </>
        )}

        {tab === "events" && past.length ? (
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

              <View style={{ marginTop: space.md }}>
                <AppText variant="label">Photo</AppText>
                {form.photo_url ? (
                  <View style={{ marginTop: 6 }}>
                    <Image
                      testID="event-photo-preview"
                      source={{ uri: form.photo_url }}
                      style={{ width: "100%", height: 150, borderRadius: radius.md, backgroundColor: colors.panel2 }}
                      resizeMode="cover"
                    />
                    <View style={{ flexDirection: "row", gap: 10, marginTop: 8 }}>
                      <Pressable testID="event-photo-replace" onPress={attachPhoto} disabled={uploading}
                        style={{ flex: 1, alignItems: "center", paddingVertical: 9, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, opacity: uploading ? 0.5 : 1 }}>
                        <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.subtle }}>Replace</AppText>
                      </Pressable>
                      <Pressable testID="event-photo-clear" onPress={() => setForm((f: any) => ({ ...f, photo_url: "" }))}
                        style={{ flex: 1, alignItems: "center", paddingVertical: 9, borderRadius: radius.md, borderWidth: 1, borderColor: colors.error }}>
                        <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.error }}>Remove</AppText>
                      </Pressable>
                    </View>
                  </View>
                ) : !photosOn ? (
                  <View testID="event-photos-off"
                    style={{ marginTop: 6, padding: space.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.panel2 }}>
                    <AppText variant="small" style={{ color: colors.warning }}>
                      Photo uploads aren't switched on for this server yet. You can still post
                      the event — add the photo once it's configured.
                    </AppText>
                  </View>
                ) : (
                  <Pressable testID="event-photo-add" onPress={attachPhoto} disabled={uploading}
                    style={{ marginTop: 6, height: 96, borderRadius: radius.md, borderWidth: 1, borderStyle: "dashed", borderColor: colors.border, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center", gap: 6, opacity: uploading ? 0.5 : 1 }}>
                    <Ionicons name={uploading ? "hourglass-outline" : "image-outline"} size={22} color={colors.faint} />
                    <AppText variant="small" style={{ color: colors.faint }}>
                      {uploading ? "Uploading…" : "Add a photo (optional)"}
                    </AppText>
                  </Pressable>
                )}
              </View>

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

      <Modal visible={postOpen} transparent animationType="slide" onRequestClose={() => setPostOpen(false)}>
        <Pressable style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }} onPress={() => setPostOpen(false)}>
          <Pressable style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 40 : space.lg, borderTopWidth: 1, borderColor: colors.border }}>
            <ScrollView keyboardShouldPersistTaps="handled" style={{ maxHeight: 520 }}>
              <AppText variant="h3">{postEditing ? "Edit update" : "New update"}</AppText>
              <AppText variant="small" style={{ color: colors.faint, marginTop: 4 }}>
                Every member sees this in Community. They can react and comment.
              </AppText>

              <TextInput
                testID="update-body"
                value={post.body}
                onChangeText={(t) => setPost((f) => ({ ...f, body: t }))}
                placeholder="Club news, a member shout-out, a reminder…"
                placeholderTextColor={colors.faint}
                multiline
                maxLength={2000}
                style={{
                  marginTop: space.md, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border,
                  borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 10, color: colors.onSurface,
                  fontFamily: font.body, fontSize: 15, minHeight: 120, textAlignVertical: "top",
                }}
              />

              <View style={{ marginTop: space.md }}>
                {post.photo_url ? (
                  <View>
                    <Image testID="update-photo-preview" source={{ uri: post.photo_url }} resizeMode="cover"
                      style={{ width: "100%", height: 170, borderRadius: radius.md, backgroundColor: colors.panel2 }} />
                    <Pressable testID="update-photo-clear" onPress={() => setPost((f) => ({ ...f, photo_url: "" }))}
                      style={{ alignItems: "center", paddingVertical: 9, marginTop: 8, borderRadius: radius.md, borderWidth: 1, borderColor: colors.error }}>
                      <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.error }}>Remove photo</AppText>
                    </Pressable>
                  </View>
                ) : photosOn ? (
                  <Pressable testID="update-photo-add" onPress={attachPostPhoto} disabled={uploading}
                    style={{ flexDirection: "row", gap: 8, alignItems: "center", justifyContent: "center", paddingVertical: 12, borderRadius: radius.md, borderWidth: 1, borderStyle: "dashed", borderColor: colors.border, backgroundColor: colors.panel2, opacity: uploading ? 0.5 : 1 }}>
                    <Ionicons name={uploading ? "hourglass-outline" : "image-outline"} size={18} color={colors.faint} />
                    <AppText variant="small" style={{ color: colors.faint }}>{uploading ? "Uploading…" : "Add a photo (optional)"}</AppText>
                  </Pressable>
                ) : (
                  <AppText variant="small" style={{ color: colors.warning }}>
                    Photo uploads are not switched on for this server yet, so this update will be text only.
                  </AppText>
                )}
              </View>

              {error ? (
                <AppText variant="small" style={{ color: colors.error, marginTop: space.md }}>{error}</AppText>
              ) : null}

              <Button title={postEditing ? "Save changes" : "Post update"} icon="send"
                onPress={savePost} loading={saving} disabled={!post.body.trim() && !post.photo_url}
                testID="update-save" style={{ marginTop: space.lg }} />
              <Pressable onPress={() => setPostOpen(false)} style={{ paddingVertical: 14, alignItems: "center" }}>
                <AppText variant="body" style={{ color: colors.faint }}>Cancel</AppText>
              </Pressable>
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

import { useCallback, useEffect, useRef, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform, Modal, Image, Alert } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { pickAndUpload } from "@/src/upload";

const QUICK_EMOJIS = ["🔥", "💪", "👏", "❤️", "😂", "🙌", "👍", "🎉"];

// Plain words, not policy language - people pick the honest one faster.
const REPORT_REASONS: { key: string; label: string }[] = [
  { key: "harassment", label: "Bullying or harassment" },
  { key: "nudity", label: "Nudity or sexual content" },
  { key: "violence", label: "Violence or threats" },
  { key: "spam", label: "Spam or a scam" },
  { key: "other", label: "Something else" },
];

function initials(name: string) {
  return (name || "?").split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
}
function timeLabel(iso: string) {
  try { return new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }); }
  catch { return ""; }
}

// Highlight @all / @everyone and any @Name that matches a mentioned person.
function MessageText({ text, mine, names }: { text: string; mine: boolean; names: string[] }) {
  const known = new Set((names || []).map((n) => n.toLowerCase()));
  const parts = text.split(/(@\w+)/g);
  const base = mine ? colors.onBrand : colors.onSurface;
  return (
    <AppText style={{ fontFamily: font.body, fontSize: 15, lineHeight: 21, color: base }}>
      {parts.map((p, i) => {
        const tag = p.startsWith("@") ? p.slice(1).toLowerCase() : "";
        const isMention = tag === "all" || tag === "everyone" || known.has(tag);
        return (
          <AppText key={i} style={{ color: isMention ? (mine ? colors.onBrand : colors.brand) : base, fontFamily: isMention ? font.displaySemi : font.body }}>{p}</AppText>
        );
      })}
    </AppText>
  );
}

export function CommunityRoom({ onBack }: { onBack?: () => void }) {
  const [data, setData] = useState<any>(null);
  const [members, setMembers] = useState<any[]>([]);
  const [text, setText] = useState("");
  const [pendingMentions, setPendingMentions] = useState<any[]>([]);
  const [sending, setSending] = useState(false);
  const [reactTarget, setReactTarget] = useState<string | null>(null);
  const [moderate, setModerate] = useState<any>(null);
  const [reportTarget, setReportTarget] = useState<any>(null);
  const [photo, setPhoto] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [customMode, setCustomMode] = useState(false);
  const [customEmoji, setCustomEmoji] = useState("");
  const [showMention, setShowMention] = useState(false);
  const [events, setEvents] = useState<any[]>([]);
  const [eventModal, setEventModal] = useState(false);
  const [evForm, setEvForm] = useState({ title: "", date: "", body: "" });
  const [evSaving, setEvSaving] = useState(false);
  const scrollRef = useRef<ScrollView>(null);
  const meRef = useRef<string>("");

  const loadEvents = useCallback(async () => {
    try { const r = await api.get("/community/events"); setEvents(r.events || []); } catch {}
  }, []);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/community/messages");
      meRef.current = d.me;
      setData(d);
    } catch {}
  }, []);

  useFocusEffect(useCallback(() => {
    load();
    loadEvents();
    api.post("/community/seen", {}).catch(() => {});
    api.get("/community/members").then((r) => setMembers(r.members || [])).catch(() => {});
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, [load, loadEvents]));

  const addEvent = async () => {
    if (!evForm.title.trim() || evSaving) return;
    setEvSaving(true);
    try {
      await api.post("/community/events", { title: evForm.title.trim(), date: evForm.date.trim(), body: evForm.body.trim() });
      setEvForm({ title: "", date: "", body: "" });
      setEventModal(false);
      await loadEvents();
    } catch {} finally { setEvSaving(false); }
  };
  const removeEvent = async (id: string) => {
    try { await api.del(`/community/events/${id}`); setEvents((e) => e.filter((x) => x.id !== id)); } catch {}
  };

  useEffect(() => {
    const id = setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 100);
    return () => clearTimeout(id);
  }, [data?.messages?.length]);

  const send = async () => {
    const msg = text.trim();
    if (!msg || sending) return;
    const low = msg.toLowerCase();
    const ids = pendingMentions.filter((p) => low.includes(`@${p.first_name.toLowerCase()}`)).map((p) => p.id);
    const attached = photo;
    setText(""); setPendingMentions([]); setPhoto(null);
    setSending(true);
    try {
      const res = await api.post("/community/messages", { text: msg, mention_ids: ids, photo_url: attached });
      setData((d: any) => ({ ...d, messages: [...(d?.messages || []), res.message] }));
    } catch (e: any) {
      // Put the message back rather than silently eating what they typed.
      setText(msg); setPhoto(attached);
      Alert.alert("Not sent", e?.message || "That message could not be posted.");
    } finally { setSending(false); }
  };

  // The picker and the upload both happen here, so by send time the photo is
  // already hosted and posting is just one more field on the message.
  const attachPhoto = async () => {
    if (uploading) return;
    setUploading(true);
    try {
      const url = await pickAndUpload("community");
      if (url) setPhoto(url);
    } catch (e: any) {
      Alert.alert("Photo", e?.message || "That photo could not be added.");
    } finally { setUploading(false); }
  };

  const react = async (mid: string, emoji: string) => {
    if (Platform.OS !== "web") Haptics.selectionAsync().catch(() => {});
    setReactTarget(null); setCustomMode(false); setCustomEmoji("");
    try {
      const res = await api.post(`/community/messages/${mid}/react`, { emoji });
      setData((d: any) => ({ ...d, messages: d.messages.map((m: any) => m.id === mid ? { ...m, reactions: res.reactions } : m) }));
    } catch {}
  };

  const togglePin = async (m: any) => {
    setModerate(null);
    try { await api.post(`/community/messages/${m.id}/pin`, {}); await load(); } catch {}
  };
  const removeMsg = async (m: any) => {
    setModerate(null);
    try {
      await api.del(`/community/messages/${m.id}`);
      setData((d: any) => ({ ...d, messages: d.messages.filter((x: any) => x.id !== m.id), pinned: d.pinned?.id === m.id ? null : d.pinned }));
    } catch {}
  };

  const submitReport = async (reason: string) => {
    const m = reportTarget;
    setReportTarget(null);
    if (!m) return;
    // Gone from their feed immediately - the server hides it for this reporter,
    // and waiting for the next poll would look like nothing happened.
    setData((d: any) => ({ ...d, messages: d.messages.filter((x: any) => x.id !== m.id) }));
    try {
      await api.post(`/community/messages/${m.id}/report`, { reason });
      Alert.alert("Reported", "Thanks — a coach will review this. You won't see the post again.");
    } catch (e: any) {
      Alert.alert("Report", e?.message || "That report could not be sent.");
      await load();
    }
  };

  const blockAuthor = (m: any) => {
    setModerate(null);
    Alert.alert(
      `Block ${m.author_name || "this member"}?`,
      "You won't see their posts in the community. You can undo this in your profile.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Block", style: "destructive",
          onPress: async () => {
            try {
              await api.post("/member/block", { member_id: m.author_id });
              await load();
            } catch (e: any) {
              Alert.alert("Block", e?.message || "That member could not be blocked.");
            }
          },
        },
      ],
    );
  };

  const pickMention = (person: any) => {
    setShowMention(false);
    setText((t) => `${t}${t && !t.endsWith(" ") ? " " : ""}@${person.first_name} `);
    setPendingMentions((p) => (p.find((x) => x.id === person.id) ? p : [...p, person]));
  };

  if (!data) return <Loading testID="community-loading" />;
  const me = meRef.current;
  const isStaff = data.is_staff;
  const msgs = data.messages || [];

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="community-screen">
      <Header
        title="Community" subtitle="Members & coaches · one room" onBack={onBack}
        right={
          <View style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
            <Ionicons name="people" size={13} color={colors.brand} />
            <AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 11 }}>ALL</AppText>
          </View>
        }
      />

      {data.pinned ? (
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: colors.brandDim, paddingHorizontal: space.lg, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.border }} testID="pinned-bar">
          <Ionicons name="bookmark" size={14} color={colors.brand} />
          <AppText variant="small" style={{ color: colors.onSurface, flex: 1 }} numberOfLines={1}>
            <AppText style={{ fontFamily: font.displaySemi, color: colors.brand }}>{data.pinned.author_name}: </AppText>
            {data.pinned.text}
          </AppText>
        </View>
      ) : null}

      {/* Events section */}
      {(events.length > 0 || isStaff) ? (
        <View style={{ borderBottomWidth: 1, borderBottomColor: colors.border, paddingVertical: 10 }} testID="community-events">
          <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", paddingHorizontal: space.lg, marginBottom: events.length ? 8 : 0 }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              <Ionicons name="megaphone" size={14} color={colors.brand} />
              <AppText style={{ fontFamily: font.displaySemi, fontSize: 12, color: colors.brand, letterSpacing: 0.5 }}>UPCOMING EVENTS</AppText>
            </View>
            {isStaff ? (
              <Pressable testID="community-add-event" onPress={() => setEventModal(true)} style={{ flexDirection: "row", alignItems: "center", gap: 4 }}>
                <Ionicons name="add-circle" size={16} color={colors.brand} />
                <AppText style={{ color: colors.brand, fontFamily: font.displayMed, fontSize: 12 }}>Add</AppText>
              </Pressable>
            ) : null}
          </View>
          {events.length ? (
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ paddingHorizontal: space.lg, gap: 10 }}>
              {events.map((ev) => (
                <View key={ev.id} testID={`event-${ev.id}`} style={{ width: 230, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: 12 }}>
                  <View style={{ flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between" }}>
                    <AppText variant="h3" style={{ fontSize: 15, flex: 1 }} numberOfLines={2}>{ev.title}</AppText>
                    {isStaff ? (
                      <Pressable testID={`event-del-${ev.id}`} onPress={() => removeEvent(ev.id)} hitSlop={8}>
                        <Ionicons name="close-circle" size={18} color={colors.faint} />
                      </Pressable>
                    ) : null}
                  </View>
                  {ev.date ? <AppText variant="small" style={{ color: colors.brand, marginTop: 2 }}>{ev.date}</AppText> : null}
                  {ev.body ? <AppText variant="small" style={{ marginTop: 4 }} numberOfLines={3}>{ev.body}</AppText> : null}
                </View>
              ))}
            </ScrollView>
          ) : (
            <AppText variant="small" style={{ paddingHorizontal: space.lg, color: colors.faint }}>No events yet — tap Add to post one.</AppText>
          )}
        </View>
      ) : null}

      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : "height"} keyboardVerticalOffset={90}>
        <ScrollView ref={scrollRef} contentContainerStyle={{ padding: space.lg, gap: 14, paddingBottom: space.md, flexGrow: 1 }}>
          {msgs.length === 0 ? (
            <View style={{ flex: 1, alignItems: "center", justifyContent: "center", gap: 10 }}>
              <View style={{ width: 64, height: 64, borderRadius: 32, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="chatbubbles" size={30} color={colors.brand} />
              </View>
              <AppText variant="h3" style={{ marginTop: 8 }}>Start the conversation</AppText>
              <AppText variant="small" style={{ textAlign: "center" }}>Say hi, tag a teammate with @, or type @everyone to notify the club.</AppText>
            </View>
          ) : null}

          {msgs.map((m: any) => {
            const mine = m.author_id === me;
            const reactions = m.reactions || {};
            const emojis = Object.keys(reactions).filter((e) => (reactions[e] || []).length > 0);
            return (
              <View key={m.id} style={{ flexDirection: "row", gap: 8, alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "88%" }}>
                {!mine ? (
                  <View style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: m.is_staff ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center", marginTop: 2 }}>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 12, color: m.is_staff ? colors.onBrand : colors.subtle }}>{initials(m.author_name)}</AppText>
                  </View>
                ) : null}
                <View style={{ flexShrink: 1 }}>
                  {!mine ? (
                    <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginBottom: 3, marginLeft: 4 }}>
                      <AppText variant="small" style={{ color: colors.onSurface, fontFamily: font.displayMed }}>{m.author_name}</AppText>
                      {m.is_staff ? (
                        <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 6, paddingVertical: 1 }}>
                          <AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 9 }}>{m.author_role === "admin" ? "ADMIN" : "COACH"}</AppText>
                        </View>
                      ) : null}
                    </View>
                  ) : null}

                  {(m.mentions_all || m.pinned) ? (
                    <View style={{ flexDirection: "row", alignItems: "center", gap: 5, marginBottom: 4, alignSelf: mine ? "flex-end" : "flex-start" }}>
                      {m.mentions_all ? <><Ionicons name="megaphone" size={12} color={colors.warning} /><AppText style={{ fontFamily: font.displaySemi, fontSize: 10, color: colors.warning, letterSpacing: 0.4 }}>ANNOUNCEMENT · EVERYONE</AppText></> : null}
                      {m.pinned ? <><Ionicons name="bookmark" size={12} color={colors.brand} /><AppText style={{ fontFamily: font.displaySemi, fontSize: 10, color: colors.brand, letterSpacing: 0.4 }}>PINNED</AppText></> : null}
                    </View>
                  ) : null}

                  <Pressable
                    onLongPress={() => setModerate(m)}
                    delayLongPress={250} testID={`msg-${m.id}`}
                    style={{
                      backgroundColor: mine ? colors.brand : colors.panel,
                      borderWidth: m.mentions_all ? 1.5 : m.pinned ? 1.5 : mine ? 0 : 1,
                      borderColor: m.mentions_all ? colors.warning : m.pinned ? colors.brand : colors.border,
                      borderRadius: radius.lg, borderBottomRightRadius: mine ? 3 : radius.lg,
                      borderBottomLeftRadius: mine ? radius.lg : 3, paddingHorizontal: 14, paddingVertical: 9,
                    }}>
                    {m.photo_url ? (
                      <Image
                        testID={`msg-photo-${m.id}`}
                        source={{ uri: m.photo_thumb || m.photo_url }}
                        style={{ width: 210, height: 210, borderRadius: radius.md, marginBottom: m.text ? 8 : 0, backgroundColor: colors.panel2 }}
                        resizeMode="cover"
                      />
                    ) : null}
                    <MessageText text={m.text} mine={mine} names={m.mention_names || []} />
                  </Pressable>

                  <View style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 6, marginTop: 5, alignSelf: mine ? "flex-end" : "flex-start" }}>
                    {emojis.map((e) => {
                      const users = reactions[e] || [];
                      const reacted = users.includes(me);
                      return (
                        <Pressable key={e} testID={`reaction-${m.id}-${e}`} onPress={() => react(m.id, e)}
                          style={{ flexDirection: "row", alignItems: "center", gap: 3, backgroundColor: reacted ? colors.brandDim : colors.panel2, borderWidth: 1, borderColor: reacted ? colors.brand : colors.border, borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 3 }}>
                          <AppText style={{ fontSize: 13 }}>{e}</AppText>
                          <AppText style={{ fontFamily: font.displaySemi, fontSize: 11, color: reacted ? colors.brand : colors.subtle }}>{users.length}</AppText>
                        </Pressable>
                      );
                    })}
                    <Pressable testID={`react-add-${m.id}`} onPress={() => setReactTarget(m.id)} hitSlop={6}
                      style={{ width: 26, height: 22, borderRadius: radius.pill, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" }}>
                      <Ionicons name="happy-outline" size={13} color={colors.faint} />
                    </Pressable>
                    {/* Everyone gets this now - it is where report and block live. */}
                    <Pressable testID={`more-${m.id}`} onPress={() => setModerate(m)} hitSlop={6}
                      style={{ width: 26, height: 22, borderRadius: radius.pill, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" }}>
                      <Ionicons name="ellipsis-horizontal" size={13} color={colors.faint} />
                    </Pressable>
                  </View>

                  <AppText variant="small" style={{ fontSize: 10, color: colors.faint, marginTop: 3, alignSelf: mine ? "flex-end" : "flex-start", marginHorizontal: 4 }}>{timeLabel(m.created_at)}</AppText>
                </View>
              </View>
            );
          })}
        </ScrollView>

        {/* quick mention chips */}
        <View style={{ flexDirection: "row", gap: 8, paddingHorizontal: space.md, paddingTop: 6 }}>
          <Pressable testID="mention-person" onPress={() => setShowMention(true)}
            style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.brandDim, borderWidth: 1, borderColor: colors.brand + "66", borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
            <Ionicons name="at" size={14} color={colors.brand} />
            <AppText style={{ color: colors.brand, fontFamily: font.displayMed, fontSize: 11 }}>Mention</AppText>
          </Pressable>
          <Pressable testID="mention-all-chip" onPress={() => setText((t) => (t.toLowerCase().includes("@everyone") ? t : `@everyone ${t}`))}
            style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.warning + "22", borderWidth: 1, borderColor: colors.warning + "66", borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
            <Ionicons name="megaphone-outline" size={13} color={colors.warning} />
            <AppText style={{ color: colors.warning, fontFamily: font.displayMed, fontSize: 11 }}>Notify @everyone</AppText>
          </Pressable>
        </View>

        {photo ? (
          <View testID="community-photo-preview" style={{ paddingHorizontal: space.md, paddingTop: 8 }}>
            <View style={{ width: 84, height: 84 }}>
              <Image source={{ uri: photo }} style={{ width: 84, height: 84, borderRadius: radius.md, backgroundColor: colors.panel2 }} />
              <Pressable testID="community-photo-clear" onPress={() => setPhoto(null)} hitSlop={8}
                style={{ position: "absolute", top: 0, right: 0, width: 24, height: 24, borderRadius: 12, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="close" size={14} color={colors.onSurface} />
              </Pressable>
            </View>
          </View>
        ) : null}

        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, padding: space.md, paddingTop: 8, paddingBottom: Platform.OS === "ios" ? 28 : 14, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
          {data.can_post_photos ? (
            <Pressable testID="community-attach" onPress={attachPhoto} disabled={uploading}
              style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center", opacity: uploading ? 0.5 : 1 }}>
              <Ionicons name={uploading ? "hourglass-outline" : "image-outline"} size={20} color={colors.faint} />
            </Pressable>
          ) : null}
          <TextInput
            testID="community-input" value={text} onChangeText={setText}
            placeholder="Message the community…" placeholderTextColor={colors.faint} multiline
            style={{ flex: 1, maxHeight: 120, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, paddingHorizontal: 14, paddingVertical: 10, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
          />
          <Pressable testID="community-send" onPress={send} disabled={!text.trim() || sending} style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: text.trim() && !sending ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="send" size={20} color={text.trim() && !sending ? colors.onBrand : colors.faint} />
          </Pressable>
        </View>
      </KeyboardAvoidingView>

      {/* Reaction picker */}
      <Modal visible={!!reactTarget} transparent animationType="fade" onRequestClose={() => { setReactTarget(null); setCustomMode(false); }}>
        <Pressable style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }} onPress={() => { setReactTarget(null); setCustomMode(false); }}>
          <Pressable style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, padding: space.xl, paddingBottom: Platform.OS === "ios" ? 40 : space.xl, borderTopWidth: 1, borderColor: colors.border }}>
            <AppText variant="label" style={{ marginBottom: space.md }}>React</AppText>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 12 }}>
              {QUICK_EMOJIS.map((e) => (
                <Pressable key={e} testID={`pick-${e}`} onPress={() => react(reactTarget as string, e)}
                  style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" }}>
                  <AppText style={{ fontSize: 26 }}>{e}</AppText>
                </Pressable>
              ))}
              <Pressable testID="pick-custom" onPress={() => setCustomMode(true)}
                style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: colors.brandDim, borderWidth: 1, borderColor: colors.brand, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="add" size={26} color={colors.brand} />
              </Pressable>
            </View>
            {customMode ? (
              <View style={{ flexDirection: "row", gap: 10, marginTop: space.lg, alignItems: "center" }}>
                <TextInput
                  testID="custom-emoji-input" value={customEmoji} onChangeText={setCustomEmoji} autoFocus
                  placeholder="Type any emoji 🎯" placeholderTextColor={colors.faint} maxLength={8}
                  style={{ flex: 1, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 12, color: colors.onSurface, fontSize: 20, textAlign: "center" }}
                />
                <Pressable testID="custom-emoji-send" onPress={() => customEmoji.trim() && react(reactTarget as string, customEmoji.trim())}
                  style={{ width: 48, height: 48, borderRadius: 24, backgroundColor: customEmoji.trim() ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center" }}>
                  <Ionicons name="checkmark" size={22} color={customEmoji.trim() ? colors.onBrand : colors.faint} />
                </Pressable>
              </View>
            ) : null}
          </Pressable>
        </Pressable>
      </Modal>

      {/* Add event modal */}
      <Modal visible={eventModal} transparent animationType="fade" onRequestClose={() => setEventModal(false)}>
        <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.7)", justifyContent: "center", padding: space.xl }}>
          <View style={{ backgroundColor: colors.panel, borderRadius: radius.xl, padding: space.xl, borderWidth: 1, borderColor: colors.border }}>
            <AppText variant="h2">New event</AppText>
            <AppText variant="small" style={{ marginTop: 4, marginBottom: space.lg }}>Post an upcoming event for the community.</AppText>
            <TextInput
              testID="event-title" value={evForm.title} onChangeText={(v) => setEvForm((f) => ({ ...f, title: v }))}
              placeholder="Event title" placeholderTextColor={colors.faint}
              style={{ backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 12, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
            />
            <TextInput
              testID="event-date" value={evForm.date} onChangeText={(v) => setEvForm((f) => ({ ...f, date: v }))}
              placeholder="When (e.g. Sat 12 Jul · 9am)" placeholderTextColor={colors.faint}
              style={{ backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 12, color: colors.onSurface, fontFamily: font.body, fontSize: 15, marginTop: space.sm }}
            />
            <TextInput
              testID="event-body" value={evForm.body} onChangeText={(v) => setEvForm((f) => ({ ...f, body: v }))}
              placeholder="Details (optional)" placeholderTextColor={colors.faint} multiline
              style={{ backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 12, color: colors.onSurface, fontFamily: font.body, fontSize: 15, marginTop: space.sm, minHeight: 70, textAlignVertical: "top" }}
            />
            <Pressable testID="event-save" onPress={addEvent} disabled={!evForm.title.trim() || evSaving}
              style={{ backgroundColor: evForm.title.trim() ? colors.brand : colors.panel2, borderRadius: radius.md, paddingVertical: 13, alignItems: "center", marginTop: space.lg }}>
              <AppText style={{ color: evForm.title.trim() ? colors.onBrand : colors.faint, fontFamily: font.displaySemi }}>{evSaving ? "Posting…" : "Post event"}</AppText>
            </Pressable>
            <Pressable onPress={() => setEventModal(false)} style={{ paddingVertical: 12, alignItems: "center" }}>
              <AppText variant="small" style={{ color: colors.subtle }}>Cancel</AppText>
            </Pressable>
          </View>
        </View>
      </Modal>

      {/* Report reasons */}
      <Modal visible={!!reportTarget} transparent animationType="fade" onRequestClose={() => setReportTarget(null)}>
        <Pressable style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }} onPress={() => setReportTarget(null)}>
          <Pressable style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 40 : space.lg, borderTopWidth: 1, borderColor: colors.border }}>
            <AppText variant="label">Report this message</AppText>
            <AppText variant="small" style={{ color: colors.faint, marginTop: 4, marginBottom: 6, lineHeight: 18 }}>
              A coach reviews reports within 24 hours. The post disappears from your feed straight away.
            </AppText>
            {REPORT_REASONS.map((r) => (
              <Pressable key={r.key} testID={`report-${r.key}`} onPress={() => submitReport(r.key)}
                style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, borderTopWidth: 1, borderTopColor: colors.border }}>
                <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{r.label}</AppText>
                <Ionicons name="chevron-forward" size={16} color={colors.faint} />
              </Pressable>
            ))}
            <Pressable testID="report-cancel" onPress={() => setReportTarget(null)} style={{ paddingVertical: 14, alignItems: "center" }}>
              <AppText variant="body" style={{ color: colors.faint }}>Cancel</AppText>
            </Pressable>
          </Pressable>
        </Pressable>
      </Modal>

      {/* Moderation sheet */}
      <Modal visible={!!moderate} transparent animationType="fade" onRequestClose={() => setModerate(null)}>
        <Pressable style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }} onPress={() => setModerate(null)}>
          <Pressable style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, padding: space.lg, paddingBottom: Platform.OS === "ios" ? 40 : space.lg, borderTopWidth: 1, borderColor: colors.border, gap: 4 }}>
            <AppText variant="label" style={{ marginBottom: 6 }}>Message options</AppText>
            <Pressable testID="mod-react" onPress={() => { const id = moderate.id; setModerate(null); setReactTarget(id); }} style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14 }}>
              <Ionicons name="happy-outline" size={20} color={colors.onSurface} /><AppText variant="body" style={{ color: colors.onSurface }}>React</AppText>
            </Pressable>
            {isStaff ? (
              <Pressable testID="mod-pin" onPress={() => togglePin(moderate)} style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, borderTopWidth: 1, borderTopColor: colors.border }}>
                <Ionicons name={moderate?.pinned ? "bookmark" : "bookmark-outline"} size={20} color={colors.brand} /><AppText variant="body" style={{ color: colors.onSurface }}>{moderate?.pinned ? "Unpin message" : "Pin message"}</AppText>
              </Pressable>
            ) : null}
            {(isStaff || moderate?.author_id === me) ? (
              <Pressable testID="mod-delete" onPress={() => removeMsg(moderate)} style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, borderTopWidth: 1, borderTopColor: colors.border }}>
                <Feather name="trash-2" size={19} color={colors.error} /><AppText variant="body" style={{ color: colors.error }}>Remove message</AppText>
              </Pressable>
            ) : null}

            {/* Reporting and blocking are for other people's posts only. */}
            {moderate?.author_id !== me ? (
              <>
                <Pressable testID="mod-report" onPress={() => { const m = moderate; setModerate(null); setReportTarget(m); }}
                  style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, borderTopWidth: 1, borderTopColor: colors.border }}>
                  <Ionicons name="flag-outline" size={20} color={colors.warning} /><AppText variant="body" style={{ color: colors.onSurface }}>Report message</AppText>
                </Pressable>
                <Pressable testID="mod-block" onPress={() => blockAuthor(moderate)}
                  style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, borderTopWidth: 1, borderTopColor: colors.border }}>
                  <Ionicons name="ban-outline" size={20} color={colors.error} /><AppText variant="body" style={{ color: colors.error }}>Block {moderate?.author_name?.split(" ")[0] || "member"}</AppText>
                </Pressable>
              </>
            ) : null}
          </Pressable>
        </Pressable>
      </Modal>

      {/* Mention picker */}
      <Modal visible={showMention} transparent animationType="fade" onRequestClose={() => setShowMention(false)}>
        <Pressable style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }} onPress={() => setShowMention(false)}>
          <Pressable style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, paddingTop: space.lg, paddingBottom: Platform.OS === "ios" ? 40 : space.lg, borderTopWidth: 1, borderColor: colors.border, maxHeight: 420 }}>
            <AppText variant="label" style={{ marginBottom: 6, paddingHorizontal: space.lg }}>Mention a person</AppText>
            <ScrollView contentContainerStyle={{ paddingHorizontal: space.lg }}>
              <Pressable testID="mention-pick-everyone" onPress={() => { setShowMention(false); setText((t) => (t.toLowerCase().includes("@everyone") ? t : `@everyone ${t}`)); }}
                style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: colors.border }}>
                <View style={{ width: 36, height: 36, borderRadius: 18, backgroundColor: colors.warning + "33", alignItems: "center", justifyContent: "center" }}><Ionicons name="megaphone" size={18} color={colors.warning} /></View>
                <View><AppText variant="body" style={{ color: colors.onSurface }}>Everyone</AppText><AppText variant="small">Notify the whole club</AppText></View>
              </Pressable>
              {members.filter((p) => p.id !== me).map((p) => (
                <Pressable key={p.id} testID={`mention-pick-${p.id}`} onPress={() => pickMention(p)}
                  style={{ flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: colors.border }}>
                  <View style={{ width: 36, height: 36, borderRadius: 18, backgroundColor: p.is_staff ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center" }}>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 12, color: p.is_staff ? colors.onBrand : colors.subtle }}>{initials(p.name)}</AppText>
                  </View>
                  <View style={{ flex: 1 }}><AppText variant="body" style={{ color: colors.onSurface }}>{p.name}</AppText></View>
                  {p.is_staff ? <AppText variant="small" style={{ color: colors.brand }}>{p.role === "admin" ? "ADMIN" : "COACH"}</AppText> : null}
                </Pressable>
              ))}
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

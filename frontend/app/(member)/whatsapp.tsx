import { useCallback, useEffect, useRef, useState } from "react";
import { View, ScrollView, TextInput, Pressable } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect, useLocalSearchParams } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { enterToSend } from "@/src/enter-to-send";

const WHATSAPP_GREEN = "#25D366";
const MAX_CHARS = 1000;

const OPENERS = [
  "I'd like to book a session",
  "A question about my program",
  "I need to change a booking",
];

type Msg = { id: string; from: "member" | "coach"; text: string; status: string; created_at: string };

function timeLabel(iso: string) {
  try {
    return new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  } catch { return ""; }
}

const STATUS_LABEL: Record<string, string> = {
  queued: "Waiting to deliver",
  sending: "Sending…",
  sent: "Sent",
  delivered: "Delivered",
  read: "Seen by your coach",
};

/**
 * Chat with a coach from inside the app.
 *
 * The member only ever types and sends. The server delivers the message to the
 * coach's WhatsApp and brings their reply back here, so the member needs no
 * WhatsApp account and never sees the coach's number.
 */
export default function CoachChat() {
  const router = useRouter();
  // Other screens can open the chat with a message started, e.g. the check-in.
  // A youth athlete is opening the same thread, but their coach is their
  // mentor, so the screen answers to the word they were given.
  const { draft, as } = useLocalSearchParams<{ draft?: string; as?: string }>();
  const who = as === "mentor" ? "mentor" : "coach";
  const [messages, setMessages] = useState<Msg[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [text, setText] = useState(typeof draft === "string" ? draft.slice(0, MAX_CHARS) : "");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const scrollRef = useRef<ScrollView>(null);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/coach-chat");
      setMessages(d.messages || []);
    } catch {
      // Keep what is on screen; the next poll tries again.
    } finally {
      setLoaded(true);
    }
  }, []);

  // Replies arrive through a webhook, so the thread is re-read while it is on
  // screen and left alone once the member navigates away.
  useFocusEffect(useCallback(() => {
    load();
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [load]));

  useEffect(() => {
    const id = setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);
    return () => clearTimeout(id);
  }, [messages.length]);

  const send = async () => {
    const body = text.trim();
    if (!body || sending) return;
    setError("");
    setSending(true);
    setText("");
    const temp: Msg = { id: `tmp_${Date.now()}`, from: "member", text: body, status: "sending", created_at: new Date().toISOString() };
    setMessages((m) => [...m, temp]);
    try {
      const res = await api.post("/member/coach-chat", { text: body });
      if (res.error) setError(res.error);
      await load();
    } catch (e: any) {
      setMessages((m) => m.filter((x) => x.id !== temp.id));
      setText(body);                       // give them their words back
      setError(e?.message || "That message didn't send. Please try again.");
    } finally {
      setSending(false);
    }
  };

  const retry = async (m: Msg) => {
    setError("");
    setMessages((all) => all.map((x) => (x.id === m.id ? { ...x, status: "sending" } : x)));
    try {
      const res = await api.post(`/member/coach-chat/${m.id}/retry`, {});
      if (res.error) setError(res.error);
    } catch (e: any) {
      setError(e?.message || "Still not delivered. Try again shortly.");
    }
    await load();
  };

  if (!loaded) return <Loading testID="coach-chat-loading" />;

  const lastMine = [...messages].reverse().find((m) => m.from === "member");
  const canSend = !!text.trim() && !sending;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="whatsapp-screen">
      <Header title={`Message your ${who}`} subtitle={`Replies from your ${who} show up here`} onBack={() => router.back()} />
      <KeyboardAvoidingView style={{ flex: 1 }} behavior="padding">
        <ScrollView
          ref={scrollRef}
          contentContainerStyle={{ padding: space.lg, gap: 8, paddingBottom: space.md, flexGrow: 1 }}
          keyboardShouldPersistTaps="handled"
          testID="coach-chat-thread"
        >
          {messages.length === 0 ? (
            <View style={{ alignItems: "center", paddingVertical: space.xl, paddingHorizontal: space.md }} testID="coach-chat-empty">
              <View style={{ width: 56, height: 56, borderRadius: radius.md, backgroundColor: WHATSAPP_GREEN + "22", alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="chatbubbles-outline" size={28} color={WHATSAPP_GREEN} />
              </View>
              <AppText variant="h3" style={{ marginTop: space.md }}>Talk to a real coach</AppText>
              <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
                Type your message and tap send. Your coach replies right here, during staffed hours.
              </AppText>
            </View>
          ) : null}

          {messages.map((m) => {
            const mine = m.from === "member";
            const failed = m.status === "failed";
            return (
              <Pressable
                key={m.id}
                testID={`coach-chat-msg-${m.id}`}
                disabled={!failed}
                onPress={() => retry(m)}
                style={{ alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "82%" }}
              >
                {!mine ? (
                  <AppText variant="small" style={{ color: WHATSAPP_GREEN, fontSize: 11, marginBottom: 3, marginLeft: 2 }}>Coach</AppText>
                ) : null}
                <View style={{
                  backgroundColor: mine ? colors.brand : colors.panel,
                  borderWidth: mine && !failed ? 0 : 1, borderColor: failed ? colors.error : colors.border,
                  opacity: m.status === "sending" ? 0.7 : 1,
                  borderRadius: radius.lg, borderBottomRightRadius: mine ? 3 : radius.lg,
                  borderBottomLeftRadius: mine ? radius.lg : 3, paddingHorizontal: 14, paddingVertical: 10,
                }}>
                  <AppText style={{ fontFamily: font.body, fontSize: 15, lineHeight: 21, color: mine ? colors.onBrand : colors.onSurface }}>{m.text}</AppText>
                </View>
                <AppText
                  variant="small"
                  style={{ color: failed ? colors.error : colors.faint, fontSize: 11, alignSelf: mine ? "flex-end" : "flex-start", marginTop: 3 }}
                >
                  {failed
                    ? "Not delivered · Tap to try again"
                    : mine && m.id === lastMine?.id
                      ? `${timeLabel(m.created_at)} · ${STATUS_LABEL[m.status] || "Sent"}`
                      : timeLabel(m.created_at)}
                </AppText>
              </Pressable>
            );
          })}
        </ScrollView>

        {messages.length === 0 && !text ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled"
            style={{ flexGrow: 0, flexShrink: 0 }}
            contentContainerStyle={{ paddingHorizontal: space.md, gap: 8, paddingBottom: 8, alignItems: "center" }}>
            {OPENERS.map((t, i) => (
              <Pressable key={t} testID={`whatsapp-opener-${i}`} onPress={() => setText(t)}
                style={{ borderWidth: 1, borderColor: colors.borderStrong, borderRadius: radius.pill, paddingHorizontal: 14, paddingVertical: 8 }}>
                <AppText variant="small" style={{ color: colors.onSurface }}>{t}</AppText>
              </Pressable>
            ))}
          </ScrollView>
        ) : null}

        {error ? (
          <AppText variant="small" testID="coach-chat-error" style={{ color: colors.error, paddingHorizontal: space.lg, paddingBottom: 6 }}>{error}</AppText>
        ) : null}

        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, padding: space.md, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
          <TextInput
            testID="coach-chat-input"
            value={text}
            onChangeText={(v) => { setText(v); if (error) setError(""); }}
            {...enterToSend(send)}
            placeholder="Message your coach…"
            placeholderTextColor={colors.faint}
            multiline
            maxLength={MAX_CHARS}
            style={{ flex: 1, maxHeight: 120, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, paddingHorizontal: 14, paddingTop: 11, paddingBottom: 11, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
          />
          <Pressable
            testID="coach-chat-send"
            accessibilityRole="button"
            accessibilityLabel="Send message"
            onPress={send}
            disabled={!canSend}
            style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: canSend ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center" }}
          >
            <Ionicons name="send" size={20} color={canSend ? colors.onBrand : colors.faint} />
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

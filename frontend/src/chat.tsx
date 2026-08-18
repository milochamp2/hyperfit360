import { useCallback, useEffect, useRef, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { Ionicons } from "@expo/vector-icons";
import { useFocusEffect } from "expo-router";
import { api } from "@/src/api";
import { AppText, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function timeLabel(iso: string) {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch { return ""; }
}

export function ChatThread({ endpoint }: { endpoint: string }) {
  const [messages, setMessages] = useState<any[]>([]);
  const [me, setMe] = useState<string>("");
  const [text, setText] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [sending, setSending] = useState(false);
  const scrollRef = useRef<ScrollView>(null);
  const active = useRef(true);

  const load = useCallback(async () => {
    try {
      const d = await api.get(endpoint);
      setMessages(d.messages || []);
      setMe(d.me || "");
      setLoaded(true);
    } catch {}
  }, [endpoint]);

  useFocusEffect(useCallback(() => {
    active.current = true;
    load();
    const t = setInterval(() => { if (active.current) load(); }, 4000);
    return () => { active.current = false; clearInterval(t); };
  }, [load]));

  useEffect(() => {
    const id = setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);
    return () => clearTimeout(id);
  }, [messages.length]);

  const send = async () => {
    const body = text.trim();
    if (!body || sending) return;
    setSending(true);
    setText("");
    // optimistic
    const optimistic = { id: `tmp_${Date.now()}`, sender_id: me, text: body, created_at: new Date().toISOString() };
    setMessages((m) => [...m, optimistic]);
    try { await api.post(endpoint, { text: body }); await load(); }
    catch { setText(body); } finally { setSending(false); }
  };

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : "height"} keyboardVerticalOffset={90}>
      <ScrollView ref={scrollRef} contentContainerStyle={{ padding: space.lg, gap: 8, paddingBottom: space.md, flexGrow: 1 }}>
        {loaded && messages.length === 0 ? (
          <View style={{ flex: 1, minHeight: 300 }}>
            <EmptyState icon="message-circle" title="No messages yet" subtitle="Say hello — your coach is here to help you stay on track." testID="chat-empty" />
          </View>
        ) : null}
        {messages.map((m) => {
          const mine = m.sender_id === me;
          return (
            <View key={m.id} style={{ alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "82%" }}>
              <View style={{
                backgroundColor: mine ? colors.brand : colors.panel,
                borderWidth: mine ? 0 : 1, borderColor: colors.border,
                borderRadius: radius.lg, borderBottomRightRadius: mine ? 3 : radius.lg,
                borderBottomLeftRadius: mine ? radius.lg : 3, paddingHorizontal: 14, paddingVertical: 10,
              }}>
                <AppText style={{ fontFamily: font.body, fontSize: 14, lineHeight: 20, color: mine ? colors.onBrand : colors.onSurface }}>{m.text}</AppText>
              </View>
              <AppText variant="small" style={{ color: colors.faint, fontSize: 10, alignSelf: mine ? "flex-end" : "flex-start", marginTop: 3 }}>{timeLabel(m.created_at)}</AppText>
            </View>
          );
        })}
      </ScrollView>
      <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, padding: space.md, paddingBottom: Platform.OS === "ios" ? 28 : 14, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
        <TextInput
          testID="chat-input"
          value={text}
          onChangeText={setText}
          placeholder="Message your coach…"
          placeholderTextColor={colors.faint}
          multiline
          style={{ flex: 1, maxHeight: 120, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, paddingHorizontal: 14, paddingVertical: 10, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
        />
        <Pressable
          testID="chat-send"
          onPress={send}
          disabled={!text.trim()}
          style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: text.trim() ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center" }}
        >
          <Ionicons name="send" size={20} color={text.trim() ? colors.onBrand : colors.faint} />
        </Pressable>
      </View>
    </KeyboardAvoidingView>
  );
}

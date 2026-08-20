import { useCallback, useEffect, useRef, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { Ionicons } from "@expo/vector-icons";
import { useFocusEffect } from "expo-router";
import { api } from "@/src/api";
import { AppText, Header } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const SUGGESTIONS = [
  "Where am I up to in my 12 week program?",
  "Help me do my weekly check-in",
  "Tips to improve my HYROX runs",
  "What should I eat before training?",
];

export default function Assistant() {
  const [messages, setMessages] = useState<any[]>([]);
  const [text, setText] = useState("");
  const [thinking, setThinking] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const scrollRef = useRef<ScrollView>(null);

  const load = useCallback(async () => {
    try { const d = await api.get("/member/assistant"); setMessages(d.messages || []); setLoaded(true); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  useEffect(() => {
    const id = setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 80);
    return () => clearTimeout(id);
  }, [messages.length, thinking]);

  const send = async (body?: string) => {
    const msg = (body ?? text).trim();
    if (!msg || thinking) return;
    setText("");
    setMessages((m) => [...m, { id: `u_${Date.now()}`, role: "user", text: msg }]);
    setThinking(true);
    try {
      const res = await api.post("/member/assistant", { text: msg });
      setMessages((m) => [...m, res.reply]);
    } catch {
      setMessages((m) => [...m, { id: `e_${Date.now()}`, role: "assistant", text: "Sorry, I couldn't respond just now. Please try again." }]);
    } finally { setThinking(false); }
  };

  const empty = loaded && messages.length === 0;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="assistant-screen">
      <Header title="AI Assistant" subtitle="Your 24/7 training helper" />
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : "height"} keyboardVerticalOffset={90}>
        <ScrollView ref={scrollRef} contentContainerStyle={{ padding: space.lg, gap: 10, paddingBottom: space.md, flexGrow: 1 }}>
          {empty ? (
            <View style={{ alignItems: "center", paddingTop: space.xxl }}>
              <View style={{ width: 64, height: 64, borderRadius: 32, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="sparkles" size={30} color={colors.brand} />
              </View>
              <AppText variant="h2" style={{ marginTop: space.lg, textAlign: "center" }}>Hey, I&apos;m your HYPERFIT360 assistant</AppText>
              <AppText variant="body" style={{ textAlign: "center", marginTop: 6 }}>Ask me about your 12-week program, weekly check-ins, HYROX, recovery or nutrition.</AppText>
            </View>
          ) : null}

          {messages.map((m) => {
            const mine = m.role === "user";
            return (
              <View key={m.id} style={{ alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "88%", flexDirection: "row", gap: 8 }}>
                {!mine ? <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center", marginTop: 2 }}><Ionicons name="sparkles" size={14} color={colors.brand} /></View> : null}
                <View style={{
                  backgroundColor: mine ? colors.brand : colors.panel,
                  borderWidth: mine ? 0 : 1, borderColor: colors.border,
                  borderRadius: radius.lg, borderBottomRightRadius: mine ? 3 : radius.lg,
                  borderBottomLeftRadius: mine ? radius.lg : 3, paddingHorizontal: 14, paddingVertical: 10, flexShrink: 1,
                }}>
                  <AppText style={{ fontFamily: font.body, fontSize: 14, lineHeight: 20, color: mine ? colors.onBrand : colors.onSurface }}>{m.text}</AppText>
                </View>
              </View>
            );
          })}

          {thinking ? (
            <View style={{ flexDirection: "row", gap: 8, alignSelf: "flex-start" }}>
              <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}><Ionicons name="sparkles" size={14} color={colors.brand} /></View>
              <View style={{ backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, paddingHorizontal: 16, paddingVertical: 12 }}>
                <AppText variant="small" style={{ color: colors.faint }}>Thinking…</AppText>
              </View>
            </View>
          ) : null}
        </ScrollView>

        {empty ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ maxHeight: 46 }} contentContainerStyle={{ gap: 8, paddingHorizontal: space.lg, paddingBottom: 8 }}>
            {SUGGESTIONS.map((s) => (
              <Pressable key={s} testID={`suggest-${s.slice(0, 6)}`} onPress={() => send(s)} style={{ borderWidth: 1, borderColor: colors.borderStrong, borderRadius: radius.pill, paddingHorizontal: 14, justifyContent: "center", backgroundColor: colors.panel }}>
                <AppText variant="small" style={{ color: colors.onSurface }}>{s}</AppText>
              </Pressable>
            ))}
          </ScrollView>
        ) : null}

        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, padding: space.md, paddingBottom: Platform.OS === "ios" ? 28 : 14, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
          <TextInput
            testID="assistant-input"
            value={text}
            onChangeText={setText}
            placeholder="Ask your assistant…"
            placeholderTextColor={colors.faint}
            multiline
            style={{ flex: 1, maxHeight: 120, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, paddingHorizontal: 14, paddingVertical: 10, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
          />
          <Pressable testID="assistant-send" onPress={() => send()} disabled={!text.trim() || thinking} style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: text.trim() && !thinking ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="send" size={20} color={text.trim() && !thinking ? colors.onBrand : colors.faint} />
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

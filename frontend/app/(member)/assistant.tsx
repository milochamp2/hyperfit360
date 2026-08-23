import { useCallback, useEffect, useRef, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { Ionicons } from "@expo/vector-icons";
import { useFocusEffect, useRouter } from "expo-router";
import { api } from "@/src/api";
import { AppText } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const QUICK = [
  "Give me a full progress report",
  "Assess my target macros",
  "What should I train next block?",
  "How am I tracking toward my goals?",
  "Help me complete my weekly check-in",
];

export default function Assistant() {
  const router = useRouter();
  const [messages, setMessages] = useState<any[]>([]);
  const [ctx, setCtx] = useState<any>(null);
  const [text, setText] = useState("");
  const [thinking, setThinking] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const scrollRef = useRef<ScrollView>(null);

  const load = useCallback(async () => {
    try {
      const [d, home] = await Promise.all([api.get("/member/assistant"), api.get("/member/home").catch(() => null)]);
      setMessages(d.messages || []); setLoaded(true);
      if (home) setCtx({ program: home.program_name, week: home.current_week, total: home.total_weeks });
    } catch {}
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
      {/* Header */}
      <View style={{ paddingTop: 56, paddingHorizontal: space.lg, paddingBottom: space.md, borderBottomWidth: 1, borderBottomColor: colors.border }}>
        <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
          <Pressable onPress={() => router.back()} testID="assistant-back" hitSlop={10} style={{ marginRight: 12 }}>
            <Ionicons name="chevron-back" size={24} color={colors.onSurface} />
          </Pressable>
          <View style={{ flex: 1 }}>
            <AppText variant="h2">Assessment Assistant</AppText>
            <AppText variant="small">12-Week Youth Program · progress & targets</AppText>
          </View>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.success + "22", borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
            <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: colors.success }} />
            <AppText style={{ color: colors.success, fontFamily: font.displaySemi, fontSize: 11 }}>ONLINE</AppText>
          </View>
        </View>
        {ctx ? (
          <View style={{ marginTop: space.md, backgroundColor: colors.panel, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: space.md }} testID="assistant-context">
            <AppText variant="label" style={{ fontSize: 10 }}>Current context</AppText>
            <AppText variant="h3" style={{ fontSize: 15, marginTop: 2 }}>{ctx.program}</AppText>
            <AppText variant="small">Week {ctx.week} of {ctx.total}</AppText>
          </View>
        ) : null}
      </View>

      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : "height"} keyboardVerticalOffset={90}>
        <ScrollView ref={scrollRef} contentContainerStyle={{ padding: space.lg, gap: 10, paddingBottom: space.md, flexGrow: 1 }}>
          {empty ? (
            <View style={{ gap: 8 }}>
              <View style={{ flexDirection: "row", gap: 8, alignItems: "flex-start" }}>
                <View style={{ width: 28, height: 28, borderRadius: 14, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center", marginTop: 2 }}>
                  <Ionicons name="sparkles" size={14} color={colors.brand} />
                </View>
                <View style={{ backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, borderBottomLeftRadius: 3, paddingHorizontal: 14, paddingVertical: 10, flexShrink: 1 }}>
                  <AppText style={{ fontFamily: font.body, fontSize: 14, lineHeight: 20, color: colors.onSurface }}>
                    I&apos;m your Youth Assessment Assistant. Share how your training has gone and I&apos;ll write a progress report — a summary of your results plus recommended target macros and training focus for your next block.
                  </AppText>
                </View>
              </View>
              <AppText variant="label" style={{ marginTop: space.md }}>Quick actions</AppText>
              {QUICK.map((q) => (
                <Pressable key={q} testID={`quick-${q.slice(0, 6)}`} onPress={() => send(q)}
                  style={{ flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 13 }}>
                  <Ionicons name="chatbubble-ellipses-outline" size={16} color={colors.brand} />
                  <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{q}</AppText>
                  <Ionicons name="chevron-forward" size={16} color={colors.faint} />
                </Pressable>
              ))}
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

        <View style={{ paddingHorizontal: space.md, paddingTop: 4 }}>
          <AppText variant="small" style={{ fontSize: 10, color: colors.faint, textAlign: "center", marginBottom: 6 }}>AI summaries and escalations are reviewable by coaches/admins.</AppText>
        </View>
        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, padding: space.md, paddingBottom: Platform.OS === "ios" ? 28 : 14, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
          <TextInput
            testID="assistant-input" value={text} onChangeText={setText}
            placeholder="Ask the assessment assistant…" placeholderTextColor={colors.faint} multiline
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

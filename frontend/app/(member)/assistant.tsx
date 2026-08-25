import { useCallback, useEffect, useRef, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform, Share, Modal } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { Ionicons, Feather } from "@expo/vector-icons";
import { useFocusEffect, useRouter } from "expo-router";
import { api } from "@/src/api";
import { useAuth } from "@/src/auth";
import { AppText } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const QUICK = [
  "How's my program going?",
  "I missed a session this week",
  "Give me a full progress report",
  "Assess my target macros",
  "What should I train next block?",
  "Help me complete my weekly check-in",
];

export default function Assistant() {
  const router = useRouter();
  const { user } = useAuth();
  const isYouth = user?.role === "youth_athlete";
  const coachName = isYouth ? "Hyperfit Youth Coach" : "Hyperfit Coach";
  const [messages, setMessages] = useState<any[]>([]);
  const [ctx, setCtx] = useState<any>(null);
  const [text, setText] = useState("");
  const [thinking, setThinking] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [emailFor, setEmailFor] = useState<any>(null);
  const [emailAddr, setEmailAddr] = useState("");
  const [emailMsg, setEmailMsg] = useState("");
  const [emailBusy, setEmailBusy] = useState(false);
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

  const shareUrlFor = (token: string) => `${process.env.EXPO_PUBLIC_BACKEND_URL}/api/share/assessment/${token}`;

  const saveShare = async (m: any) => {
    setBusyId(m.id);
    try {
      const res = await api.post("/member/assessment/save", { text: m.text });
      const url = shareUrlFor(res.token);
      if (Platform.OS === "web") {
        setEmailMsg("");
        alert(`Report saved. Shareable link:\n${url}`);
      } else {
        await Share.share({ message: `HYPERFIT360 progress assessment:\n${url}` });
      }
    } catch {} finally { setBusyId(null); }
  };

  const sendEmail = async () => {
    setEmailBusy(true); setEmailMsg("");
    try {
      let token = "";
      try { token = (await api.post("/member/assessment/save", { text: emailFor.text })).token; } catch {}
      const res = await api.post("/member/assessment/email", {
        text: emailFor.text,
        share_url: token ? shareUrlFor(token) : undefined,
        ...(emailAddr.trim() ? { email: emailAddr.trim() } : {}),
      });
      setEmailMsg(`Sent to ${res.sent_to}`);
      setTimeout(() => { setEmailFor(null); setEmailAddr(""); setEmailMsg(""); }, 1600);
    } catch (e: any) {
      setEmailMsg(e?.message || "Couldn't send. Enter a parent email and try again.");
    } finally { setEmailBusy(false); }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="assistant-screen">
      {/* Header */}
      <View style={{ paddingTop: 56, paddingHorizontal: space.lg, paddingBottom: space.md, borderBottomWidth: 1, borderBottomColor: colors.border }}>
        <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
          <Pressable onPress={() => router.back()} testID="assistant-back" hitSlop={10} style={{ marginRight: 12 }}>
            <Ionicons name="chevron-back" size={24} color={colors.onSurface} />
          </Pressable>
          <View style={{ flex: 1 }}>
            <AppText variant="h2">{coachName}</AppText>
            <AppText variant="small">AI coach · training, recovery, nutrition & check-ins</AppText>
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
                    I&apos;m your coach for weekly check-ins. Share how your training week has gone and I&apos;ll review your progress — a summary of your results plus recommended target macros and training focus for the next seven days.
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
              <View key={m.id} style={{ alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "88%" }}>
                <View style={{ flexDirection: "row", gap: 8 }}>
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
                {!mine && m.text && m.text.length > 120 ? (
                  <View style={{ flexDirection: "row", gap: 8, marginTop: 6, marginLeft: 36 }}>
                    <Pressable testID={`save-report-${m.id}`} onPress={() => saveShare(m)} disabled={busyId === m.id}
                      style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
                      <Feather name="share-2" size={12} color={colors.brand} />
                      <AppText style={{ color: colors.brand, fontFamily: font.displayMed, fontSize: 11 }}>Save & Share</AppText>
                    </Pressable>
                    <Pressable testID={`email-report-${m.id}`} onPress={() => { setEmailMsg(""); setEmailAddr(""); setEmailFor(m); }}
                      style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
                      <Feather name="mail" size={12} color={colors.subtle} />
                      <AppText style={{ color: colors.subtle, fontFamily: font.displayMed, fontSize: 11 }}>Email parent</AppText>
                    </Pressable>
                  </View>
                ) : null}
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
          <AppText variant="small" style={{ fontSize: 10, color: colors.faint, textAlign: "center", marginBottom: 6 }}>This is an AI coach, not a human. Chats, summaries and safety escalations are reviewable by coaches/admins. In an emergency call 000.</AppText>
        </View>
        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, padding: space.md, paddingBottom: Platform.OS === "ios" ? 28 : 14, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
          <TextInput
            testID="assistant-input" value={text} onChangeText={setText}
            placeholder="Message your coach…" placeholderTextColor={colors.faint} multiline
            style={{ flex: 1, maxHeight: 120, backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.lg, paddingHorizontal: 14, paddingVertical: 10, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
          />
          <Pressable testID="assistant-send" onPress={() => send()} disabled={!text.trim() || thinking} style={{ width: 46, height: 46, borderRadius: 23, backgroundColor: text.trim() && !thinking ? colors.brand : colors.panel2, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="send" size={20} color={text.trim() && !thinking ? colors.onBrand : colors.faint} />
          </Pressable>
        </View>
      </KeyboardAvoidingView>

      <Modal visible={!!emailFor} transparent animationType="fade" onRequestClose={() => setEmailFor(null)}>
        <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.7)", justifyContent: "center", padding: space.xl }}>
          <View style={{ backgroundColor: colors.panel, borderRadius: radius.xl, padding: space.xl, borderWidth: 1, borderColor: colors.border }}>
            <AppText variant="h2">Email assessment to parent</AppText>
            <AppText variant="small" style={{ marginTop: 4, marginBottom: space.lg }}>We&apos;ll send this progress summary. Leave blank to use the guardian email on file.</AppText>
            <TextInput
              testID="assess-email-input" value={emailAddr} onChangeText={setEmailAddr}
              placeholder="parent@email.com (optional)" placeholderTextColor={colors.faint}
              autoCapitalize="none" keyboardType="email-address"
              style={{ backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: 14, paddingVertical: 12, color: colors.onSurface, fontFamily: font.body, fontSize: 15 }}
            />
            {emailMsg ? <AppText variant="small" style={{ color: emailMsg.startsWith("Sent") ? colors.success : colors.error, marginTop: space.sm }} testID="assess-email-msg">{emailMsg}</AppText> : null}
            <Pressable testID="assess-email-send" onPress={sendEmail} disabled={emailBusy}
              style={{ backgroundColor: colors.brand, borderRadius: radius.md, paddingVertical: 13, alignItems: "center", marginTop: space.lg }}>
              <AppText style={{ color: colors.onBrand, fontFamily: font.displaySemi }}>{emailBusy ? "Sending…" : "Send"}</AppText>
            </Pressable>
            <Pressable onPress={() => setEmailFor(null)} style={{ paddingVertical: 12, alignItems: "center" }}>
              <AppText variant="small" style={{ color: colors.subtle }}>Cancel</AppText>
            </Pressable>
          </View>
        </View>
      </Modal>
    </View>
  );
}

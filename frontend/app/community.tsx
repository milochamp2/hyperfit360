import { useCallback, useEffect, useRef, useState } from "react";
import { View, ScrollView, TextInput, Pressable, Platform } from "react-native";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function initials(name: string) {
  return (name || "?").split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
}
function timeLabel(iso: string) {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  } catch { return ""; }
}

export default function Community() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const scrollRef = useRef<ScrollView>(null);
  const meRef = useRef<string>("");

  const load = useCallback(async () => {
    try {
      const d = await api.get("/community/messages");
      meRef.current = d.me;
      setData(d);
    } catch {}
  }, []);

  useFocusEffect(useCallback(() => {
    load();
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, [load]));

  useEffect(() => {
    const id = setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 100);
    return () => clearTimeout(id);
  }, [data?.messages?.length]);

  const send = async () => {
    const msg = text.trim();
    if (!msg || sending) return;
    setText("");
    setSending(true);
    try {
      const res = await api.post("/community/messages", { text: msg });
      setData((d: any) => ({ ...d, messages: [...(d?.messages || []), res.message] }));
    } catch {} finally { setSending(false); }
  };

  if (!data) return <Loading testID="community-loading" />;
  const me = meRef.current;
  const msgs = data.messages || [];

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="community-screen">
      <Header
        title="Community"
        subtitle="Members & coaches · one room"
        onBack={() => router.back()}
        right={
          <View style={{ flexDirection: "row", alignItems: "center", gap: 5, backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 10, paddingVertical: 5 }}>
            <Ionicons name="people" size={13} color={colors.brand} />
            <AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 11 }}>ALL</AppText>
          </View>
        }
      />
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : "height"} keyboardVerticalOffset={90}>
        <ScrollView ref={scrollRef} contentContainerStyle={{ padding: space.lg, gap: 12, paddingBottom: space.md, flexGrow: 1 }}>
          {msgs.length === 0 ? (
            <View style={{ flex: 1, alignItems: "center", justifyContent: "center", paddingtop: 60, gap: 10 }}>
              <View style={{ width: 64, height: 64, borderRadius: 32, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="chatbubbles" size={30} color={colors.brand} />
              </View>
              <AppText variant="h3" style={{ marginTop: 8 }}>Start the conversation</AppText>
              <AppText variant="small" style={{ textAlign: "center" }}>Say hi, share a win, or ask the community a question. Coaches are here too.</AppText>
            </View>
          ) : null}

          {msgs.map((m: any) => {
            const mine = m.author_id === me;
            return (
              <View key={m.id} style={{ flexDirection: "row", gap: 8, alignSelf: mine ? "flex-end" : "flex-start", maxWidth: "86%" }}>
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
                  <View style={{
                    backgroundColor: mine ? colors.brand : colors.panel,
                    borderWidth: mine ? 0 : 1, borderColor: colors.border,
                    borderRadius: radius.lg, borderBottomRightRadius: mine ? 3 : radius.lg,
                    borderBottomLeftRadius: mine ? radius.lg : 3, paddingHorizontal: 14, paddingVertical: 9,
                  }}>
                    <AppText style={{ fontFamily: font.body, fontSize: 15, lineHeight: 21, color: mine ? colors.onBrand : colors.onSurface }}>{m.text}</AppText>
                  </View>
                  <AppText variant="small" style={{ fontSize: 10, color: colors.faint, marginTop: 3, alignSelf: mine ? "flex-end" : "flex-start", marginHorizontal: 4 }}>{timeLabel(m.created_at)}</AppText>
                </View>
              </View>
            );
          })}
        </ScrollView>

        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 10, padding: space.md, paddingBottom: Platform.OS === "ios" ? 28 : 14, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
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
    </View>
  );
}

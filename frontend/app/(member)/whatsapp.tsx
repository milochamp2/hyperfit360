import { useCallback, useState } from "react";
import { View, ScrollView, Linking, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius } from "@/src/theme";

const WHATSAPP_GREEN = "#25D366";

const OPENERS = [
  "I'd like to book a session",
  "A question about my program",
  "I need to change a booking",
];

export default function CoachWhatsApp() {
  const router = useRouter();
  const [gym, setGym] = useState<any>(null);

  const load = useCallback(async () => {
    try { setGym((await api.get("/member/gym")).gym); } catch { setGym(null); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  // wa.me opens the WhatsApp app on a phone and WhatsApp Web on desktop, so one
  // link covers both without any platform branching.
  const open = (text?: string) => {
    if (!gym?.whatsapp) return;
    const q = text ? `?text=${encodeURIComponent(text)}` : "";
    Linking.openURL(`https://wa.me/${gym.whatsapp}${q}`).catch(() => {});
  };

  if (!gym) return <Loading testID="whatsapp-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="whatsapp-screen">
      <Header title="Message your coach" subtitle="Straight through on WhatsApp" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>

        <Card style={{ alignItems: "center", paddingVertical: space.xl, borderColor: WHATSAPP_GREEN + "55" }}>
          <View style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: WHATSAPP_GREEN + "22", alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="logo-whatsapp" size={34} color={WHATSAPP_GREEN} />
          </View>
          <AppText variant="h3" style={{ marginTop: space.md }}>Talk to a real coach</AppText>
          <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
            {gym.whatsapp
              ? "Opens WhatsApp and starts a chat with your coach. They reply during staffed hours."
              : "Coach messaging isn't set up yet. Let the team know."}
          </AppText>
        </Card>

        {gym.whatsapp ? (
          <>
            <Button title="Open WhatsApp" icon="message-circle" onPress={() => open()} testID="whatsapp-open" />

            {/* Pre-filled openers: most messages are one of these, and starting
                from a blank box is the main reason people don't send one. */}
            <AppText variant="label" style={{ marginTop: space.sm }}>Or start with</AppText>
            {OPENERS.map((t) => (
              <Card key={t} testID={`whatsapp-opener-${OPENERS.indexOf(t)}`} onPress={() => open(t)}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <Ionicons name="chatbubble-ellipses-outline" size={18} color={WHATSAPP_GREEN} />
                  <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{t}</AppText>
                  <Ionicons name="open-outline" size={16} color={colors.faint} />
                </View>
              </Card>
            ))}

            <AppText variant="small" style={{ color: colors.faint, marginTop: space.sm, lineHeight: 18 }}>
              Messages open in WhatsApp rather than being sent through this app, so replies
              land in WhatsApp as normal. Standard rates from your carrier may apply.
              {Platform.OS === "web" ? " On desktop this opens WhatsApp Web." : ""}
            </AppText>
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}

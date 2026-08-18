import { useCallback, useState } from "react";
import { View } from "react-native";
import { useFocusEffect } from "expo-router";
import { api } from "@/src/api";
import { Header, Avatar } from "@/src/ui";
import { ChatThread } from "@/src/chat";
import { colors } from "@/src/theme";

export default function MemberChat() {
  const [coach, setCoach] = useState<any>(null);

  useFocusEffect(useCallback(() => {
    api.get("/member/chat").then((d) => setCoach(d.coach)).catch(() => {});
  }, []));

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="member-chat-screen">
      <Header
        title={coach?.name || "Your coach"}
        subtitle="Direct message"
        right={coach ? <Avatar name={coach.name} size={38} /> : null}
      />
      <ChatThread endpoint="/member/chat" />
    </View>
  );
}

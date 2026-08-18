import { useCallback, useState } from "react";
import { View } from "react-native";
import { useLocalSearchParams, useRouter, useFocusEffect } from "expo-router";
import { api } from "@/src/api";
import { Header, Avatar } from "@/src/ui";
import { ChatThread } from "@/src/chat";
import { colors } from "@/src/theme";

export default function CoachChatDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const [member, setMember] = useState<any>(null);

  useFocusEffect(useCallback(() => {
    api.get(`/coach/chat/${id}`).then((d) => setMember(d.member)).catch(() => {});
  }, [id]));

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="coach-chat-detail">
      <Header
        title={member?.name || "Athlete"}
        subtitle="Direct message"
        onBack={() => router.back()}
        right={member ? <Avatar name={member.name} size={38} /> : null}
      />
      <ChatThread endpoint={`/coach/chat/${id}`} />
    </View>
  );
}

import { View, ScrollView } from "react-native";
import { useRouter } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { AppText, Header, Card, Button } from "@/src/ui";
import { colors, space, radius } from "@/src/theme";

const INCLUDES = [
  { icon: "clipboard-outline", text: "A program built 100% around your goals & schedule" },
  { icon: "person-outline", text: "1:1 sessions with your dedicated coach" },
  { icon: "trending-up-outline", text: "Ongoing load & progression adjustments" },
  { icon: "chatbubbles-outline", text: "Direct coach messaging between sessions" },
];

export default function PT() {
  const router = useRouter();
  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="pt-screen">
      <Header title="Personal Trainer Program" subtitle="1:1 coaching" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card style={{ alignItems: "center", paddingVertical: space.xl }}>
          <View style={{ width: 68, height: 68, borderRadius: 34, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name="person" size={32} color={colors.brand} />
          </View>
          <AppText variant="h2" style={{ marginTop: space.md, textAlign: "center" }}>Train 1:1 with a coach</AppText>
          <AppText variant="body" style={{ textAlign: "center", marginTop: 6 }}>
            Fully personalised coaching designed for your body, goals and lifestyle.
          </AppText>
        </Card>

        <AppText variant="label">What&apos;s included</AppText>
        {INCLUDES.map((it, i) => (
          <Card key={i} style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
            <View style={{ width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center" }}>
              <Ionicons name={it.icon as any} size={20} color={colors.brand} />
            </View>
            <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{it.text}</AppText>
          </Card>
        ))}

        <Button title="Message your coach" icon="message-circle" onPress={() => router.push("/(member)/whatsapp")} testID="pt-message-coach" style={{ marginTop: space.sm }} />
        <Button title="Build your own program" icon="plus" variant="secondary" onPress={() => router.push("/(member)/my-programs")} testID="pt-my-programs" />
      </ScrollView>
    </View>
  );
}

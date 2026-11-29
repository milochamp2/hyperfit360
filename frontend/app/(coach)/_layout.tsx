import { Tabs } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { useTabBarStyle } from "@/src/ui";
import { colors, font } from "@/src/theme";

export default function CoachLayout() {
  const tabBarStyle = useTabBarStyle();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.brand,
        tabBarInactiveTintColor: colors.faint,
        tabBarStyle,
        tabBarLabelStyle: { fontFamily: font.displayMed, fontSize: 11, letterSpacing: 0.5 },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "Queue", tabBarIcon: ({ color, size }) => <Ionicons name="alert-circle" size={size} color={color} /> }} />
      <Tabs.Screen name="members" options={{ title: "Members", tabBarIcon: ({ color, size }) => <Ionicons name="people" size={size} color={color} /> }} />
      <Tabs.Screen name="events" options={{ title: "Community", tabBarIcon: ({ color, size }) => <Ionicons name="megaphone" size={size} color={color} /> }} />
      <Tabs.Screen name="tests" options={{ title: "Tests", tabBarIcon: ({ color, size }) => <Ionicons name="speedometer" size={size} color={color} /> }} />
      <Tabs.Screen name="admin" options={{ title: "Reports", tabBarIcon: ({ color, size }) => <Ionicons name="stats-chart" size={size} color={color} /> }} />
      <Tabs.Screen name="account" options={{ title: "Account", tabBarIcon: ({ color, size }) => <Ionicons name="person" size={size} color={color} /> }} />
    </Tabs>
  );
}

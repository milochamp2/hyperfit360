import { Tabs } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { useTabBarStyle } from "@/src/ui";
import { colors, font } from "@/src/theme";

export default function MemberLayout() {
  const tabBarStyle = useTabBarStyle();

  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.brand,
        tabBarInactiveTintColor: colors.faint,
        tabBarStyle,
        tabBarLabelStyle: { fontFamily: font.displayMed, fontSize: 10, letterSpacing: 0.2 },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "Home", tabBarIcon: ({ color, size }) => <Ionicons name="home" size={size} color={color} /> }} />
      <Tabs.Screen name="programs" options={{ title: "Programs", tabBarIcon: ({ color, size }) => <Ionicons name="grid" size={size} color={color} /> }} />
      <Tabs.Screen name="community" options={{ title: "Community", tabBarIcon: ({ color, size }) => <Ionicons name="calendar" size={size} color={color} /> }} />
      <Tabs.Screen name="health" options={{ title: "Health", tabBarIcon: ({ color, size }) => <Ionicons name="heart" size={size} color={color} /> }} />
      <Tabs.Screen name="profile" options={{ title: "Profile", tabBarIcon: ({ color, size }) => <Ionicons name="person" size={size} color={color} /> }} />

      <Tabs.Screen name="strength" options={{ href: null }} />
      <Tabs.Screen name="boxing" options={{ href: null }} />
      <Tabs.Screen name="health-tracking" options={{ href: null }} />
      <Tabs.Screen name="class-detail" options={{ href: null }} />
      <Tabs.Screen name="youth" options={{ href: null }} />
      <Tabs.Screen name="my-programs" options={{ href: null }} />
      <Tabs.Screen name="history" options={{ href: null }} />
      <Tabs.Screen name="strava" options={{ href: null }} />
      <Tabs.Screen name="train" options={{ href: null }} />
      <Tabs.Screen name="twelve-week" options={{ href: null }} />
      <Tabs.Screen name="pt" options={{ href: null }} />
      <Tabs.Screen name="progress" options={{ href: null }} />
      <Tabs.Screen name="nutrition" options={{ href: null }} />
      <Tabs.Screen name="nutrition-plans" options={{ href: null }} />
      <Tabs.Screen name="nutrition-plan" options={{ href: null }} />
      <Tabs.Screen name="recovery" options={{ href: null }} />
      <Tabs.Screen name="partners" options={{ href: null }} />
      <Tabs.Screen name="checkin" options={{ href: null }} />
      <Tabs.Screen name="myzone" options={{ href: null }} />
      <Tabs.Screen name="whatsapp" options={{ href: null }} />
    </Tabs>
  );
}

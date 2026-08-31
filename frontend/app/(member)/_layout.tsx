import { useEffect, useState } from "react";
import { Tabs } from "expo-router";
import { Ionicons } from "@expo/vector-icons";
import { api } from "@/src/api";
import { colors, font } from "@/src/theme";

export default function MemberLayout() {
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    let alive = true;
    const poll = () => api.get("/community/unread").then((r) => alive && setUnread(r.unread_mentions || 0)).catch(() => {});
    poll();
    const id = setInterval(poll, 15000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.brand,
        tabBarInactiveTintColor: colors.faint,
        tabBarStyle: {
          backgroundColor: colors.panel,
          borderTopColor: colors.border,
          borderTopWidth: 1,
          height: 84,
          paddingTop: 8,
          paddingBottom: 28,
        },
        tabBarLabelStyle: { fontFamily: font.displayMed, fontSize: 10, letterSpacing: 0.2 },
        tabBarBadgeStyle: { backgroundColor: colors.error, fontSize: 10, minWidth: 16, height: 16, lineHeight: 13 },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "Home", tabBarIcon: ({ color, size }) => <Ionicons name="home" size={size} color={color} /> }} />
      <Tabs.Screen name="programs" options={{ title: "Programs", tabBarIcon: ({ color, size }) => <Ionicons name="grid" size={size} color={color} /> }} />
      <Tabs.Screen name="community" options={{ title: "Community", tabBarBadge: unread > 0 ? (unread > 9 ? "9+" : unread) : undefined, tabBarIcon: ({ color, size }) => <Ionicons name="people" size={size} color={color} /> }} />
      <Tabs.Screen name="health" options={{ title: "Health", tabBarIcon: ({ color, size }) => <Ionicons name="heart" size={size} color={color} /> }} />
      <Tabs.Screen name="profile" options={{ title: "Profile", tabBarIcon: ({ color, size }) => <Ionicons name="person" size={size} color={color} /> }} />

      <Tabs.Screen name="assistant" options={{ href: null }} />
      <Tabs.Screen name="strength" options={{ href: null }} />
      <Tabs.Screen name="boxing" options={{ href: null }} />
      <Tabs.Screen name="health-tracking" options={{ href: null }} />
      <Tabs.Screen name="class-detail" options={{ href: null }} />
      <Tabs.Screen name="youth" options={{ href: null }} />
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
      <Tabs.Screen name="chat" options={{ href: null }} />
      <Tabs.Screen name="strava" options={{ href: null }} />
      <Tabs.Screen name="myzone" options={{ href: null }} />
      <Tabs.Screen name="whatsapp" options={{ href: null }} />
    </Tabs>
  );
}

import { Stack, useRouter, useSegments } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { useEffect } from "react";
import { LogBox, View } from "react-native";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { KeyboardProvider } from "react-native-keyboard-controller";
import { StatusBar } from "expo-status-bar";
import { useFonts } from "expo-font";

import { useIconFonts } from "@/src/hooks/use-icon-fonts";
import { AuthProvider, useAuth } from "@/src/auth";
import { colors } from "@/src/theme";

LogBox.ignoreAllLogs(true);
SplashScreen.preventAutoHideAsync();

function AuthGate() {
  const { user, loading } = useAuth();
  const segments = useSegments();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    const root = segments[0] as string | undefined;
    const inAuth = root === "login" || root === "register" || root === "forgot-password";
    const inOnboarding = root === "onboarding";
    const inUnlock = root === "unlock";
    const atRoot = !root || root === "index";
    // Policies are readable by anyone, from any state - including someone who
    // is signed out or still waiting on an access code.
    if (root === "legal") return;

    if (!user) {
      if (!inAuth) router.replace("/login");
      return;
    }
    const isMember = user.role === "member" || user.role === "youth_athlete";
    // Exclusive access gate: members must redeem a code before using the app.
    if (isMember && !user.app_unlocked) {
      if (!inUnlock) router.replace("/unlock");
      return;
    }
    const needsOnboarding = !user.onboarded && isMember;
    if (needsOnboarding) {
      if (!inOnboarding) router.replace("/onboarding");
      return;
    }
    const staff = user.role === "coach" || user.role === "admin";
    // Only bounce from auth/onboarding/unlock/root or from the wrong tab group.
    // Shared stack routes (session, coach-member, hyrox, chat) are left untouched.
    if (inAuth || inOnboarding || inUnlock || atRoot) {
      router.replace(staff ? "/(coach)" : "/(member)");
      return;
    }
    if (staff && root === "(member)") router.replace("/(coach)");
    if (!staff && root === "(coach)") router.replace("/(member)");
  }, [user, loading, segments, router]);

  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.surface }, animation: "fade" }}>
      <Stack.Screen name="index" />
      <Stack.Screen name="login" />
      <Stack.Screen name="register" />
      <Stack.Screen name="forgot-password" />
      <Stack.Screen name="unlock" />
      <Stack.Screen name="onboarding" />
      <Stack.Screen name="(member)" />
      <Stack.Screen name="(coach)" />
      <Stack.Screen name="session/[id]" options={{ presentation: "card" }} />
      <Stack.Screen name="coach-member/[id]" options={{ presentation: "card" }} />
      <Stack.Screen name="hyrox" options={{ presentation: "card" }} />
      <Stack.Screen name="report" options={{ presentation: "card" }} />
      <Stack.Screen name="equipment" options={{ presentation: "card" }} />
      <Stack.Screen name="assistant" options={{ presentation: "card" }} />
    </Stack>
  );
}

export default function RootLayout() {
  const [iconsLoaded, iconsError] = useIconFonts();
  const [fontsLoaded, fontsError] = useFonts({
    "BarlowCondensed-Regular": require("../assets/fonts/BarlowCondensed-Regular.ttf"),
    "BarlowCondensed-Medium": require("../assets/fonts/BarlowCondensed-Medium.ttf"),
    "BarlowCondensed-SemiBold": require("../assets/fonts/BarlowCondensed-SemiBold.ttf"),
    "BarlowCondensed-Bold": require("../assets/fonts/BarlowCondensed-Bold.ttf"),
    DMSans: require("../assets/fonts/DMSans-Variable.ttf"),
    Playfair: require("../assets/fonts/PlayfairDisplay-Variable.ttf"),
    "Montserrat-Bold": require("../assets/fonts/Montserrat-Bold.ttf"),
  });

  const ready = (iconsLoaded || iconsError) && (fontsLoaded || fontsError);

  useEffect(() => {
    if (ready) SplashScreen.hideAsync();
  }, [ready]);

  if (!ready) return <View style={{ flex: 1, backgroundColor: colors.surface }} />;

  return (
    <GestureHandlerRootView style={{ flex: 1, backgroundColor: colors.surface }}>
      <SafeAreaProvider>
        <KeyboardProvider>
          <AuthProvider>
            <StatusBar style="light" />
            <AuthGate />
          </AuthProvider>
        </KeyboardProvider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}

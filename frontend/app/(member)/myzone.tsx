import { View, ScrollView, Image, Pressable } from "react-native";
import { useRouter } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { AppText, Header, Card } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const MYZONE_RED = "#E11D2A";
const MYZONE_LOGO = require("@/assets/images/myzone.png");

/**
 * MyZone has no member-facing API we can link an account to, so belt data is typed in
 * per session rather than synced. This screen exists so the MyZone row on Programs
 * leads somewhere that explains that, instead of promising a connection we can't make.
 */
const METRICS = [
  { key: "meps", label: "MEPs", icon: "flash", accent: MYZONE_RED,
    desc: "MyZone Effort Points — the headline number your belt awards for time spent in each heart-rate zone." },
  { key: "effort", label: "Effort %", icon: "ellipse", accent: "#2563EB",
    desc: "Your average effort across the session as a percentage of your max heart rate." },
  { key: "duration", label: "Duration", icon: "time-outline", accent: "#64748B",
    desc: "Belt time for the session, in minutes." },
  { key: "kcal", label: "Calories", icon: "flame", accent: "#F97316",
    desc: "Energy burned, as MyZone calculates it from your heart rate and profile." },
];

function WhereRow({ icon, accent, title, sub, onPress, testID }: any) {
  return (
    <Pressable
      testID={testID}
      onPress={onPress}
      style={{ flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.panel, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, padding: space.md }}
    >
      <View style={{ width: 40, height: 40, borderRadius: radius.sm, backgroundColor: accent + "22", alignItems: "center", justifyContent: "center" }}>
        <Ionicons name={icon} size={20} color={accent} />
      </View>
      <View style={{ flex: 1 }}>
        <AppText variant="h3" style={{ fontSize: 15 }}>{title}</AppText>
        <AppText variant="small" style={{ marginTop: 2, color: colors.faint }}>{sub}</AppText>
      </View>
      <Feather name="chevron-right" size={18} color={colors.faint} />
    </Pressable>
  );
}

export default function MyZone() {
  const router = useRouter();

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="myzone-screen">
      <Header title="MyZone" subtitle="Belt data, logged with your sessions" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card style={{ alignItems: "center", paddingVertical: space.xl, backgroundColor: "#000", borderColor: MYZONE_RED + "55" }}>
          <Image source={MYZONE_LOGO} style={{ width: 64, height: 64 }} resizeMode="contain" />
          <AppText variant="h3" style={{ marginTop: space.md, color: "#fff" }}>Wear the belt, log the numbers</AppText>
          <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
            MyZone doesn't hand your belt data to other apps, so there's no account to link.
            Read the four numbers off your MyZone app after training and type them into the
            session you just finished — they're saved with that session and feed your progress.
          </AppText>
        </Card>

        <AppText variant="label">What to enter</AppText>
        {METRICS.map((m) => (
          <Card key={m.key} testID={`myzone-metric-${m.key}`}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <View style={{ width: 32, height: 32, borderRadius: 16, backgroundColor: m.accent + "22", alignItems: "center", justifyContent: "center" }}>
                <Ionicons name={m.icon as any} size={16} color={m.accent} />
              </View>
              <AppText style={{ fontFamily: font.displaySemi, fontSize: 15, color: colors.onSurface }}>{m.label}</AppText>
            </View>
            <AppText variant="small" style={{ marginTop: 6, color: colors.subtle, lineHeight: 19 }}>{m.desc}</AppText>
          </Card>
        ))}

        <AppText variant="label" style={{ marginTop: space.sm }}>Where to enter it</AppText>
        <WhereRow
          testID="myzone-go-programs" icon="grid" accent={colors.brand}
          title="Strength sessions" sub="Open a session from Programs — MyZone sits under the pods"
          onPress={() => router.push("/(member)/programs")}
        />
        <WhereRow
          testID="myzone-go-boxing" icon="hand-left" accent="#F472B6"
          title="Boxing" sub="The Hyper Chamber logs MyZone only — no machines to track"
          onPress={() => router.push("/(member)/boxing")}
        />

        <Card testID="myzone-tip">
          <View style={{ flexDirection: "row", gap: 10 }}>
            <Ionicons name="bulb-outline" size={18} color={colors.brand} />
            <AppText variant="small" style={{ flex: 1, color: colors.subtle, lineHeight: 19 }}>
              Chasing effort rather than MEPs? MEPs reward time in the higher zones, so a long
              easy session and a short hard one can land in the same place. Log both and let the
              trend tell the story.
            </AppText>
          </View>
        </Card>
      </ScrollView>
    </View>
  );
}

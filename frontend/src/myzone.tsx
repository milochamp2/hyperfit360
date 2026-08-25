import { View, TextInput, Image } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { AppText } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const MYZONE_LOGO = require("@/assets/images/myzone.png");

export type MyZoneValues = { meps: string; effort: string; duration: string; kcal: string };

export function emptyMyZone(): MyZoneValues {
  return { meps: "", effort: "", duration: "", kcal: "" };
}

// Accepts backend values (numbers/null) and returns string form for inputs.
export function myZoneFromLog(log: any): MyZoneValues {
  return {
    meps: log?.meps != null ? String(log.meps) : "",
    effort: log?.effort != null ? String(log.effort) : "",
    duration: log?.duration_min != null ? String(log.duration_min) : "",
    kcal: log?.kcal != null ? String(log.kcal) : "",
  };
}

export function myZonePayload(v: MyZoneValues) {
  return {
    meps: v.meps ? parseInt(v.meps) : null,
    effort: v.effort ? parseInt(v.effort) : null,
    duration_min: v.duration ? parseInt(v.duration) : null,
    kcal: v.kcal ? parseInt(v.kcal) : null,
  };
}

function fmtDuration(mins: string) {
  const m = parseInt(mins);
  if (!m || m <= 0) return null;
  const h = Math.floor(m / 60);
  const r = m % 60;
  return h > 0 ? `${h}h ${r}m` : `${r}m`;
}

function Cell({ icon, iconColor, iconBg, label, value, onChange, suffix, hint, testID, useLogo }: any) {
  return (
    <View style={{ flex: 1 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginBottom: 8 }}>
        {useLogo ? (
          <Image source={MYZONE_LOGO} style={{ width: 20, height: 20 }} resizeMode="contain" />
        ) : (
          <View style={{ width: 20, height: 20, borderRadius: 10, backgroundColor: iconBg, alignItems: "center", justifyContent: "center" }}>
            <Ionicons name={icon} size={12} color={iconColor} />
          </View>
        )}
        <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.onSurface }}>{label}</AppText>
      </View>
      <View style={{ flexDirection: "row", alignItems: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border }}>
        <TextInput
          testID={testID} value={value} onChangeText={onChange} keyboardType="number-pad"
          placeholder="0" placeholderTextColor={colors.faint}
          style={{ flex: 1, height: 52, textAlign: "center", color: colors.onSurface, fontFamily: font.display, fontSize: 26 }}
        />
        {suffix ? <AppText style={{ color: colors.subtle, fontFamily: font.displaySemi, fontSize: 16, paddingRight: 12 }}>{suffix}</AppText> : null}
      </View>
      {hint ? <AppText variant="small" style={{ color: colors.brand, marginTop: 4, textAlign: "center" }}>{hint}</AppText> : null}
    </View>
  );
}

export function MyZoneMetrics({ values, onChange, testID = "myzone" }: {
  values: MyZoneValues;
  onChange: (v: MyZoneValues) => void;
  testID?: string;
}) {
  const set = (k: keyof MyZoneValues) => (t: string) => onChange({ ...values, [k]: t.replace(/[^0-9]/g, "") });
  const dur = fmtDuration(values.duration);
  return (
    <View testID={testID} style={{ backgroundColor: "#000", borderRadius: radius.lg, borderWidth: 1, borderColor: "#E11D2A55", padding: space.lg, gap: space.md }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
        <Image source={MYZONE_LOGO} style={{ width: 26, height: 26 }} resizeMode="contain" />
        <AppText variant="h3" style={{ fontSize: 16, color: "#fff" }}>MyZone Tracking</AppText>
      </View>
      <AppText variant="small" style={{ color: "#9AA5B1", marginTop: -6 }}>Enter your belt data for this session.</AppText>
      <View style={{ flexDirection: "row", gap: 12 }}>
        <Cell label="MEPs" useLogo value={values.meps} onChange={set("meps")} testID={`${testID}-meps`} />
        <Cell label="Effort" icon="ellipse" iconColor="#fff" iconBg="#2563EB" value={values.effort} onChange={set("effort")} suffix="%" testID={`${testID}-effort`} />
      </View>
      <View style={{ flexDirection: "row", gap: 12 }}>
        <Cell label="Duration" icon="time-outline" iconColor="#fff" iconBg="#334155" value={values.duration} onChange={set("duration")} suffix="min" hint={dur} testID={`${testID}-duration`} />
        <Cell label="Kcal" icon="flame" iconColor="#fff" iconBg="#F97316" value={values.kcal} onChange={set("kcal")} testID={`${testID}-kcal`} />
      </View>
    </View>
  );
}

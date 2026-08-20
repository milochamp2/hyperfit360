import React from "react";
import {
  View, Text, StyleSheet, Pressable, TextInput, ActivityIndicator,
  ScrollView, StyleProp, ViewStyle, TextStyle, Platform,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import Svg, { Circle } from "react-native-svg";
import { colors, space, radius, font, severityColor } from "@/src/theme";

// ---------------- Text ----------------
type TextVariant = "display" | "h1" | "h2" | "h3" | "label" | "body" | "small" | "mono" | "serif";
const TEXT_STYLES: Record<TextVariant, TextStyle> = {
  display: { fontFamily: font.display, fontSize: 40, color: colors.onSurface, letterSpacing: -0.5 },
  h1: { fontFamily: font.display, fontSize: 30, color: colors.onSurface },
  h2: { fontFamily: font.displaySemi, fontSize: 22, color: colors.onSurface },
  h3: { fontFamily: font.displaySemi, fontSize: 18, color: colors.onSurface },
  label: { fontFamily: font.displayMed, fontSize: 12, color: colors.subtle, letterSpacing: 1.2, textTransform: "uppercase" },
  body: { fontFamily: font.body, fontSize: 14, color: colors.muted, lineHeight: 20 },
  small: { fontFamily: font.body, fontSize: 12, color: colors.subtle },
  mono: { fontFamily: font.body, fontSize: 14, color: colors.onSurface },
  serif: { fontFamily: font.serif, fontSize: 16, color: colors.muted, letterSpacing: 2 },
};
export function AppText({
  variant = "body", style, children, ...rest
}: { variant?: TextVariant; style?: StyleProp<TextStyle>; children: React.ReactNode } & any) {
  return <Text style={[TEXT_STYLES[variant], style]} {...rest}>{children}</Text>;
}

// ---------------- Screen ----------------
export function Screen({ children, style, edges = ["top"], testID }: any) {
  return (
    <SafeAreaView style={[styles.screen, style]} edges={edges} testID={testID}>
      {children}
    </SafeAreaView>
  );
}

// ---------------- Header ----------------
export function Header({ title, subtitle, right, onBack, testID }: any) {
  return (
    <View style={styles.header} testID={testID}>
      <View style={{ flexDirection: "row", alignItems: "center", flex: 1 }}>
        {onBack ? (
          <Pressable onPress={onBack} style={styles.backBtn} testID="header-back" hitSlop={10}>
            <Ionicons name="chevron-back" size={24} color={colors.onSurface} />
          </Pressable>
        ) : null}
        <View style={{ flex: 1 }}>
          {typeof title === "string" ? <AppText variant="h2">{title}</AppText> : title}
          {subtitle ? <AppText variant="small" style={{ marginTop: 2 }}>{subtitle}</AppText> : null}
        </View>
      </View>
      {right}
    </View>
  );
}

// ---------------- Logo ----------------
export function Logo({ size = 30 }: { size?: number }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center" }}>
      <Text style={{ fontFamily: font.display, fontSize: size, color: colors.onSurface, fontStyle: "italic" }}>
        HYPER
      </Text>
      <View>
        <Text
          style={{
            fontFamily: font.display, fontSize: size, fontStyle: "italic",
            color: "transparent", letterSpacing: 0,
            ...Platform.select({
              web: { WebkitTextStroke: `1.4px ${colors.onSurface}` } as any,
              default: {},
            }),
          }}
        >
          FIT
        </Text>
        {/* Native outline fallback: overlay stroked via border trick not possible on text; use dim fill */}
        {Platform.OS !== "web" ? (
          <Text
            style={{
              position: "absolute", right: 0, fontFamily: font.display, fontSize: size,
              fontStyle: "italic", color: "rgba(255,255,255,0.28)",
            }}
          >
            FIT
          </Text>
        ) : null}
      </View>
      <Text style={{ fontFamily: font.display, fontSize: size, color: colors.brand, fontStyle: "italic" }}>
        360
      </Text>
    </View>
  );
}

export function Motto({ style }: any) {
  return <AppText variant="serif" style={[{ color: colors.brand }, style]}>SELF. CARE. CLUB.</AppText>;
}

// ---------------- Card ----------------
export function Card({ children, style, onPress, testID }: any) {
  const Comp: any = onPress ? Pressable : View;
  return (
    <Comp
      testID={testID}
      onPress={onPress}
      style={({ pressed }: any) => [styles.card, style, onPress && pressed ? { opacity: 0.85 } : null]}
    >
      {children}
    </Comp>
  );
}

// ---------------- Button ----------------
export function Button({
  title, onPress, variant = "primary", icon, loading, disabled, style, testID, small,
}: any) {
  const bg = variant === "primary" ? colors.brand : variant === "ghost" ? "transparent" : colors.panel2;
  const fg = variant === "primary" ? colors.onBrand : colors.onSurface;
  return (
    <Pressable
      testID={testID}
      disabled={disabled || loading}
      onPress={() => {
        if (Platform.OS !== "web") Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
        onPress?.();
      }}
      style={({ pressed }) => [
        styles.btn,
        small && { paddingVertical: 9, paddingHorizontal: 14 },
        { backgroundColor: bg },
        variant === "ghost" && { borderWidth: 1, borderColor: colors.borderStrong },
        (disabled || loading) && { opacity: 0.5 },
        pressed && { transform: [{ scale: 0.98 }] },
        style,
      ]}
    >
      {loading ? (
        <ActivityIndicator color={fg} />
      ) : (
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
          {icon ? <Feather name={icon} size={small ? 15 : 17} color={fg} /> : null}
          <Text style={{ fontFamily: font.displaySemi, fontSize: small ? 14 : 16, color: fg, letterSpacing: 0.5 }}>
            {title}
          </Text>
        </View>
      )}
    </Pressable>
  );
}

// ---------------- Chip row ----------------
export function ChipRow({ items, value, onChange, testIDPrefix = "chip" }: any) {
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={{ gap: space.sm, paddingHorizontal: space.lg }}
      style={{ maxHeight: 56 }}
    >
      {items.map((it: any) => {
        const active = value === it.value;
        return (
          <Pressable
            key={it.value}
            testID={`${testIDPrefix}-${it.value}`}
            onPress={() => onChange(it.value)}
            style={[styles.chip, active && { backgroundColor: colors.brand, borderColor: colors.brand }]}
          >
            <Text style={{ fontFamily: font.displayMed, fontSize: 13, color: active ? colors.onBrand : colors.muted }}>
              {it.label}
            </Text>
          </Pressable>
        );
      })}
    </ScrollView>
  );
}

// ---------------- Tag ----------------
export function Tag({ label, severity, style }: any) {
  const c = severityColor(severity);
  return (
    <View style={[styles.tag, { borderColor: c, backgroundColor: c + "22" }, style]}>
      <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: c }} />
      <Text style={{ fontFamily: font.body, fontSize: 11, color: c }}>{label}</Text>
    </View>
  );
}

// ---------------- Ring ----------------
export function Ring({ value, max, size = 72, label, sublabel }: any) {
  const stroke = 7;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(1, max ? value / max : 0));
  return (
    <View style={{ alignItems: "center" }}>
      <Svg width={size} height={size}>
        <Circle cx={size / 2} cy={size / 2} r={r} stroke={colors.panel2} strokeWidth={stroke} fill="none" />
        <Circle
          cx={size / 2} cy={size / 2} r={r} stroke={colors.brand} strokeWidth={stroke} fill="none"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)} strokeLinecap="round"
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </Svg>
      <View style={{ position: "absolute", top: 0, bottom: 0, justifyContent: "center", alignItems: "center", width: size, height: size }}>
        <Text style={{ fontFamily: font.display, fontSize: 20, color: colors.onSurface }}>{label}</Text>
        {sublabel ? <Text style={{ fontFamily: font.body, fontSize: 9, color: colors.subtle }}>{sublabel}</Text> : null}
      </View>
    </View>
  );
}

// ---------------- Stat ----------------
export function Stat({ label, value, unit, accent }: any) {
  return (
    <View style={{ flex: 1 }}>
      <View style={{ flexDirection: "row", alignItems: "flex-end" }}>
        <Text style={{ fontFamily: font.display, fontSize: 26, color: accent ? colors.brand : colors.onSurface }}>{value}</Text>
        {unit ? <Text style={{ fontFamily: font.body, fontSize: 12, color: colors.subtle, marginBottom: 5, marginLeft: 2 }}>{unit}</Text> : null}
      </View>
      <AppText variant="label" style={{ marginTop: 2 }}>{label}</AppText>
    </View>
  );
}

// ---------------- Rating 1-5 ----------------
export function Rating({ value, onChange, testID }: any) {
  return (
    <View style={{ flexDirection: "row", gap: space.sm }} testID={testID}>
      {[1, 2, 3, 4, 5].map((n) => {
        const active = value === n;
        return (
          <Pressable
            key={n}
            testID={`${testID}-${n}`}
            onPress={() => {
              if (Platform.OS !== "web") Haptics.selectionAsync().catch(() => {});
              onChange(n);
            }}
            style={[styles.ratingDot, active && { backgroundColor: colors.brand, borderColor: colors.brand }]}
          >
            <Text style={{ fontFamily: font.displaySemi, fontSize: 16, color: active ? colors.onBrand : colors.subtle }}>{n}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

// ---------------- Field ----------------
export function Field({ label, error, style, ...rest }: any) {
  return (
    <View style={[{ marginBottom: space.md }, style]}>
      {label ? <AppText variant="label" style={{ marginBottom: 6 }}>{label}</AppText> : null}
      <TextInput
        placeholderTextColor={colors.faint}
        style={styles.input}
        {...rest}
      />
      {error ? <AppText variant="small" style={{ color: colors.error, marginTop: 4 }}>{error}</AppText> : null}
    </View>
  );
}

// ---------------- Avatar ----------------
export function Avatar({ name, size = 40 }: any) {
  const initials = (name || "?").split(" ").map((s: string) => s[0]).slice(0, 2).join("").toUpperCase();
  return (
    <View style={{ width: size, height: size, borderRadius: size / 2, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: colors.brandSecondary }}>
      <Text style={{ fontFamily: font.displaySemi, fontSize: size * 0.38, color: colors.brand }}>{initials}</Text>
    </View>
  );
}

// ---------------- Misc ----------------
export function SectionTitle({ title, right }: any) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.md }}>
      <AppText variant="label">{title}</AppText>
      {right}
    </View>
  );
}

export function Loading({ testID }: any) {
  return (
    <View style={styles.center} testID={testID}>
      <ActivityIndicator color={colors.brand} size="large" />
    </View>
  );
}

export function EmptyState({ icon = "inbox", title, subtitle, testID }: any) {
  return (
    <View style={styles.center} testID={testID}>
      <View style={styles.emptyIcon}>
        <Feather name={icon} size={30} color={colors.brand} />
      </View>
      <AppText variant="h3" style={{ marginTop: space.md }}>{title}</AppText>
      {subtitle ? <AppText variant="body" style={{ textAlign: "center", marginTop: 6, maxWidth: 280 }}>{subtitle}</AppText> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.surface },
  header: {
    flexDirection: "row", alignItems: "center", justifyContent: "space-between",
    paddingHorizontal: space.lg, paddingVertical: space.md,
    borderBottomWidth: 1, borderBottomColor: colors.border, backgroundColor: colors.surface,
  },
  backBtn: { marginRight: space.sm, marginLeft: -6 },
  card: {
    backgroundColor: colors.panel, borderRadius: radius.lg, padding: space.lg,
    borderWidth: 1, borderColor: colors.border,
  },
  btn: {
    height: 52, borderRadius: radius.md, alignItems: "center", justifyContent: "center",
    paddingHorizontal: space.lg,
  },
  chip: {
    flexShrink: 0, height: 36, paddingHorizontal: 16, borderRadius: radius.pill,
    borderWidth: 1, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center",
    backgroundColor: colors.panel,
  },
  tag: {
    flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: 10, paddingVertical: 5,
    borderRadius: radius.sm, borderWidth: 1,
  },
  ratingDot: {
    width: 48, height: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.borderStrong,
    alignItems: "center", justifyContent: "center", backgroundColor: colors.panel,
  },
  input: {
    backgroundColor: colors.panel, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md,
    paddingHorizontal: space.md, paddingVertical: 14, color: colors.onSurface, fontFamily: font.body, fontSize: 15,
  },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: space.xl },
  emptyIcon: {
    width: 64, height: 64, borderRadius: 32, backgroundColor: colors.brandDim,
    alignItems: "center", justifyContent: "center",
  },
});

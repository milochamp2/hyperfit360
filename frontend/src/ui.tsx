import React from "react";
import {
  View, Text, StyleSheet, Pressable, TextInput, ActivityIndicator,
  ScrollView, StyleProp, ViewStyle, TextStyle, TextProps, Platform, Image,
} from "react-native";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { BlurView } from "expo-blur";

// Rounding lives here because the blur layer has to carry it too:
// backdrop-filter makes its own containing block, so a rounded parent
// with overflow:hidden still renders square corners behind it.
const GLASS_RADIUS = 34;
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
}: { variant?: TextVariant; style?: StyleProp<TextStyle>; children?: React.ReactNode } & TextProps) {
  return <Text style={[TEXT_STYLES[variant], style]} {...rest}>{children}</Text>;
}

// ---------------- Tab bar ----------------
/**
 * Tab bar sizing that survives leaving a phone.
 *
 * The height and bottom padding used to be hard-coded at 84/28 for an iPhone
 * home indicator. Anywhere without one - web, Android with gesture nav off -
 * that 28px of padding pushes the labels past the bar's own height and they
 * get clipped. Reading the real inset makes the bar exactly as tall as the
 * device needs.
 *
 * Call from inside a component: it depends on the safe-area context.
 */
export function useTabBarStyle() {
  const insets = useSafeAreaInsets();
  const bottom = Math.max(insets.bottom, TAB_BAR_MIN_PAD);
  return {
    backgroundColor: colors.panel,
    borderTopColor: colors.border,
    borderTopWidth: 1,
    // height has to cover BOTH paddings plus the content, or the labels render
    // outside the bar and get clipped - which is exactly what happened when the
    // top padding was left out of this sum.
    height: TAB_BAR_PAD_TOP + TAB_BAR_CONTENT + bottom,
    paddingTop: TAB_BAR_PAD_TOP,
    paddingBottom: bottom,
  };
}

// Icon (24) + the gap under it (4) + a label line at 11px (~16), plus a few
// pixels spare so a larger system font does not immediately clip. This matches
// the 48px the old hard-coded iOS layout actually gave its content.
const TAB_BAR_CONTENT = 48;
const TAB_BAR_PAD_TOP = 8;
const TAB_BAR_MIN_PAD = 10;   // breathing room where there is no inset to respect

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
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.header, { paddingTop: insets.top + space.sm }]} testID={testID}>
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
const HF_LOGO = require("../assets/images/hf360-wordmark.png");
// The wordmark's own proportions, measured from the asset (900 x 133).
const LOGO_ASPECT = 900 / 133;

export function Logo({ size = 24 }: { size?: number }) {
  // `size` is the mark's height; width follows from its aspect ratio. No corner
  // rounding - this is a transparent-backed wordmark, not a square app tile.
  // maxWidth stops it overflowing on narrow screens at the larger sizes.
  return (
    <Image
      source={HF_LOGO}
      resizeMode="contain"
      style={{ height: size, width: size * LOGO_ASPECT, maxWidth: "100%" }}
    />
  );
}

export function Motto({ style }: any) {
  return <AppText variant="serif" style={[{ color: colors.onSurface, fontFamily: font.montserrat }, style]}>SELF. CARE. CLUB.</AppText>;
}

// ---------------- Card ----------------
export function Card({ children, style, onPress, testID }: any) {
  // Only a Pressable takes a function style. A View given one drops it
  // silently, which took every card without an onPress - almost all of them -
  // down to transparent, unpadded text with the caller's own style ignored too.
  // Glass, just below, has always branched like this.
  if (onPress) {
    return (
      <Pressable
        testID={testID}
        onPress={onPress}
        style={({ pressed }: any) => [styles.card, style, pressed ? { opacity: 0.85 } : null]}
      >
        {children}
      </Pressable>
    );
  }
  return <View testID={testID} style={[styles.card, style]}>{children}</View>;
}

// ---------------- Glass ----------------
// A frosted panel for content sitting on photography. Real backdrop blur does
// most of the legibility work, so the tint underneath can stay far lighter than
// an opaque card would need to be - the picture still reads through it.
export function Glass({ children, style, contentStyle, onPress, testID, intensity = 32 }: any) {
  // Only Pressable resolves a function style. Handing one to a View silently
  // drops it, which is how the non-tappable panels lost their border and radius.
  const inner = (
    <>
      <BlurView intensity={intensity} tint="dark"
        style={[StyleSheet.absoluteFill, { borderRadius: GLASS_RADIUS }]} />
      <View style={[styles.glassInner, contentStyle]}>{children}</View>
    </>
  );
  if (onPress) {
    return (
      <Pressable
        testID={testID}
        onPress={onPress}
        style={({ pressed }: any) => [styles.glass, style, pressed ? { opacity: 0.9 } : null]}
      >
        {inner}
      </Pressable>
    );
  }
  return <View testID={testID} style={[styles.glass, style]}>{inner}</View>;
}

// ---------------- Button ----------------
export function Button({
  title, onPress, variant = "primary", icon, loading, disabled, style, testID, small,
}: any) {
  // "danger" exists so a destructive action cannot be mistaken for a neutral one;
  // without it such a button falls through to the plain secondary styling.
  const bg = variant === "primary" ? colors.brand
    : variant === "danger" ? colors.error
    : variant === "ghost" ? "transparent"
    : colors.panel2;
  const fg = variant === "primary" ? colors.onBrand
    : variant === "danger" ? "#fff"
    : colors.onSurface;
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

// ---------------- Progress bar ----------------
export function ProgressBar({ value, color, height = 8, track, style }: any) {
  const pct = Math.max(0, Math.min(100, value || 0));
  return (
    <View style={[{ height, borderRadius: height / 2, backgroundColor: track || colors.panel2, overflow: "hidden" }, style]}>
      <View style={{ width: `${pct}%`, height: "100%", backgroundColor: color || colors.brand, borderRadius: height / 2 }} />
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
export function Avatar({ name, size = 40, uri }: any) {
  const initials = (name || "?").split(" ").map((s: string) => s[0]).slice(0, 2).join("").toUpperCase();
  const frame = {
    width: size, height: size, borderRadius: size / 2,
    backgroundColor: colors.brandDim, alignItems: "center" as const,
    justifyContent: "center" as const, overflow: "hidden" as const,
    borderWidth: 1, borderColor: colors.brandSecondary,
  };
  // Initials remain the fallback: a member with no photo, or one whose image
  // fails to load, still gets a filled circle rather than an empty hole.
  return (
    <View style={frame}>
      {uri ? (
        <Image source={{ uri }} style={{ width: size, height: size }} resizeMode="cover" />
      ) : (
        <Text style={{ fontFamily: font.displaySemi, fontSize: size * 0.38, color: colors.brand }}>{initials}</Text>
      )}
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
  glass: {
    borderRadius: GLASS_RADIUS, overflow: "hidden",
    borderWidth: 1, borderColor: "rgba(255,255,255,0.16)",
  },
  glassInner: {
    borderRadius: GLASS_RADIUS,
    // panel2 rather than panel, at a lower alpha: a lighter, more transparent
    // frost. The edge is lifted to match, or it disappears against the fill.
    padding: space.xl, backgroundColor: "rgba(26,33,41,0.10)",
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

import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Pressable, Linking, Image, StyleSheet, LayoutAnimation, Platform, UIManager } from "react-native";
import { LinearGradient } from "expo-linear-gradient";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Glass, Loading, Logo, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { GYM_FRONT } from "@/src/home-bg";

const openUrl = (url: string) => Linking.openURL(url).catch(() => {});

if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}


function greeting() {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}
const DATE_FMT = new Date().toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });

/** Coaches enter an ISO day; members should read a real date. */
function prettyDate(iso?: string) {
  if (!iso) return "Date to be confirmed";
  const d = new Date(`${iso}T00:00:00`);
  if (isNaN(d.getTime())) return iso;          // free text from an older event
  return d.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
}

/** "Today" and "Tomorrow" are what people actually act on. */
function whenLabel(iso?: string) {
  if (!iso) return null;
  const d = new Date(`${iso}T00:00:00`);
  if (isNaN(d.getTime())) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const days = Math.round((d.getTime() - today.getTime()) / 86400000);
  if (days === 0) return "Today";
  if (days === 1) return "Tomorrow";
  if (days > 1 && days < 7) return `In ${days} days`;
  return null;
}

export default function Home() {
  const { user } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const [gym, setGym] = useState<any>(null);
  const [programs, setPrograms] = useState<any>(null);
  const [events, setEvents] = useState<any[]>([]);
  const [openProgram, setOpenProgram] = useState<string | null>(null);
  const [unread, setUnread] = useState(0);
  const [checkin, setCheckin] = useState<any>(null);
  const [pickerOpen, setPickerOpen] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api.get("/member/home"));
    } catch {}
    try { setGym(await api.get("/member/gym")); } catch {}
    try { setPrograms(await api.get("/member/classes")); } catch {}
    try { setEvents((await api.get("/community/events")).events || []); } catch {}
    try { setUnread((await api.get("/community/unread")).unread_mentions || 0); } catch {}
    try { setCheckin(await api.get("/member/checkin/current")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const onRefresh = async () => { setRefreshing(true); await load(); setRefreshing(false); };

  if (!data) return <Loading testID="home-loading" />;
  const first = (user?.name || "there").split(" ")[0];
  const g = gym?.gym;
  const w = gym?.welcome;

  // Only things a member can actually open. Info-only classes (Hybrid, Boxing)
  // have no destination, so they stay described-but-not-listed.
  const startable: any[] = [];
  for (const c of programs?.classes || []) {
    if (c.info_only) continue;
    if (c.route) {
      startable.push({ key: c.key, title: c.title, sub: c.tag, icon: c.icon, accent: c.accent, route: c.route });
    }
    for (const s of c.sessions || []) {
      startable.push({
        key: s.session_id, title: s.title, icon: c.icon, accent: c.accent,
        sub: `Week ${Math.min(s.next_week, s.weeks || s.next_week)}${s.weeks ? ` of ${s.weeks}` : ""} · ${s.pods} pods`,
        route: `/session/${s.session_id}?week=${s.next_week}`,
      });
    }
  }
  for (const p of programs?.pathways || []) {
    startable.push({ key: p.key, title: p.title, sub: p.sub, icon: p.icon, accent: p.accent, route: p.route });
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="member-home">
      {/* The Mitcham shopfront, fixed behind the page. The scrim is heaviest at
          the top, where the illuminated sign would otherwise blow out under the
          greeting, and lightest at the bottom where the photo is already dark. */}
      <View style={StyleSheet.absoluteFill} pointerEvents="none" testID="home-backdrop">
        {/* flex sizing rather than absoluteFill: cover only scales the image
            when the element has real layout dimensions, otherwise it renders
            at native size anchored top-left. */}
        <Image source={GYM_FRONT} style={{ flex: 1, width: "100%" }} resizeMode="cover" />
        <LinearGradient
          colors={["rgba(8,11,13,0.74)", "rgba(8,11,13,0.66)", "rgba(8,11,13,0.52)"]}
          style={StyleSheet.absoluteFill}
        />
      </View>

      <ScrollView
        contentContainerStyle={{ padding: space.lg, paddingTop: 56, paddingBottom: 40, gap: space.md }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.brand} />}
      >
        {/* Top line: the brand statement at the left, the avatar at the right. */}
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}>
          {g ? (
            <View testID="home-tagline" style={{ flex: 1 }}>
              <AppText style={{ fontFamily: font.display, fontSize: 22, lineHeight: 24, color: colors.onSurface }}>
                {g.tagline}
              </AppText>
              <AppText style={{ fontFamily: font.montserrat, fontSize: 11, letterSpacing: 2.5, color: colors.onSurface, marginTop: 4 }}>
                {g.sub_tagline?.toUpperCase()}
              </AppText>
            </View>
          ) : <View style={{ flex: 1 }} />}
          <Pressable onPress={() => router.push("/(member)/profile")} testID="home-avatar" hitSlop={8}>
            <Avatar name={user?.name} uri={user?.avatar} size={42} />
          </Pressable>
        </View>

        {/* Left-aligned so its leading edge lines up with "Train Different" above. */}
        <View style={{ alignItems: "flex-start", marginTop: space.xs }}>
          <Logo size={48} />
        </View>

        <View>
          <AppText variant="h1">{`${greeting()}, ${first}`}</AppText>
          <AppText variant="small">{DATE_FMT}</AppText>
        </View>

        {/* Unread mentions lead to Community; events do not, so they are
            separate rows rather than one line that had to serve both. */}
        {unread > 0 ? (
          <Glass testID="home-mentions" onPress={() => router.push("/(member)/community")}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 42, height: 42, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="chatbubbles-outline" size={21} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <AppText variant="h3" style={{ fontSize: 15 }}>Community</AppText>
                  <View style={{ backgroundColor: colors.error, borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 1 }}>
                    <AppText style={{ color: "#fff", fontFamily: font.displaySemi, fontSize: 11 }}>{unread}</AppText>
                  </View>
                </View>
                <AppText variant="small" style={{ marginTop: 2, color: colors.subtle }} numberOfLines={1}>
                  {unread} new mention{unread > 1 ? "s" : ""}
                </AppText>
              </View>
              <Feather name="chevron-right" size={18} color={colors.brand} />
            </View>
          </Glass>
        ) : null}

        {/* Upcoming events, posted by the coaches from their Events tab. The
            server already drops anything in the past and sorts soonest first,
            so this renders the list as given. */}
        {events.length ? (
          <Glass testID="home-events">
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 42, height: 42, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="calendar" size={21} color={colors.brand} />
              </View>
              <AppText variant="h3" style={{ flex: 1, fontSize: 15 }}>Upcoming events</AppText>
            </View>

            {events.slice(0, 4).map((ev: any, i: number) => {
              const soon = whenLabel(ev.date);
              return (
                <View
                  key={ev.id}
                  testID={`home-event-${ev.id}`}
                  style={{
                    marginTop: space.md, paddingTop: i === 0 ? 0 : space.md,
                    borderTopWidth: i === 0 ? 0 : 1, borderTopColor: colors.border,
                  }}
                >
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <AppText variant="body" style={{ color: colors.onSurface, fontFamily: font.displaySemi }}>
                      {ev.title}
                    </AppText>
                    {soon ? (
                      <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 2 }}>
                        <AppText style={{ fontFamily: font.displaySemi, fontSize: 10, color: colors.brand }}>{soon}</AppText>
                      </View>
                    ) : null}
                  </View>

                  <AppText variant="small" style={{ color: colors.subtle, marginTop: 3 }}>
                    {prettyDate(ev.date)}{ev.time_label ? ` · ${ev.time_label}` : ""}
                  </AppText>

                  {ev.location ? (
                    <View style={{ flexDirection: "row", alignItems: "center", gap: 5, marginTop: 3 }}>
                      <Ionicons name="location-outline" size={13} color={colors.faint} />
                      <AppText variant="small" style={{ color: colors.faint }}>{ev.location}</AppText>
                    </View>
                  ) : null}

                  {ev.photo_url ? (
                    <Image
                      testID={`home-event-photo-${ev.id}`}
                      source={{ uri: ev.photo_thumb || ev.photo_url }}
                      style={{ width: "100%", height: 140, borderRadius: radius.md, marginTop: space.sm, backgroundColor: colors.panel2 }}
                      resizeMode="cover"
                    />
                  ) : null}

                  {ev.body ? (
                    <AppText variant="small" style={{ color: colors.subtle, marginTop: 5, lineHeight: 18 }}>
                      {ev.body}
                    </AppText>
                  ) : null}
                </View>
              );
            })}

            {events.length > 4 ? (
              <AppText variant="small" style={{ color: colors.faint, marginTop: space.md }}>
                +{events.length - 4} more coming up
              </AppText>
            ) : null}
          </Glass>
        ) : null}

        {/* Who we are, then the programs — written rather than listed.
            Photography sits behind the two prose blocks when the files exist. */}
        {g ? (
          <Glass testID="home-about" style={{ borderColor: colors.brand + "66" }}>
            {w ? (
              <>
                <AppText variant="h3" style={{ fontSize: 18 }}>{w.heading}</AppText>
                <AppText variant="body" style={{ marginTop: 6, color: colors.muted, lineHeight: 21, textAlign: "justify" }}>
                  {w.intro}
                </AppText>
              </>
            ) : (
              <AppText variant="body" style={{ marginTop: space.sm, color: colors.muted, lineHeight: 21 }}>{g.positioning}</AppText>
            )}
          </Glass>
        ) : null}

        {w ? (
          <>
            <AppText variant="label" style={{ marginTop: space.sm }}>{w.programs_lead}</AppText>
            {w.programs.map((pr: any) => {
              const open = openProgram === pr.key;
              return (
                <Glass
                  key={pr.key}
                  testID={`welcome-${pr.key}`}
                  onPress={() => {
                    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
                    setOpenProgram(open ? null : pr.key);
                  }}
                >
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                    <View style={{ width: 34, height: 34, borderRadius: radius.sm, backgroundColor: pr.accent + "22", alignItems: "center", justifyContent: "center" }}>
                      <Ionicons name={pr.icon as any} size={18} color={pr.accent} />
                    </View>
                    <AppText variant="h3" style={{ fontSize: 16, flex: 1 }}>{pr.title}</AppText>
                    <Feather name={open ? "chevron-up" : "chevron-down"} size={18} color={colors.faint} />
                  </View>
                  {open ? (
                    <AppText variant="body" style={{ marginTop: space.sm, color: colors.muted, lineHeight: 20, textAlign: "justify" }}>
                      {pr.desc}
                    </AppText>
                  ) : null}
                </Glass>
              );
            })}

            <AppText variant="label" style={{ marginTop: space.sm }}>{w.facilities_lead}</AppText>
            <Glass testID="home-facilities">
              <AppText variant="body" style={{ color: colors.muted, lineHeight: 20, textAlign: "justify" }}>
                {w.facilities}
              </AppText>
            </Glass>
          </>
        ) : null}

        {/* Your gym — address, the three different opening hours, call & directions */}
        {g ? (
          <>
            <AppText variant="label" style={{ marginTop: space.md }}>Your gym</AppText>
            <Glass testID="home-gym-info">
              <View style={{ flexDirection: "row", alignItems: "flex-start", gap: 10 }}>
                <Ionicons name="location-outline" size={18} color={colors.brand} style={{ marginTop: 2 }} />
                <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{g.address}</AppText>
              </View>

              <View style={{ height: 1, backgroundColor: colors.border, marginVertical: space.md }} />

              {g.hours?.map((h: any) => (
                <View key={h.label} style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: 5 }}>
                  <AppText variant="small" style={{ flex: 1 }}>{h.label}</AppText>
                  <AppText variant="small" style={{ color: h.always ? colors.success : colors.onSurface, fontFamily: font.displaySemi }}>
                    {h.value}
                  </AppText>
                </View>
              ))}

              <View style={{ flexDirection: "row", gap: space.sm, marginTop: space.md }}>
                <Pressable
                  testID="home-call"
                  onPress={() => openUrl(`tel:${g.phone}`)}
                  style={{ flex: 1, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 7, backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, paddingVertical: 11 }}
                >
                  <Ionicons name="call-outline" size={15} color={colors.brand} />
                  <AppText variant="small" style={{ color: colors.onSurface, fontFamily: font.displaySemi }}>Call</AppText>
                </Pressable>
                <Pressable
                  testID="home-directions"
                  onPress={() => openUrl(`https://maps.google.com/?q=${encodeURIComponent(g.maps_query || g.address)}`)}
                  style={{ flex: 1, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 7, backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, paddingVertical: 11 }}
                >
                  <Ionicons name="navigate-outline" size={15} color={colors.brand} />
                  <AppText variant="small" style={{ color: colors.onSurface, fontFamily: font.displaySemi }}>Directions</AppText>
                </Pressable>
              </View>
            </Glass>
          </>
        ) : null}

        {/* Start a program — a collapsed picker so Home stays an explainer.
            Everything selectable lives here; the cards above only describe. */}
        {startable.length ? (
          <Glass testID="home-programs" contentStyle={{ padding: 0 }} style={{ borderColor: colors.brand + "55" }}>
            <Pressable
              testID="home-programs-toggle"
              onPress={() => setPickerOpen((v) => !v)}
              style={{ flexDirection: "row", alignItems: "center", gap: 12, padding: space.lg }}
            >
              <View style={{ width: 46, height: 46, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name="play-circle-outline" size={24} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>Start a program</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>
                  {pickerOpen ? "Pick one to jump straight in" : `${startable.length} ready to go`}
                </AppText>
              </View>
              <Feather name={pickerOpen ? "chevron-up" : "chevron-down"} size={20} color={colors.brand} />
            </Pressable>

            {pickerOpen ? (
              <View testID="home-programs-list" style={{ paddingHorizontal: space.lg, paddingBottom: space.lg, gap: space.sm }}>
                <View style={{ height: 1, backgroundColor: colors.border, marginBottom: space.xs }} />
                {startable.map((o: any) => (
                  <Pressable
                    key={o.key}
                    testID={`home-program-${o.key}`}
                    onPress={() => router.push(o.route as any)}
                    style={{ flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: space.md }}
                  >
                    <View style={{ width: 38, height: 38, borderRadius: radius.sm, backgroundColor: o.accent + "22", alignItems: "center", justifyContent: "center" }}>
                      <Ionicons name={o.icon} size={19} color={o.accent} />
                    </View>
                    <View style={{ flex: 1 }}>
                      <AppText variant="h3" style={{ fontSize: 15 }}>{o.title}</AppText>
                      <AppText variant="small" style={{ marginTop: 2, color: colors.faint }}>{o.sub}</AppText>
                    </View>
                    <Feather name="chevron-right" size={17} color={colors.faint} />
                  </Pressable>
                ))}
              </View>
            ) : null}
          </Glass>
        ) : null}

        {/* Everything a member tracks, in one box. */}
        <AppText variant="label" style={{ marginTop: space.sm }}>Your tracking</AppText>
        <Glass testID="home-tracking" contentStyle={{ padding: 0 }}>
          {[
            { key: "nutrition", icon: "restaurant-outline", title: "Nutrition", sub: "Calories, macros and meals", route: "/(member)/nutrition" },
            { key: "recovery", icon: "pulse-outline", title: "Recovery", sub: "Daily readiness and recovery work", route: "/(member)/recovery" },
            { key: "partners", icon: "people-outline", title: "Partners", sub: "Osteo, nutrition and coaching", route: "/(member)/partners" },
          ].map((row, i) => (
            <Pressable
              key={row.key}
              testID={`home-track-${row.key}`}
              onPress={() => router.push(row.route as any)}
              style={{
                flexDirection: "row", alignItems: "center", gap: 12, padding: space.lg,
                borderTopWidth: i ? 1 : 0, borderTopColor: colors.border,
              }}
            >
              <View style={{ width: 38, height: 38, borderRadius: radius.sm, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name={row.icon as any} size={19} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>{row.title}</AppText>
                <AppText variant="small" style={{ marginTop: 2, color: colors.subtle }}>{row.sub}</AppText>
              </View>
              <Feather name="chevron-right" size={17} color={colors.faint} />
            </Pressable>
          ))}
        </Glass>

        {/* Coach check-in: the accountability line, kept at the bottom. */}
        {checkin ? (
          <Glass
            testID="home-checkin"
            onPress={() => router.push("/(member)/checkin")}
            style={{ borderColor: checkin.existing ? colors.border : colors.brand + "88" }}
          >
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <View style={{ width: 42, height: 42, borderRadius: radius.md, backgroundColor: checkin.existing ? colors.panel2 : colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Ionicons name={checkin.existing ? "checkmark-circle-outline" : "clipboard-outline"} size={21}
                  color={checkin.existing ? colors.success : colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 15 }}>Coach check-in</AppText>
                <AppText variant="small" style={{ marginTop: 2, color: colors.subtle }}>
                  {checkin.existing
                    ? `Week ${checkin.week} submitted${checkin.existing.coach_reply ? " · your coach replied" : " · awaiting your coach"}`
                    : `Week ${checkin.week} is open — tell your coach how it went`}
                </AppText>
              </View>
              <Feather name="chevron-right" size={18} color={checkin.existing ? colors.faint : colors.brand} />
            </View>
          </Glass>
        ) : null}

      </ScrollView>
    </View>
  );
}

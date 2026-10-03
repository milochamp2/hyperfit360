import { useCallback, useState } from "react";
import { View, ScrollView, RefreshControl, Image, Pressable } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { CLASS_LOGOS } from "@/src/class-logos";

const MYZONE_RED = "#E11D2A";
const WHATSAPP_GREEN = "#25D366";
const MYZONE_LOGO = require("@/assets/images/myzone.png");
// Strava's own orange, as their API agreement requires.
const STRAVA_ORANGE = "#FC4C02";
const STRAVA_LOGO = require("@/assets/images/strava-mark.png");

/** One program row. Collapsed by default; expands in place rather than navigating. */
function ProgramRow({ c, open, onToggle, router }: any) {
  const logo = CLASS_LOGOS[c.logo];
  const trackable = !c.info_only;

  return (
    <Card testID={`program-${c.key}`} style={{ padding: 0, overflow: "hidden" }}>
      <Pressable
        testID={`program-toggle-${c.key}`}
        onPress={onToggle}
        style={{ flexDirection: "row", alignItems: "center", gap: 14, padding: space.lg }}
      >
        <View style={{ width: 52, height: 52, borderRadius: radius.md, backgroundColor: logo ? "#000" : c.accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: c.accent + "55", overflow: "hidden" }}>
          {logo ? <Image source={logo} resizeMode="contain" style={{ width: 48, height: 48 }} />
                : <Ionicons name={c.icon} size={26} color={c.accent} />}
        </View>
        <View style={{ flex: 1 }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <AppText variant="h3" style={{ fontSize: 17 }}>{c.title}</AppText>
            <View style={{ backgroundColor: c.accent + "22", borderRadius: radius.pill, paddingHorizontal: 8, paddingVertical: 2 }}>
              <AppText style={{ color: c.accent, fontFamily: font.displaySemi, fontSize: 10 }}>{c.tag.toUpperCase()}</AppText>
            </View>
          </View>
          <AppText variant="small" style={{ marginTop: 3 }}>{c.blurb}</AppText>
        </View>
        <Feather name={open ? "chevron-up" : "chevron-down"} size={20} color={colors.faint} />
      </Pressable>

      {open ? (
        <View testID={`program-body-${c.key}`} style={{ paddingHorizontal: space.lg, paddingBottom: space.lg, gap: space.sm }}>
          <View style={{ height: 1, backgroundColor: colors.border, marginBottom: space.xs }} />

          {c.about ? <AppText variant="body" style={{ color: colors.subtle, lineHeight: 21 }}>{c.about}</AppText> : null}

          {/* Info-only: description is the whole story, no tracking to offer. */}
          {!trackable ? (
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.xs }}>
              <Ionicons name="calendar-outline" size={13} color={colors.faint} />
              <AppText variant="small" style={{ color: colors.faint }}>Class-based — see the timetable to book in.</AppText>
            </View>
          ) : null}

          {/* HYROX keeps its own tracker screen. */}
          {trackable && c.route ? (
            <Pressable
              testID={`program-open-${c.key}`}
              onPress={() => router.push(c.route)}
              style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: space.md }}
            >
              <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <Ionicons name={c.icon} size={18} color={c.accent} />
                <AppText variant="body" style={{ color: colors.onSurface }}>Open the {c.title} tracker</AppText>
              </View>
              <Feather name="chevron-right" size={18} color={colors.faint} />
            </Pressable>
          ) : null}

          {/* Strength: the only place with week-by-week progression. */}
          {c.sessions?.length ? (
            <View style={{ gap: space.sm, marginTop: space.xs }}>
              {(() => {
                const weeks: number[] = c.sessions.map((s: any) => s.weeks).filter(Boolean);
                // Program #1 and #3 run five weeks, #2 runs six - so the blanket
                // heading only goes up when every block agrees with it.
                const same = weeks.length === c.sessions.length && new Set(weeks).size === 1;
                return same ? <AppText variant="label">{weeks[0]}-week progression</AppText> : null;
              })()}
              {c.sessions.map((s: any) => {
                const sLogo = CLASS_LOGOS[s.logo];
                return (
                  <Pressable
                    key={s.session_id}
                    testID={`program-session-${s.session_id}`}
                    onPress={() => router.push(`/session/${s.session_id}?week=${s.next_week}`)}
                    style={{ flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: space.md }}
                  >
                    <View style={{ width: 42, height: 42, borderRadius: radius.sm, backgroundColor: sLogo ? "#000" : c.accent + "22", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
                      {sLogo ? <Image source={sLogo} resizeMode="contain" style={{ width: 38, height: 38 }} />
                             : <Ionicons name={c.icon} size={20} color={c.accent} />}
                    </View>
                    <View style={{ flex: 1 }}>
                      <AppText variant="h3" style={{ fontSize: 15 }}>
                        {s.block_label ? `${s.block_label} · ${s.title}` : s.title}
                      </AppText>
                      <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginTop: 3 }}>
                        <AppText variant="small" style={{ color: colors.faint }}>
                          {s.pods} {s.pod_label || "pods"} · Week {Math.min(s.next_week, s.weeks || s.next_week)}
                          {s.weeks ? ` of ${s.weeks}` : ""}
                        </AppText>
                        {s.machine_pods > 0 ? (
                          <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 7, paddingVertical: 1 }}>
                            <AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 9 }}>{s.machine_pods}× 2-MACHINE</AppText>
                          </View>
                        ) : null}
                      </View>
                    </View>
                    {s.logged_weeks > 0 ? (
                      <View style={{ alignItems: "center" }}>
                        <AppText style={{ fontFamily: font.display, fontSize: 18, color: c.accent }}>{s.logged_weeks}</AppText>
                        <AppText variant="small" style={{ color: colors.faint, fontSize: 10 }}>logged</AppText>
                      </View>
                    ) : <Feather name="chevron-right" size={18} color={colors.faint} />}
                  </Pressable>
                );
              })}
            </View>
          ) : null}
        </View>
      ) : null}
    </Card>
  );
}

function ConnectRow({ name, sub, colour, logo, logoFill, icon, connected, onPress, testID, cta }: any) {
  return (
    <Pressable testID={testID} onPress={onPress}
      style={{ flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.panel, borderRadius: radius.lg, borderWidth: 1, borderColor: connected ? colour + "88" : colors.border, padding: space.md }}>
      <View style={{ width: 40, height: 40, borderRadius: radius.sm, backgroundColor: logoFill ? "transparent" : logo ? "#000" : colour + "22", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
        {logo ? <Image source={logo} style={logoFill ? { width: 40, height: 40 } : { width: 26, height: 26 }} resizeMode={logoFill ? "cover" : "contain"} />
              : <Ionicons name={icon} size={20} color={colour} />}
      </View>
      <View style={{ flex: 1 }}>
        <AppText variant="h3" style={{ fontSize: 15 }}>{name}</AppText>
        <AppText variant="small" style={{ marginTop: 2, color: connected ? colour : colors.faint }}>{sub}</AppText>
      </View>
      <View style={{ backgroundColor: connected ? colour + "22" : colour, borderRadius: radius.pill, paddingHorizontal: 12, paddingVertical: 6 }}>
        <AppText style={{ fontFamily: font.displaySemi, fontSize: 11, color: connected ? colour : "#fff" }}>
          {cta || (connected ? "CONNECTED" : "CONNECT")}
        </AppText>
      </View>
    </Pressable>
  );
}

export default function Programs() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [mz, setMz] = useState<any>(null);
  const [st, setSt] = useState<any>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api.get("/member/classes")); } catch {}
    try { setMz(await api.get("/member/myzone/status")); } catch { setMz(null); }
    try { setSt(await api.get("/member/strava/status")); } catch { setSt(null); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));


  if (!data) return <Loading testID="programs-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="programs-screen">
      <Header title="Programs" subtitle="Tap a program to see what's involved" />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} tintColor={colors.brand} />}
      >
        {data.classes.map((c: any) => (
          <ProgramRow
            key={c.key}
            c={c}
            router={router}
            open={open === c.key}
            onToggle={() => setOpen((cur) => (cur === c.key ? null : c.key))}
          />
        ))}

        <AppText variant="label" style={{ marginTop: space.md }}>Coaching pathways</AppText>
        {data.pathways.map((p: any) => (
          <Card key={p.key} testID={`pathway-${p.key}`} onPress={() => router.push(p.route)}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
              <View style={{ width: 48, height: 48, borderRadius: radius.md, backgroundColor: p.accent + "22", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: p.accent + "55" }}>
                <Ionicons name={p.icon} size={24} color={p.accent} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 16 }}>{p.title}</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>{p.sub}</AppText>
              </View>
              <Feather name="chevron-right" size={20} color={colors.faint} />
            </View>
          </Card>
        ))}

        <AppText variant="label" style={{ marginTop: space.md }}>Connected apps</AppText>
        <ConnectRow
          testID="connect-whatsapp" name="Message your coach" colour={WHATSAPP_GREEN} icon="logo-whatsapp"
          connected={false} cta="OPEN"
          sub="Chat with a coach, replies via WhatsApp"
          onPress={() => router.push("/(member)/whatsapp")}
        />
        <ConnectRow
          testID="connect-strava" name="Strava" colour={STRAVA_ORANGE} logo={STRAVA_LOGO}
          connected={!!st?.connected}
          sub={st?.connected ? `Connected as ${st.athlete_name || "Strava"}` : "Let your runs fill themselves in"}
          onPress={() => router.push("/(member)/strava")}
        />
        <ConnectRow
          testID="connect-myzone" name="MyZone" colour={MYZONE_RED} logo={MYZONE_LOGO}
          connected={!!mz?.connected}
          sub={mz?.connected ? `Synced as ${mz.account_name || "MyZone"}` : "Sync your belt data"}
          onPress={() => router.push("/(member)/myzone")}
        />
      </ScrollView>
    </View>
  );
}

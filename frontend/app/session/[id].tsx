import { useEffect, useState, useCallback } from "react";
import { View, Pressable, TextInput, StyleSheet, Image } from "react-native";
import { KeyboardAwareScrollView, KeyboardStickyView } from "react-native-keyboard-controller";
import { useLocalSearchParams, useRouter } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { Platform } from "react-native";
import { api } from "@/src/api";
import { storage } from "@/src/utils/storage";
import { AppText, Header, Button, Loading, Card } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

type SetV = { load: string; reps: string; rpe: string; machine: string | null };
type EntryV = { sets: SetV[]; rounds: number; minutes: string; distance: string; rpe: string;
                completed: boolean; pain_flag: boolean; substitution: string };

/** How a pod is logged: weight × reps sets, AMRAP rounds, time on the clock, or simply done. */
const trackOf = (pod: any): "sets" | "rounds" | "time" | "done" => pod.track || "sets";

const BLANK: EntryV = { sets: [], rounds: 0, minutes: "", distance: "", rpe: "",
                        completed: false, pain_flag: false, substitution: "" };

const EFFORT_SCALE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];

// Strava's own orange, as their API agreement requires wherever they appear.
const STRAVA_ORANGE = "#FC4C02";
// Strava's own attribution artwork, unaltered, as their agreement requires.
const STRAVA_POWERED = require("@/assets/images/strava-powered.png");

function Stepper({ value, onChange, step = 2.5, testID }: any) {
  const num = parseFloat(value) || 0;
  return (
    <View style={styles.stepper}>
      <Pressable testID={`${testID}-minus`} onPress={() => onChange(String(Math.max(0, +(num - step).toFixed(1))))} style={styles.stepBtn}>
        <Feather name="minus" size={14} color={colors.subtle} />
      </Pressable>
      <TextInput
        testID={testID}
        value={value}
        onChangeText={onChange}
        keyboardType="decimal-pad"
        style={styles.stepInput}
        placeholderTextColor={colors.faint}
        placeholder="0"
      />
      <Pressable testID={`${testID}-plus`} onPress={() => onChange(String(+(num + step).toFixed(1)))} style={styles.stepBtn}>
        <Feather name="plus" size={14} color={colors.brand} />
      </Pressable>
    </View>
  );
}

/** Pick exactly one. A phone has no dropdown worth using, so the options are
 *  all on screen and one tap picks; tapping the chosen one clears it again. */
function PickRow({ options, value, onPick, testID }: {
  options: (string | number)[];
  value: string | number | null;
  onPick: (v: any) => void;
  testID: string;
}) {
  return (
    <View style={styles.pickRow}>
      {options.map((o) => {
        const on = value === o;
        return (
          <Pressable
            key={String(o)}
            testID={`${testID}-${o}`}
            onPress={() => onPick(on ? null : o)}
            style={[styles.pickChip, on && { backgroundColor: colors.brand, borderColor: colors.brand }]}
            hitSlop={4}
          >
            <AppText
              variant="small"
              style={{ color: on ? colors.surface : colors.onSurface, fontFamily: font.displaySemi }}
            >
              {o}
            </AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

function Chip({ text }: { text: string }) {
  return (
    <View style={{ backgroundColor: colors.panel2, borderRadius: radius.sm, paddingHorizontal: 10, paddingVertical: 5 }}>
      <AppText variant="small" style={{ color: colors.onSurface }}>{text}</AppText>
    </View>
  );
}

const secs = (n: number) => (n % 60 === 0 && n >= 60 ? `${n / 60} min` : n > 60 ? `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}` : `${n}s`);

/** The top card: how this class runs. Strength sheets, AMRAP classes and circuits all use it. */
function SessionInfo({ session }: any) {
  const b = session.block;
  const title = b
    ? `${b.label ? `${b.label} · ` : ""}${b.weeks}-Week Strength Block`
    : session.format === "amrap"
      ? `AMRAP${session.total_minutes ? ` · ${session.total_minutes}-minute class` : ""}`
      : session.format === "stations"
        ? `Circuit · ${session.pods.length} stations`
        : null;

  // Older sessions without a timing list still get their block summary.
  const chips: string[] = session.timing?.length
    ? session.timing
    : b
      ? [
          b.station_minutes ? `${b.station_minutes} min / station` : "",
          b.changeover_sec ? `${b.changeover_sec}s change-over` : "",
          b.sets ? `${b.sets} working sets` : "",
          b.reps ? `${b.reps} reps / set` : "",
        ].filter(Boolean)
      : [];

  if (!title && !chips.length && !session.instructions?.length) return null;

  return (
    <Card testID="session-block" style={{ borderColor: colors.brand }}>
      {title ? (
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
          <Feather name={session.format === "stations" ? "repeat" : session.format === "amrap" ? "zap" : "layers"} size={16} color={colors.brand} />
          <AppText variant="h3" style={{ fontSize: 15, flex: 1 }}>{title}</AppText>
        </View>
      ) : null}

      {chips.length ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: space.sm }}>
          {chips.map((t) => <Chip key={t} text={t} />)}
        </View>
      ) : null}

      {session.setup ? (
        <AppText variant="small" style={{ color: colors.subtle, marginTop: space.sm }}>{session.setup}</AppText>
      ) : null}

      {session.round_timing?.length ? (
        <View testID="session-round-timing" style={{ marginTop: space.sm, gap: 6 }}>
          {session.round_timing.map((r: any) => (
            <View key={r.label} style={styles.timingRow}>
              <AppText variant="body" style={{ color: colors.onSurface, flex: 1 }}>{r.label}</AppText>
              <AppText variant="small" style={{ color: colors.subtle }}>{`${secs(r.work_sec)} work · ${secs(r.changeover_sec)} changeover`}</AppText>
            </View>
          ))}
          {session.rest_between_rounds_sec ? (
            <View style={styles.timingRow}>
              <AppText variant="body" style={{ color: colors.onSurface, flex: 1 }}>Between rounds</AppText>
              <AppText variant="small" style={{ color: colors.subtle }}>{`${secs(session.rest_between_rounds_sec)} rest`}</AppText>
            </View>
          ) : null}
        </View>
      ) : null}

      {session.focus_points?.length ? (
        <AppText variant="small" style={{ color: colors.brand, marginTop: space.sm, fontFamily: font.displaySemi }}>
          {session.focus_points.join("  •  ")}
        </AppText>
      ) : null}

      {session.instructions?.length ? (
        <View style={{ marginTop: space.sm, gap: 3 }}>
          {session.instructions.map((t: string) => (
            <View key={t} style={{ flexDirection: "row", gap: 6 }}>
              <AppText variant="small" style={{ color: colors.brand }}>•</AppText>
              <AppText variant="small" style={{ flex: 1 }}>{t}</AppText>
            </View>
          ))}
        </View>
      ) : null}
    </Card>
  );
}

/** Where an unsaved session waits on the phone: one per session and week. */
const draftKey = (sessionId: string, week: number) => `session_draft_${sessionId}_${week}`;

export default function SessionLog() {
  const { id, week } = useLocalSearchParams<{ id: string; week: string }>();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [entries, setEntries] = useState<Record<string, EntryV>>({});
  const [avgBpm, setAvgBpm] = useState("");
  const [maxBpm, setMaxBpm] = useState("");
  const [sessionNotes, setSessionNotes] = useState("");
  const [feel, setFeel] = useState<string | null>(null);
  // Strava runs, fetched only when a session actually has a timed pod.
  const [runs, setRuns] = useState<any[] | null>(null);
  const [runsFor, setRunsFor] = useState<string | null>(null);
  const [effort, setEffort] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [restored, setRestored] = useState(false);

  const load = useCallback(async () => {
    const d = await api.get(`/member/session/${id}?week=${week || 0}`);
    setData(d);
    const init: Record<string, EntryV> = {};
    for (const pod of d.session.pods) {
      const track = trackOf(pod);
      const existing = d.existing_log?.entries?.find((e: any) => e.exercise_id === pod.exercise_id);
      if (existing) {
        init[pod.exercise_id] = {
          sets: track === "sets"
            ? existing.sets.map((s: any) => ({ load: String(s.load), reps: String(s.reps), rpe: s.rpe ? String(s.rpe) : "", machine: s.machine ?? null }))
            : [],
          rounds: existing.rounds || 0,
          minutes: existing.minutes != null ? String(existing.minutes) : "",
          distance: existing.distance_km != null ? String(existing.distance_km) : "",
          rpe: existing.rpe != null ? String(existing.rpe) : "",
          completed: existing.completed, pain_flag: existing.pain_flag, substitution: existing.substitution || "",
        };
      } else if (track !== "sets") {
        init[pod.exercise_id] = { ...BLANK };
      } else {
        const count = pod.sets || 3;
        const machines: (string | null)[] = pod.machines && pod.machines.length ? pod.machines : [null];
        // No rep target on the sheet means the member enters what they did, rather
        // than overwriting a made-up default.
        const reps = pod.reps ? String(parseInt(pod.reps) || "") : "";
        const sets: SetV[] = [];
        for (const m of machines) {
          // Each exercise in a superset starts from its own last weights. One
          // top set across both put the heavier exercise's load on both.
          const own = m ? pod.previous?.by_machine?.[m] : null;
          const fallback = m ? own?.top_set?.load : pod.previous?.top_set?.load;
          for (let i = 0; i < count; i++) {
            const load = own?.sets?.[i]?.load ?? fallback;
            sets.push({ load: load ? String(load) : "", reps, rpe: "", machine: m });
          }
        }
        init[pod.exercise_id] = { ...BLANK, sets };
      }
    }
    setEntries(init);
    setAvgBpm(d.existing_log?.avg_bpm ? String(d.existing_log.avg_bpm) : "");
    setMaxBpm(d.existing_log?.max_bpm ? String(d.existing_log.max_bpm) : "");
    setSessionNotes(d.existing_log?.session_notes || "");
    setFeel(d.existing_log?.feel ?? null);
    setEffort(d.existing_log?.effort != null ? Number(d.existing_log.effort) : null);

    // A save that never reached the server is kept on the phone and put back
    // here, so a dropped connection or an expired sign-in costs nothing typed.
    const draft = await storage.getItem<string | null>(draftKey(d.session.id, d.week), null);
    if (draft) {
      try {
        const v = JSON.parse(draft);
        if (v.entries) setEntries({ ...init, ...v.entries });
        setAvgBpm(v.avgBpm ?? ""); setMaxBpm(v.maxBpm ?? ""); setSessionNotes(v.sessionNotes ?? "");
        setFeel(v.feel ?? null); setEffort(v.effort ?? null);
        setRestored(true);
      } catch { /* an unreadable draft is just ignored */ }
    }
  }, [id, week]);

  useEffect(() => { load().catch(() => {}); }, [load]);

  if (!data) return <Loading testID="session-loading" />;

  const setSet = (ex: string, i: number, k: keyof SetV, v: string) =>
    setEntries((cur) => {
      const e = { ...cur[ex] };
      e.sets = e.sets.map((s, idx) => (idx === i ? { ...s, [k]: v } : s));
      return { ...cur, [ex]: e };
    });

  const setRounds = (ex: string, delta: number) =>
    setEntries((cur) => {
      const rounds = Math.max(0, Math.min(999, (cur[ex].rounds || 0) + delta));
      // Logging a round means the pod was done; un-ticking stays a manual choice.
      return { ...cur, [ex]: { ...cur[ex], rounds, completed: rounds > 0 ? true : cur[ex].completed } };
    });

  const setTimed = (ex: string, k: "minutes" | "distance" | "rpe", v: string) =>
    setEntries((cur) => ({
      ...cur,
      [ex]: { ...cur[ex], [k]: v, completed: k === "minutes" && v ? true : cur[ex].completed },
    }));

  // Hybrid X and Boxing are coach-led: there is no sheet to fill in, so the
  // whole session is one check-in rather than a log against every station.
  const checkIn = data.session.log_style === "feel";

  // Asked for only when a member taps, so a session with no runs in it never
  // calls Strava at all - their rate limit is per application, not per member.
  const openRuns = async (ex: string) => {
    setRunsFor(ex);
    if (runs === null) {
      try { setRuns((await api.get("/member/strava/runs")).runs || []); }
      catch { setRuns([]); }
    }
  };

  const fillFromRun = (ex: string, run: any) => {
    setEntries((cur) => ({
      ...cur,
      [ex]: {
        ...cur[ex],
        minutes: run.minutes != null ? String(run.minutes) : cur[ex].minutes,
        distance: run.distance_km != null ? String(run.distance_km) : cur[ex].distance,
        completed: true,
      },
    }));
    setRunsFor(null);
  };

  const togglePain = (ex: string) =>
    setEntries((cur) => ({ ...cur, [ex]: { ...cur[ex], pain_flag: !cur[ex].pain_flag } }));
  const toggleDone = (ex: string) =>
    setEntries((cur) => ({ ...cur, [ex]: { ...cur[ex], completed: !cur[ex].completed } }));

  const save = async () => {
    setSaving(true);
    try {
      const payload = {
        session_id: data.session.id,
        session_title: data.session.title,
        week: data.week,
        day: data.session.day,
        session_rpe: null,
        feel,
        effort,
        avg_bpm: avgBpm ? parseInt(avgBpm) : null,
        max_bpm: maxBpm ? parseInt(maxBpm) : null,
        session_notes: sessionNotes.trim() || null,
        entries: checkIn ? [] : data.session.pods.map((pod: any) => {
          const e = entries[pod.exercise_id];
          const track = trackOf(pod);
          return {
            exercise_id: pod.exercise_id,
            exercise_name: pod.exercise_name,
            completed: e.completed,
            pain_flag: e.pain_flag,
            substitution: e.substitution || null,
            notes: null,
            rounds: track === "rounds" ? e.rounds : null,
            minutes: track === "time" && e.minutes ? parseInt(e.minutes) : null,
            distance_km: track === "time" && e.distance ? parseFloat(e.distance) : null,
            rpe: track === "time" && e.rpe ? parseFloat(e.rpe) : null,
            sets: track === "sets"
              ? e.sets
                  .filter((s) => s.load !== "" || s.reps !== "")
                  .map((s) => ({ load: parseFloat(s.load) || 0, reps: parseInt(s.reps) || 0, rpe: s.rpe ? parseFloat(s.rpe) : null, machine: s.machine }))
              : [],
          };
        }),
      };
      await api.post("/member/workout-log", payload);
      await storage.removeItem(draftKey(data.session.id, data.week));
      setRestored(false);
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setSaved(true);
      setTimeout(() => router.back(), 700);
    } catch (e: any) {
      // This used to fail in silence: the button stopped spinning and the
      // member walked away believing the session was saved.
      await storage.setItem(draftKey(data.session.id, data.week),
        JSON.stringify({ entries, avgBpm, maxBpm, sessionNotes, feel, effort }));
      setSaveError(e?.status === 401
        ? "You've been signed out, so this didn't save. Your sets are kept on this phone - sign in again and reopen this session to save them."
        : `${e?.message || "Couldn't save."} Your sets are kept on this phone - tap Save Session to try again.`);
      setSaving(false);
    }
  };

  const renderSetRow = (pod: any, s: SetV, i: number, localNum: number) => (
    <View key={i} style={styles.setRow}>
      <View style={styles.setNum}><AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{localNum}</AppText></View>
      <View style={{ flex: 1 }}>
        <Stepper value={s.load} step={2.5} onChange={(v: string) => setSet(pod.exercise_id, i, "load", v)} testID={`set-load-${pod.exercise_id}-${i}`} />
      </View>
      <View style={{ flex: 1 }}>
        <Stepper value={s.reps} step={1} onChange={(v: string) => setSet(pod.exercise_id, i, "reps", v)} testID={`set-reps-${pod.exercise_id}-${i}`} />
      </View>
    </View>
  );

  /** Only what the sheet actually specifies: no invented tempo or effort targets. */
  const podSummary = (pod: any) => {
    const parts: string[] = [];
    if (pod.sets) parts.push(pod.reps ? `${pod.sets} × ${pod.reps}` : `${pod.sets} working sets`);
    if (pod.tempo && pod.tempo !== "—") parts.push(`tempo ${pod.tempo}`);
    if (pod.target_rpe) parts.push(`Effort ${pod.target_rpe}`);
    return parts.join(" · ");
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="session-screen">
      <Header title={data.session.title} subtitle={`Week ${data.week} · ${data.session.focus}`} onBack={() => router.back()} />
      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.lg, paddingBottom: 120, gap: space.md }} bottomOffset={90} keyboardShouldPersistTaps="handled">
        <SessionInfo session={data.session} />

        {data.session.pods.map((pod: any) => {
          const e = entries[pod.exercise_id];
          if (!e) return null;
          const track = trackOf(pod);
          const machines: (string | null)[] = pod.machines && pod.machines.length ? pod.machines : [null];
          const label = pod.label || `Pod ${pod.pod}`;
          return (
            <Card key={pod.exercise_id} testID={`pod-${pod.exercise_id}`} style={e.completed ? { borderColor: colors.success } : e.pain_flag ? { borderColor: colors.error } : undefined}>
              <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}>
                <View style={{ flex: 1 }}>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <AppText variant="label">{label}</AppText>
                    {track === "sets" && machines.length > 1 ? (
                      <View style={styles.machineBadge}><AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 9 }}>2 MACHINES</AppText></View>
                    ) : null}
                    {pod.equipment ? (
                      <View style={styles.machineBadge}><AppText style={{ color: colors.brand, fontFamily: font.displaySemi, fontSize: 9 }}>{String(pod.equipment).toUpperCase()}</AppText></View>
                    ) : null}
                  </View>
                  <AppText variant="h3">{pod.exercise_name}</AppText>
                  {track === "sets" && podSummary(pod) ? <AppText variant="small">{podSummary(pod)}</AppText> : null}
                </View>
                {checkIn ? null : (
                  <Pressable onPress={() => toggleDone(pod.exercise_id)} testID={`pod-done-${pod.exercise_id}`} hitSlop={8}>
                    <Feather name={e.completed ? "check-circle" : "circle"} size={26} color={e.completed ? colors.success : colors.faint} />
                  </Pressable>
                )}
              </View>

              {/* Exercises inside an AMRAP pod, or the moves in a finisher. */}
              {pod.items?.length ? (
                <View style={{ marginTop: space.sm, gap: space.sm }}>
                  {pod.items.map((it: any) => (
                    <View key={it.name} testID={`pod-item-${pod.exercise_id}`} style={styles.itemRow}>
                      <View style={{ flexDirection: "row", alignItems: "baseline", gap: 6, flexWrap: "wrap" }}>
                        <AppText variant="body" style={{ color: colors.onSurface, fontFamily: font.displaySemi }}>{it.name}</AppText>
                        {it.detail ? <AppText variant="body" style={{ color: colors.brand, fontFamily: font.displaySemi }}>{it.detail}</AppText> : null}
                      </View>
                      {it.setup ? <AppText variant="small" style={{ color: colors.subtle, marginTop: 2 }}>{it.setup}</AppText> : null}
                      {it.cue ? <AppText variant="small" style={{ marginTop: 2 }}>{it.cue}</AppText> : null}
                    </View>
                  ))}
                </View>
              ) : null}

              {pod.notes ? (
                <View style={{ marginTop: 8, gap: 3 }}>
                  {String(pod.notes).split("\n").map((c: string, ci: number) => (
                    <View key={ci} style={{ flexDirection: "row", gap: 6 }}>
                      <AppText variant="small" style={{ color: colors.brand }}>•</AppText>
                      <AppText variant="small" style={{ flex: 1 }}>{c}</AppText>
                    </View>
                  ))}
                </View>
              ) : null}

              {pod.active_recovery ? (
                <View testID={`pod-recovery-${pod.exercise_id}`} style={styles.recoveryRow}>
                  <Ionicons name="bicycle-outline" size={15} color={colors.brand} />
                  <AppText variant="small" style={{ color: colors.subtle }}>Active recovery</AppText>
                  <AppText variant="small" style={{ color: colors.onSurface, fontFamily: font.displaySemi }}>{pod.active_recovery}</AppText>
                </View>
              ) : null}

              {!checkIn && track === "rounds" ? (
                <>
                  <View style={styles.prevBadge}>
                    {pod.previous?.rounds != null ? (
                      <>
                        <Feather name="rotate-ccw" size={11} color={colors.subtle} />
                        <AppText variant="small">{`Last (Wk ${pod.previous.week}): ${pod.previous.rounds} rounds`}</AppText>
                      </>
                    ) : <AppText variant="small">No previous rounds — set your baseline.</AppText>}
                  </View>
                  <View style={styles.roundsRow}>
                    <AppText variant="label" style={{ flex: 1 }}>Rounds completed</AppText>
                    <Pressable testID={`rounds-minus-${pod.exercise_id}`} onPress={() => setRounds(pod.exercise_id, -1)} style={styles.roundBtn} hitSlop={6}>
                      <Feather name="minus" size={18} color={colors.subtle} />
                    </Pressable>
                    <AppText testID={`rounds-${pod.exercise_id}`} style={styles.roundValue}>{e.rounds}</AppText>
                    <Pressable testID={`rounds-plus-${pod.exercise_id}`} onPress={() => setRounds(pod.exercise_id, 1)} style={[styles.roundBtn, { borderColor: colors.brand }]} hitSlop={6}>
                      <Feather name="plus" size={18} color={colors.brand} />
                    </Pressable>
                  </View>
                </>
              ) : null}

              {!checkIn && track === "time" ? (
                <>
                  <View style={styles.prevBadge}>
                    {pod.previous?.minutes != null ? (
                      <>
                        <Feather name="rotate-ccw" size={11} color={colors.subtle} />
                        <AppText variant="small">
                          {`Last (Wk ${pod.previous.week}): ${pod.previous.minutes} min`}
                          {pod.previous.distance_km ? ` · ${pod.previous.distance_km} km` : ""}
                        </AppText>
                      </>
                    ) : <AppText variant="small">No previous run — set your baseline.</AppText>}
                  </View>

                  <View style={styles.timedRow}>
                    <TimedField label="Minutes" value={e.minutes} placeholder={pod.target_label || "min"}
                      onChange={(v: string) => setTimed(pod.exercise_id, "minutes", v)}
                      testID={`minutes-${pod.exercise_id}`} />
                    <TimedField label="Distance (km)" value={e.distance} placeholder="optional"
                      onChange={(v: string) => setTimed(pod.exercise_id, "distance", v)}
                      testID={`distance-${pod.exercise_id}`} />
                    <TimedField label="Effort 1-10" value={e.rpe} placeholder="—"
                      onChange={(v: string) => setTimed(pod.exercise_id, "rpe", v)}
                      testID={`effort-${pod.exercise_id}`} />
                  </View>

                  {/* Strava already has the minutes and the distance. */}
                  {runsFor === pod.exercise_id ? (
                    <View style={{ marginTop: space.sm, gap: 6 }}>
                      {runs === null ? (
                        <AppText variant="small" style={{ color: colors.faint }}>Looking for your runs…</AppText>
                      ) : !runs.length ? (
                        <AppText variant="small" style={{ color: colors.faint }}>
                          No recent runs on Strava. Connect it from Programs → Connected apps,
                          or just type the numbers in.
                        </AppText>
                      ) : runs.slice(0, 6).map((r: any) => (
                        <Pressable key={r.id} testID={`strava-fill-${r.id}`}
                          onPress={() => fillFromRun(pod.exercise_id, r)}
                          style={styles.runRow}>
                          <View style={{ flex: 1 }}>
                            <AppText variant="small" style={{ color: colors.onSurface }} numberOfLines={1}>{r.name}</AppText>
                            <AppText variant="small" style={{ color: colors.faint, fontSize: 11 }}>
                              {new Date(r.start).toLocaleDateString(undefined, { day: "numeric", month: "short" })}
                            </AppText>
                          </View>
                          <AppText variant="small" style={{ color: colors.onSurface }}>
                            {r.distance_km ? `${r.distance_km} km` : ""}{r.minutes ? ` · ${r.minutes} min` : ""}
                          </AppText>
                        </Pressable>
                      ))}
                      {runs?.length ? (
                        <Image source={STRAVA_POWERED} accessibilityLabel="Powered by Strava"
                          style={{ width: 97, height: 10, alignSelf: "flex-end", opacity: 0.8 }}
                          resizeMode="contain" />
                      ) : null}
                    </View>
                  ) : (
                    <Pressable onPress={() => openRuns(pod.exercise_id)}
                      testID={`strava-open-${pod.exercise_id}`} style={styles.stravaBtn}>
                      <Feather name="download" size={13} color={STRAVA_ORANGE} />
                      <AppText variant="small" style={{ color: STRAVA_ORANGE, fontFamily: font.displaySemi }}>
                        Fill from Strava
                      </AppText>
                    </Pressable>
                  )}
                </>
              ) : null}

              {!checkIn && track === "sets" ? (
                <>
                  {machines.length > 1 ? null : pod.previous?.top_set ? (
                    <View style={styles.prevBadge}>
                      <Feather name="rotate-ccw" size={11} color={colors.subtle} />
                      <AppText variant="small">{`Last (Wk ${pod.previous.week}): ${pod.previous.top_set.load}kg × ${pod.previous.top_set.reps}`}</AppText>
                    </View>
                  ) : (
                    <View style={styles.prevBadge}><AppText variant="small">No previous data — set your baseline.</AppText></View>
                  )}

                  {machines.map((m, mi) => {
                    // A superset shows each exercise's own last result under its name.
                    const own = m && machines.length > 1 ? pod.previous?.by_machine?.[m]?.top_set : null;
                    return (
                    <View key={mi}>
                      {m ? (
                        <View style={styles.machineHeader}>
                          <Feather name="cpu" size={13} color={colors.brand} />
                          <AppText style={{ fontFamily: font.displaySemi, fontSize: 12, color: colors.brand }}>{m}</AppText>
                        </View>
                      ) : null}
                      {m && machines.length > 1 ? (
                        <View style={styles.prevBadge}>
                          {own ? <Feather name="rotate-ccw" size={11} color={colors.subtle} /> : null}
                          <AppText variant="small">
                            {own ? `Last (Wk ${pod.previous.week}): ${own.load}kg × ${own.reps}` : "No previous data — set your baseline."}
                          </AppText>
                        </View>
                      ) : null}
                      <View style={styles.setHeader}>
                        <AppText variant="label" style={{ width: 34 }}>Set</AppText>
                        <AppText variant="label" style={{ flex: 1, textAlign: "center" }}>Load (kg)</AppText>
                        <AppText variant="label" style={{ flex: 1, textAlign: "center" }}>Reps</AppText>
                      </View>
                      {(() => {
                        let localNum = 0;
                        return e.sets.map((s, i) => {
                          if ((s.machine ?? null) !== (m ?? null)) return null;
                          localNum += 1;
                          return renderSetRow(pod, s, i, localNum);
                        });
                      })()}
                    </View>
                    );
                  })}
                </>
              ) : null}

              {checkIn ? null : (
              <Pressable onPress={() => togglePain(pod.exercise_id)} testID={`pod-pain-${pod.exercise_id}`} style={styles.painRow}>
                <Feather name="alert-triangle" size={14} color={e.pain_flag ? colors.error : colors.faint} />
                <AppText variant="small" style={{ color: e.pain_flag ? colors.error : colors.subtle }}>
                  {e.pain_flag ? "Pain flagged — coach will be notified" : "Flag pain / discomfort"}
                </AppText>
              </Pressable>
              )}
            </Card>
          );
        })}

        {checkIn ? (
          <Card testID="session-checkin">
            <AppText variant="label" style={{ marginBottom: 6 }}>{data.feel_prompt || "How did it feel?"}</AppText>
            <PickRow options={data.feel_options || []} value={feel} onPick={setFeel} testID="feel" />

            <AppText variant="label" style={{ marginTop: space.md, marginBottom: 6 }}>
              {data.effort_prompt || "Effort (1-10)"}
            </AppText>
            <PickRow options={EFFORT_SCALE} value={effort} onPick={setEffort} testID="effort" />
            <AppText variant="small" style={{ color: colors.faint, marginTop: 6 }}>
              1 is easy, 10 is everything you had.
            </AppText>
          </Card>
        ) : null}

        <Card testID="session-notes-card">
          <AppText variant="label" style={{ marginBottom: 6 }}>
            {checkIn ? "Anything you want to add" : "Session notes"}
          </AppText>
          <TextInput
            testID="metric-notes" value={sessionNotes} onChangeText={setSessionNotes}
            placeholder="How did the session feel? Anything to note…" placeholderTextColor={colors.faint}
            multiline style={{ minHeight: 54, backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, padding: 10, color: colors.onSurface, fontFamily: font.body, fontSize: 14, textAlignVertical: "top" }}
          />
        </Card>
      </KeyboardAwareScrollView>

      <KeyboardStickyView>
        <View style={styles.footer}>
          {saveError ? (
            <AppText variant="small" testID="session-save-error" style={{ color: colors.error, marginBottom: space.sm }}>
              {saveError}
            </AppText>
          ) : restored ? (
            <AppText variant="small" testID="session-restored" style={{ color: colors.brand, marginBottom: space.sm }}>
              Your unsaved sets from last time are back. Tap Save Session to keep them.
            </AppText>
          ) : null}
          <Button
            title={saved ? "Saved ✓" : "Save Session"}
            icon={saved ? "check" : "save"}
            loading={saving}
            onPress={() => { setSaveError(null); save(); }}
            testID="session-save"
            variant={saved ? "secondary" : "primary"}
          />
        </View>
      </KeyboardStickyView>
    </View>
  );
}

function TimedField({ label, value, placeholder, onChange, testID }: any) {
  return (
    <View style={{ flex: 1 }}>
      <AppText variant="label" style={{ marginBottom: 4 }}>{label}</AppText>
      <TextInput
        testID={testID}
        value={value}
        onChangeText={(v: string) => onChange(v.replace(/[^0-9.]/g, ""))}
        placeholder={placeholder}
        placeholderTextColor={colors.faint}
        keyboardType="decimal-pad"
        style={styles.timedInput}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  prevBadge: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.sm, marginBottom: space.sm, backgroundColor: colors.panel2, paddingHorizontal: 10, paddingVertical: 6, borderRadius: radius.sm, alignSelf: "flex-start" },
  machineBadge: { backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 7, paddingVertical: 1 },
  machineHeader: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.sm, marginBottom: 4 },
  setHeader: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 6, marginTop: 2 },
  setRow: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 8 },
  setNum: { width: 34, height: 34, borderRadius: radius.sm, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" },
  stepper: { flexDirection: "row", alignItems: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border },
  stepBtn: { paddingHorizontal: 8, paddingVertical: 9 },
  stepInput: { flex: 1, textAlign: "center", color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16, paddingVertical: 8 },
  stravaBtn: {
    flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6,
    marginTop: space.sm, paddingVertical: 9, borderRadius: radius.sm,
    borderWidth: 1, borderColor: STRAVA_ORANGE + "66", backgroundColor: STRAVA_ORANGE + "11",
  },
  runRow: {
    flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8,
    paddingHorizontal: 10, borderRadius: radius.sm, backgroundColor: colors.panel2,
    borderWidth: 1, borderColor: colors.border,
  },
  pickRow: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  pickChip: {
    paddingHorizontal: 12, paddingVertical: 8, borderRadius: radius.sm, minWidth: 38,
    alignItems: "center", backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border,
  },
  itemRow: { backgroundColor: colors.panel2, borderRadius: radius.sm, paddingHorizontal: 12, paddingVertical: 9 },
  recoveryRow: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.sm },
  timingRow: { flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: colors.panel2, borderRadius: radius.sm, paddingHorizontal: 10, paddingVertical: 7 },
  timedRow: { flexDirection: "row", gap: 8, marginBottom: space.sm },
  timedInput: { height: 44, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 },
  roundsRow: { flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 12, paddingVertical: 8 },
  roundBtn: { width: 38, height: 38, borderRadius: 19, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  roundValue: { minWidth: 40, textAlign: "center", color: colors.onSurface, fontFamily: font.display, fontSize: 24 },
  painRow: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: space.sm, paddingTop: space.sm, borderTopWidth: 1, borderTopColor: colors.border },
  footer: { padding: space.lg, paddingBottom: 34, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface },
});

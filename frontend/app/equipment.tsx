import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, RefreshControl } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

type Ex = {
  id: string; name: string; muscles?: string[]; level?: string;
  default_sets?: number; default_reps?: string; rest_sec?: number;
  setup?: string; perform?: string; avoid?: string; per_side?: boolean;
  needs_check?: string | null; verified?: boolean;
};
type Machine = {
  id: string; name: string; uses: string[]; load: string; setup: string;
  confirm: string; exercises: Ex[]; awaiting_check: number;
};

/**
 * The floor, and what members are allowed to pick off it.
 *
 * Most of the machine library needs no permission - a leg press is a leg press.
 * Some of it does: an exercise that needs a rope, or a bench, or the
 * manufacturer's word that the machine may be used one-armed. Those stay out of
 * every member's picker until someone here has stood in front of the machine
 * and confirmed it.
 *
 * Withdrawing matters as much as granting. An attachment walks off, a bench
 * goes for repair, and the exercises that depended on it should disappear from
 * members' options the same afternoon - without anyone editing a file or
 * waiting for a deploy.
 */
export default function Equipment() {
  const router = useRouter();
  const [machines, setMachines] = useState<Machine[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Only the exercises that need a decision, which is the usual reason to be here.
  const [pendingOnly, setPendingOnly] = useState(true);

  const load = useCallback(async () => {
    try { setMachines((await api.get("/coach/machines")).machines || []); }
    catch (e: any) { setError(e?.message || "Couldn't load the equipment list."); setMachines([]); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!machines) return <Loading testID="equipment-loading" />;

  const setVerified = async (ex: Ex, verified: boolean) => {
    setBusy(ex.id); setError(null);
    try {
      await api.post(`/coach/machines/exercise/${ex.id}/verify`, { verified });
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
      // Update in place rather than reloading, so the list does not jump while
      // someone is working down a machine.
      setMachines((cur) => (cur || []).map((m) => ({
        ...m,
        exercises: m.exercises.map((e) => (e.id === ex.id ? { ...e, verified } : e)),
        awaiting_check: m.exercises.filter((e) =>
          e.needs_check && !(e.id === ex.id ? verified : e.verified)).length,
      })));
    } catch (e: any) { setError(e?.message || "Couldn't save that."); }
    finally { setBusy(null); }
  };

  const waiting = machines.reduce((n, m) => n + m.awaiting_check, 0);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="equipment-screen">
      <Header title="Equipment" subtitle="What members can pick off the floor"
        onBack={() => router.back()} />
      <ScrollView
        contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
        refreshControl={<RefreshControl refreshing={false} onRefresh={load} tintColor={colors.brand} />}
      >
        <Card>
          <AppText variant="body" style={{ color: colors.onSurface }}>
            {waiting
              ? `${waiting} ${waiting === 1 ? "exercise" : "exercises"} waiting on a check`
              : "Everything on the floor is confirmed"}
          </AppText>
          <AppText variant="small" style={{ color: colors.subtle, marginTop: 6 }}>
            These need a particular attachment, a stable bench, or the manufacturer&apos;s
            word that the machine may be used one-armed. Until you confirm one, no member
            can put it in their own program. Turn one off again if the equipment goes
            missing.
          </AppText>
        </Card>

        <Pressable onPress={() => setPendingOnly((v) => !v)} testID="equipment-toggle-all"
          style={{ flexDirection: "row", alignItems: "center", gap: 8, alignSelf: "flex-start" }}>
          <Feather name={pendingOnly ? "square" : "check-square"} size={16} color={colors.brand} />
          <AppText variant="small" style={{ color: colors.brand }}>
            Show every exercise, not just the ones needing a check
          </AppText>
        </Pressable>

        {machines.map((m) => {
          const items = m.exercises.filter((e) => (pendingOnly ? e.needs_check : true));
          if (!items.length) return null;
          const expanded = open === m.id;
          return (
            <Card key={m.id} testID={`machine-${m.id}`}>
              <Pressable onPress={() => setOpen(expanded ? null : m.id)}
                testID={`machine-head-${m.id}`}
                style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <View style={{ flex: 1 }}>
                  <AppText variant="h3" style={{ fontSize: 15 }}>{m.name}</AppText>
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                    {m.uses.join(" · ")}
                  </AppText>
                </View>
                {m.awaiting_check ? (
                  <View style={{ paddingHorizontal: 8, paddingVertical: 3, borderRadius: radius.sm,
                                 backgroundColor: colors.warning + "22" }}>
                    <AppText variant="small" style={{ color: colors.warning, fontSize: 11 }}>
                      {m.awaiting_check}
                    </AppText>
                  </View>
                ) : null}
                <Feather name={expanded ? "chevron-up" : "chevron-down"} size={18} color={colors.faint} />
              </Pressable>

              {expanded ? (
                <View style={{ marginTop: space.md, gap: space.md, borderTopWidth: 1,
                               borderTopColor: colors.border, paddingTop: space.md }}>
                  {/* What to look at on this machine before confirming anything. */}
                  <View>
                    <AppText variant="small" style={{ color: colors.brand, fontSize: 10,
                                                      textTransform: "uppercase", letterSpacing: 0.5 }}>
                      Check on this machine
                    </AppText>
                    <AppText variant="small" style={{ color: colors.subtle, marginTop: 2 }}>
                      {m.confirm}
                    </AppText>
                  </View>

                  {items.map((ex) => {
                    const gated = !!ex.needs_check;
                    const on = !gated || !!ex.verified;
                    return (
                      <View key={ex.id} testID={`equipment-ex-${ex.id}`}
                        style={{ gap: 6, borderTopWidth: 1, borderTopColor: colors.border,
                                 paddingTop: space.sm }}>
                        <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                          <View style={{ flex: 1 }}>
                            <AppText variant="body" style={{ color: colors.onSurface }}>{ex.name}</AppText>
                            <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                              {(ex.muscles || []).join(", ")}
                              {ex.default_sets ? `  ·  ${ex.default_sets} x ${ex.default_reps}` : ""}
                              {ex.per_side ? " each side" : ""}
                            </AppText>
                          </View>
                          {gated ? (
                            <Pressable testID={`equipment-toggle-${ex.id}`}
                              disabled={busy === ex.id}
                              onPress={() => setVerified(ex, !on)}
                              style={{
                                paddingHorizontal: 11, paddingVertical: 6, borderRadius: radius.sm,
                                borderWidth: 1, opacity: busy === ex.id ? 0.5 : 1,
                                borderColor: on ? colors.success : colors.border,
                                backgroundColor: on ? colors.success + "22" : colors.panel2,
                              }}>
                              <AppText variant="small"
                                style={{ color: on ? colors.success : colors.subtle, fontSize: 11,
                                         fontFamily: font.displayMed }}>
                                {on ? "Available" : "Confirm"}
                              </AppText>
                            </Pressable>
                          ) : (
                            <AppText variant="small" style={{ color: colors.faint, fontSize: 11 }}>
                              Always on
                            </AppText>
                          )}
                        </View>
                        {gated ? (
                          <AppText variant="small" style={{ color: colors.warning, fontSize: 11 }}>
                            Needs: {ex.needs_check}
                          </AppText>
                        ) : null}
                      </View>
                    );
                  })}
                </View>
              ) : null}
            </Card>
          );
        })}

        {error ? (
          <AppText variant="small" style={{ color: colors.error }} testID="equipment-error">{error}</AppText>
        ) : null}
      </ScrollView>
    </View>
  );
}

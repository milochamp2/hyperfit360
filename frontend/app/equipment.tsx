import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, RefreshControl, Image } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { pickAndUpload } from "@/src/upload";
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
  photo?: string | null; photo_thumb?: string | null;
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
  const [shooting, setShooting] = useState<string | null>(null);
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

  // One photo per machine, so a member can recognise it on the floor.
  const setPhoto = async (m: Machine) => {
    setShooting(m.id); setError(null);
    try {
      const url = await pickAndUpload("machine");
      if (!url) return;                       // backed out of the picker
      await api.post(`/coach/machines/${m.id}/photo`, { photo_url: url });
      await load();
    } catch (e: any) { setError(e?.message || "Couldn't save that photo."); }
    finally { setShooting(null); }
  };

  const clearPhoto = async (m: Machine) => {
    setShooting(m.id); setError(null);
    try { await api.del(`/coach/machines/${m.id}/photo`); await load(); }
    catch (e: any) { setError(e?.message || "Couldn't remove that photo."); }
    finally { setShooting(null); }
  };

  const waiting = machines.reduce((n, m) => n + m.awaiting_check, 0);
  const photographed = machines.filter((m) => m.photo).length;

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
          <AppText variant="small" style={{ color: colors.faint, marginTop: 10 }}>
            {photographed} of {machines.length} machines have a photo. Open one and add
            one — members see it when they pick an exercise, so they know which machine
            to walk to.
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
                  {m.photo ? (
                    <Image source={{ uri: m.photo_thumb || m.photo }}
                      style={{ width: "100%", aspectRatio: 4 / 3, borderRadius: radius.md,
                               backgroundColor: colors.panel2 }}
                      resizeMode="cover" />
                  ) : null}
                  <View style={{ flexDirection: "row", gap: space.sm }}>
                    <Pressable testID={`machine-photo-${m.id}`} disabled={shooting === m.id}
                      onPress={() => setPhoto(m)}
                      style={{ flexDirection: "row", alignItems: "center", gap: 7,
                               paddingHorizontal: 12, paddingVertical: 8, borderRadius: radius.sm,
                               borderWidth: 1, borderColor: colors.border,
                               backgroundColor: colors.panel2,
                               opacity: shooting === m.id ? 0.5 : 1 }}>
                      <Feather name="camera" size={14} color={colors.brand} />
                      <AppText variant="small" style={{ color: colors.brand }}>
                        {shooting === m.id ? "Uploading…" : m.photo ? "Replace photo" : "Add a photo"}
                      </AppText>
                    </Pressable>
                    {m.photo ? (
                      <Pressable testID={`machine-photo-clear-${m.id}`} disabled={shooting === m.id}
                        onPress={() => clearPhoto(m)}
                        style={{ paddingHorizontal: 12, paddingVertical: 8, borderRadius: radius.sm,
                                 borderWidth: 1, borderColor: colors.border }}>
                        <AppText variant="small" style={{ color: colors.faint }}>Remove</AppText>
                      </Pressable>
                    ) : null}
                  </View>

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

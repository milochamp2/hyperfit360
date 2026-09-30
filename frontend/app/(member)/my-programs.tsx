import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, TextInput, Platform } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

type Ex = { id: string; name: string; category?: string; cues?: string };
type Pod = { exercise_id: string; exercise_name: string; sets: number; reps: string };
type Program = { id: string; title: string; pods: number; exercises: string[] };
type Template = { id: string; title: string; class: string; focus?: string; pods: Pod[] };

const inputStyle = {
  height: 44, paddingHorizontal: 12, backgroundColor: colors.panel2, borderRadius: radius.sm,
  borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.body,
} as const;

/**
 * A member's own programs.
 *
 * Everything else in the app is a sheet the club wrote. This is for what the
 * boards do not cover, and it trains exactly like the club's own sessions -
 * same pods, same load and reps, same history - because a custom program is
 * stored as an ordinary session that happens to have an owner.
 */
export default function MyPrograms() {
  const router = useRouter();
  const [programs, setPrograms] = useState<Program[] | null>(null);
  const [max, setMax] = useState(20);

  // The builder, shown in place of the list.
  const [building, setBuilding] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [pods, setPods] = useState<Pod[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // The exercise picker.
  const [library, setLibrary] = useState<Ex[]>([]);
  const [picking, setPicking] = useState(false);
  const [search, setSearch] = useState("");
  const [adding, setAdding] = useState(false);

  // Starting from one of the club's sheets rather than an empty program.
  const [templates, setTemplates] = useState<Template[] | null>(null);
  const [choosingTemplate, setChoosingTemplate] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/member/programs/mine");
      setPrograms(d.programs || []);
      if (d.max) setMax(d.max);
    } catch { setPrograms([]); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const openPicker = async () => {
    setPicking(true); setSearch("");
    if (!library.length) {
      try { setLibrary((await api.get("/member/exercises")).exercises || []); } catch {}
    }
  };

  const addPod = (ex: Ex) => {
    setPods((cur) => [...cur, { exercise_id: ex.id, exercise_name: ex.name, sets: 3, reps: "10" }]);
    setPicking(false);
  };

  // An exercise the library does not have. The server matches on name first,
  // so typing one that already exists picks the existing one rather than
  // splitting this member's history across two entries.
  const addNewExercise = async () => {
    const name = search.trim();
    if (name.length < 2) return;
    setAdding(true);
    try {
      const d = await api.post("/member/exercises", { name });
      setLibrary((cur) => (d.created ? [...cur, d.exercise] : cur));
      addPod(d.exercise);
    } catch (e: any) { setError(e?.message || "Couldn't add that exercise."); }
    finally { setAdding(false); }
  };

  const setPod = (i: number, patch: Partial<Pod>) =>
    setPods((cur) => cur.map((p, idx) => (idx === i ? { ...p, ...patch } : p)));
  const removePod = (i: number) => setPods((cur) => cur.filter((_, idx) => idx !== i));
  const movePod = (i: number, by: number) =>
    setPods((cur) => {
      const to = i + by;
      if (to < 0 || to >= cur.length) return cur;
      const next = [...cur];
      [next[i], next[to]] = [next[to], next[i]];
      return next;
    });

  const startNew = () => {
    setEditingId(null); setTitle(""); setPods([]); setError(null); setBuilding(true);
  };

  const openTemplates = async () => {
    setChoosingTemplate(true);
    if (!templates) {
      try { setTemplates((await api.get("/member/programs/templates")).templates || []); }
      catch { setTemplates([]); }
    }
  };

  // A copy, not a link: editing it afterwards changes nothing on the wall.
  const useTemplate = (t: Template) => {
    setPods(t.pods.map((p) => ({ ...p })));
    setTitle((cur) => cur.trim() || t.title);
    setChoosingTemplate(false);
  };

  const save = async () => {
    setSaving(true); setError(null);
    try {
      await api.post("/member/programs/mine", {
        id: editingId || undefined,
        title: title.trim(),
        pods: pods.map((p) => ({ exercise_id: p.exercise_id, exercise_name: p.exercise_name,
                                 sets: p.sets, reps: p.reps })),
      });
      if (Platform.OS !== "web") Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
      setBuilding(false);
      await load();
    } catch (e: any) { setError(e?.message || "Couldn't save the program."); }
    finally { setSaving(false); }
  };

  const remove = async (id: string) => {
    try { await api.del(`/member/programs/mine/${id}`); await load(); } catch {}
  };

  if (!programs) return <Loading testID="my-programs-loading" />;

  // ---------------------------------------------------------------- picker --
  if (picking) {
    const q = search.trim().toLowerCase();
    const shown = q ? library.filter((e) => e.name.toLowerCase().includes(q)) : library;
    const exact = library.some((e) => e.name.toLowerCase() === q);
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="exercise-picker">
        <Header title="Add an exercise" subtitle="Search the club's list, or add your own"
          onBack={() => setPicking(false)} />
        <View style={{ padding: space.lg, paddingBottom: 0 }}>
          <TextInput
            testID="exercise-search" value={search} onChangeText={setSearch} autoFocus
            placeholder="Search exercises and machines" placeholderTextColor={colors.faint}
            style={inputStyle}
          />
        </View>
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: 40 }}
          keyboardShouldPersistTaps="handled">
          {q.length >= 2 && !exact ? (
            <Button title={`Add "${search.trim()}"`} icon="plus" small loading={adding}
              onPress={addNewExercise} testID="exercise-add-new" />
          ) : null}
          {shown.map((ex) => (
            <Pressable key={ex.id} testID={`exercise-${ex.id}`} onPress={() => addPod(ex)}>
              <Card style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <View style={{ flex: 1 }}>
                  <AppText variant="body" style={{ color: colors.onSurface }}>{ex.name}</AppText>
                  {ex.category ? <AppText variant="small" style={{ color: colors.faint }}>{ex.category}</AppText> : null}
                </View>
                <Feather name="plus" size={18} color={colors.brand} />
              </Card>
            </Pressable>
          ))}
          {!shown.length && q.length < 2 ? (
            <AppText variant="small" style={{ color: colors.faint }}>Loading the list…</AppText>
          ) : null}
        </ScrollView>
      </View>
    );
  }

  // ------------------------------------------------------- club templates --
  if (choosingTemplate) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="template-picker">
        <Header title="Start from a club program" subtitle="Copied in for you to change"
          onBack={() => setChoosingTemplate(false)} />
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: 40 }}>
          <AppText variant="small" style={{ color: colors.faint }}>
            The exercises are copied into your program. Changing them afterwards changes
            nothing on the club&apos;s own sheet.
          </AppText>
          {(templates || []).map((t) => (
            <Pressable key={t.id} testID={`template-${t.id}`} onPress={() => useTemplate(t)}>
              <Card>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                  <View style={{ flex: 1 }}>
                    <AppText variant="h3" style={{ fontSize: 15 }}>{t.title}</AppText>
                    <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }} numberOfLines={1}>
                      {t.class} · {t.pods.length} exercises
                    </AppText>
                  </View>
                  <Feather name="copy" size={17} color={colors.brand} />
                </View>
              </Card>
            </Pressable>
          ))}
          {templates && !templates.length ? (
            <AppText variant="small" style={{ color: colors.faint }}>No club programs to copy yet.</AppText>
          ) : null}
          {!templates ? <AppText variant="small" style={{ color: colors.faint }}>Loading…</AppText> : null}
        </ScrollView>
      </View>
    );
  }

  // --------------------------------------------------------------- builder --
  if (building) {
    const ready = title.trim().length > 0 && pods.length > 0;
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="program-builder">
        <Header title={editingId ? "Edit program" : "New program"} subtitle="Yours to train and change"
          onBack={() => setBuilding(false)} />
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 120 }}
          keyboardShouldPersistTaps="handled">
          <Card>
            <AppText variant="label" style={{ marginBottom: 6 }}>Program name</AppText>
            <TextInput
              testID="program-title" value={title} onChangeText={setTitle}
              placeholder="Push day, Legs, Shoulders…" placeholderTextColor={colors.faint}
              style={inputStyle}
            />
          </Card>

          {pods.map((p, i) => (
            <Card key={`${p.exercise_id}-${i}`} testID={`builder-pod-${i}`}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <AppText variant="label" style={{ width: 52 }}>{`Pod ${i + 1}`}</AppText>
                <AppText variant="h3" style={{ fontSize: 15, flex: 1 }}>{p.exercise_name}</AppText>
                <Pressable onPress={() => movePod(i, -1)} testID={`pod-up-${i}`} hitSlop={8}>
                  <Feather name="chevron-up" size={18} color={i === 0 ? colors.border : colors.subtle} />
                </Pressable>
                <Pressable onPress={() => movePod(i, 1)} testID={`pod-down-${i}`} hitSlop={8}>
                  <Feather name="chevron-down" size={18} color={i === pods.length - 1 ? colors.border : colors.subtle} />
                </Pressable>
                <Pressable onPress={() => removePod(i)} testID={`pod-remove-${i}`} hitSlop={8}>
                  <Feather name="x" size={18} color={colors.error} />
                </Pressable>
              </View>

              <View style={{ flexDirection: "row", gap: space.sm, marginTop: space.sm }}>
                <View style={{ flex: 1 }}>
                  <AppText variant="small" style={{ color: colors.faint, marginBottom: 4 }}>Working sets</AppText>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                    <Pressable onPress={() => setPod(i, { sets: Math.max(1, p.sets - 1) })} testID={`sets-minus-${i}`} hitSlop={6}>
                      <Feather name="minus" size={18} color={colors.subtle} />
                    </Pressable>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 17, color: colors.brand, minWidth: 22, textAlign: "center" }}>
                      {p.sets}
                    </AppText>
                    <Pressable onPress={() => setPod(i, { sets: Math.min(10, p.sets + 1) })} testID={`sets-plus-${i}`} hitSlop={6}>
                      <Feather name="plus" size={18} color={colors.brand} />
                    </Pressable>
                  </View>
                </View>
                <View style={{ flex: 1 }}>
                  <AppText variant="small" style={{ color: colors.faint, marginBottom: 4 }}>Reps</AppText>
                  <TextInput
                    testID={`reps-${i}`} value={p.reps} onChangeText={(v) => setPod(i, { reps: v })}
                    placeholder="10 or 8-12" placeholderTextColor={colors.faint}
                    style={{ ...inputStyle, height: 36 }}
                  />
                </View>
              </View>
            </Card>
          ))}

          <Button title="Add an exercise" icon="plus" variant="secondary" onPress={openPicker}
            testID="builder-add-exercise" />

          {!pods.length ? (
            <Button title="Start from a club program" icon="copy" variant="ghost"
              onPress={openTemplates} testID="builder-use-template" />
          ) : null}

          {error ? <AppText variant="small" style={{ color: colors.error }} testID="builder-error">{error}</AppText> : null}
        </ScrollView>

        <View style={{ position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg,
                       paddingBottom: Platform.OS === "ios" ? 30 : 16, borderTopWidth: 1,
                       borderTopColor: colors.border, backgroundColor: colors.surface }}>
          <Button title="Save program" icon="save" disabled={!ready} loading={saving}
            onPress={save} testID="builder-save" />
        </View>
      </View>
    );
  }

  // ------------------------------------------------------------------ list --
  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="my-programs-screen">
      <Header title="My Programs" subtitle="Built by you, tracked like everything else"
        onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        {!programs.length ? (
          <Card style={{ alignItems: "center", paddingVertical: space.xl }}>
            <View style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: colors.brandDim,
                           alignItems: "center", justifyContent: "center" }}>
              <Ionicons name="construct" size={30} color={colors.brand} />
            </View>
            <AppText variant="h3" style={{ marginTop: space.md, textAlign: "center" }}>Build your own</AppText>
            <AppText variant="body" style={{ textAlign: "center", marginTop: 6, color: colors.subtle }}>
              Pick any exercise or machine, set your sets and reps, and train it like any
              other session — load, reps and last week&apos;s numbers, all tracked.
            </AppText>
          </Card>
        ) : null}

        {programs.map((p) => (
          <Card key={p.id} testID={`my-program-${p.id}`}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 16 }}>{p.title}</AppText>
                <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }} numberOfLines={1}>
                  {p.pods} {p.pods === 1 ? "exercise" : "exercises"} · {p.exercises.join(", ")}
                </AppText>
              </View>
              <Pressable onPress={() => remove(p.id)} testID={`my-program-delete-${p.id}`} hitSlop={8}>
                <Feather name="trash-2" size={17} color={colors.faint} />
              </Pressable>
            </View>
            <Button title="Train this" icon="play" small onPress={() => router.push(`/session/${p.id}`)}
              testID={`my-program-train-${p.id}`} style={{ marginTop: space.md }} />
          </Card>
        ))}

        <Button
          title={programs.length ? "New program" : "Build my first program"}
          icon="plus"
          variant={programs.length ? "secondary" : "primary"}
          onPress={startNew}
          disabled={programs.length >= max}
          testID="my-programs-new"
        />
        {programs.length >= max ? (
          <AppText variant="small" style={{ color: colors.faint, textAlign: "center" }}>
            {`You can keep ${max} programs. Delete one to add another.`}
          </AppText>
        ) : null}
      </ScrollView>
    </View>
  );
}

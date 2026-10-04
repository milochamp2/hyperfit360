import { useCallback, useRef, useState } from "react";
import {
  View, ScrollView, TextInput, Pressable, KeyboardAvoidingView, Platform, ActivityIndicator,
} from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import * as Haptics from "expo-haptics";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

type Msg = { role: "user" | "assistant"; content: string; at?: string };
type Pod = { exercise_id: string; exercise_name: string; sets: number; reps: string; notes?: string | null };
type Draft = { title: string; rationale: string; pods: Pod[]; dropped: string[] };

// Openers worth a tap, because a blank box invites nothing. Each is a question
// the assistant can genuinely answer from its brief about this gym.
const STARTERS = [
  "What can I superset with the seated leg press on our floor?",
  "Draft an upper body day using only machines we actually have.",
  "A new member can't hinge without rounding. What do I give them instead?",
  "What are our Recovery Hub hours?",
  "How should I adjust week 4 of the youth block for a kid who's behind?",
];

/**
 * Claude, briefed on this gym, for the coaches who work in it.
 *
 * A trainer on the floor has questions a general chatbot answers badly, because
 * the answer depends on which machines are here, what the boards already say,
 * and which week the club is on. The backend builds that brief from the same
 * content the app serves, so this screen is just the conversation.
 *
 * Staff only, and deliberately so - the member-facing chatbot is separate work.
 *
 * The program tab is the other half: a brief in, a draft out, checked against
 * the real exercise library, and assignable to a member in one tap. What comes
 * back is a draft the trainer owns, which is why nothing saves without them
 * pressing the button.
 */
export default function Assistant() {
  const router = useRouter();
  const [tab, setTab] = useState<"ask" | "program">("ask");

  const [configured, setConfigured] = useState<boolean | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [draftText, setDraftText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scroller = useRef<ScrollView>(null);

  // The program builder.
  const [brief, setBrief] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [drafting, setDrafting] = useState(false);
  const [members, setMembers] = useState<any[]>([]);
  const [forMember, setForMember] = useState<string | null>(null);
  const [assigning, setAssigning] = useState(false);
  const [assigned, setAssigned] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const d = await api.get("/coach/assistant");
      setConfigured(!!d.configured);
      setMessages(d.messages || []);
    } catch { setConfigured(false); }
    // This one returns a bare list, not an object with a key.
    try { setMembers(await api.get("/coach/members")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (configured === null) return <Loading testID="assistant-loading" />;

  const send = async (text: string) => {
    const message = text.trim();
    if (!message || sending) return;
    setError(null); setSending(true); setDraftText("");
    // Show the question straight away; the answer takes a moment.
    setMessages((cur) => [...cur, { role: "user", content: message }]);
    requestAnimationFrame(() => scroller.current?.scrollToEnd({ animated: true }));
    try {
      const d = await api.post("/coach/assistant", { message });
      setMessages(d.messages || []);
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
    } catch (e: any) {
      setError(e?.message || "Couldn't get an answer.");
      // Put the question back in the box rather than losing what they typed.
      setMessages((cur) => cur.slice(0, -1));
      setDraftText(message);
    } finally {
      setSending(false);
      requestAnimationFrame(() => scroller.current?.scrollToEnd({ animated: true }));
    }
  };

  const clear = async () => {
    try { await api.del("/coach/assistant"); setMessages([]); setError(null); } catch {}
  };

  const makeDraft = async () => {
    if (!brief.trim() || drafting) return;
    setDrafting(true); setError(null); setDraft(null); setAssigned(null);
    try {
      setDraft(await api.post("/coach/assistant/program",
        { brief: brief.trim(), member_id: forMember }));
    } catch (e: any) { setError(e?.message || "Couldn't draft that program."); }
    finally { setDrafting(false); }
  };

  const assign = async () => {
    if (!draft || !forMember || assigning) return;
    setAssigning(true); setError(null);
    try {
      await api.post(`/coach/programs/for/${forMember}`, {
        title: draft.title,
        pods: draft.pods.map((p) => ({
          exercise_id: p.exercise_id, exercise_name: p.exercise_name,
          sets: p.sets, reps: p.reps, notes: p.notes || null,
        })),
      });
      const who = members.find((m: any) => m.id === forMember);
      setAssigned(who?.name || "them");
      setDraft(null); setBrief("");
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
    } catch (e: any) { setError(e?.message || "Couldn't assign that program."); }
    finally { setAssigning(false); }
  };

  // ------------------------------------------------------------ not set up --
  if (!configured) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="assistant-screen">
        <Header title="Assistant" subtitle="For coaches" onBack={() => router.back()} />
        <View style={{ padding: space.lg }}>
          <Card>
            <AppText variant="body" style={{ color: colors.onSurface }}>
              The assistant isn&apos;t switched on for this server.
            </AppText>
            <AppText variant="small" style={{ color: colors.subtle, marginTop: 6 }}>
              It needs an API key for OpenAI or Anthropic set on the server. Everything
              else in the app works without it.
            </AppText>
          </Card>
        </View>
      </View>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="assistant-screen">
      <Header title="Assistant" subtitle="Claude, briefed on this gym"
        onBack={() => router.back()} />

      {/* Two jobs, kept apart: asking a question, and getting a program out. */}
      <View style={{ flexDirection: "row", gap: 8, paddingHorizontal: space.lg, paddingTop: space.md }}>
        {([["ask", "Ask"], ["program", "Draft a program"]] as const).map(([k, label]) => (
          <Pressable key={k} testID={`assistant-tab-${k}`} onPress={() => { setTab(k); setError(null); }}
            style={{
              flex: 1, paddingVertical: 9, borderRadius: radius.sm, alignItems: "center",
              borderWidth: 1, borderColor: tab === k ? colors.brand : colors.border,
              backgroundColor: tab === k ? colors.brand + "22" : colors.panel2,
            }}>
            <AppText variant="small"
              style={{ color: tab === k ? colors.brand : colors.subtle, fontFamily: font.displayMed }}>
              {label}
            </AppText>
          </Pressable>
        ))}
      </View>

      {tab === "ask" ? (
        <KeyboardAvoidingView style={{ flex: 1 }}
          behavior={Platform.OS === "ios" ? "padding" : undefined}>
          <ScrollView ref={scroller} testID="assistant-thread"
            contentContainerStyle={{ padding: space.lg, gap: space.sm, paddingBottom: space.lg }}
            keyboardShouldPersistTaps="handled">
            {!messages.length ? (
              <>
                <Card>
                  <AppText variant="body" style={{ color: colors.onSurface }}>
                    Ask about our machines, our programs, the youth block, nutrition, or the
                    app itself.
                  </AppText>
                  <AppText variant="small" style={{ color: colors.subtle, marginTop: 6 }}>
                    It knows this gym - what&apos;s on the floor, what the boards say, which week
                    the club is on. It doesn&apos;t know a member&apos;s own history, and it won&apos;t
                    work around an injury: that&apos;s a physio, and it will tell you so.
                  </AppText>
                </Card>
                {STARTERS.map((q) => (
                  <Pressable key={q} testID="assistant-starter" onPress={() => send(q)}>
                    <Card style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                      <AppText variant="small" style={{ flex: 1, color: colors.subtle }}>{q}</AppText>
                      <Feather name="corner-down-left" size={14} color={colors.faint} />
                    </Card>
                  </Pressable>
                ))}
              </>
            ) : null}

            {messages.map((m, i) => (
              <View key={i} testID={`assistant-msg-${m.role}`}
                style={{
                  alignSelf: m.role === "user" ? "flex-end" : "flex-start",
                  maxWidth: "92%", padding: space.md, borderRadius: radius.md,
                  backgroundColor: m.role === "user" ? colors.brand + "22" : colors.panel,
                  borderWidth: 1, borderColor: m.role === "user" ? colors.brand + "44" : colors.border,
                }}>
                <AppText variant="body"
                  style={{ color: m.role === "user" ? colors.onSurface : colors.subtle }}>
                  {m.content}
                </AppText>
              </View>
            ))}

            {sending ? (
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8, padding: space.md }}>
                <ActivityIndicator size="small" color={colors.brand} />
                <AppText variant="small" style={{ color: colors.faint }}>Thinking…</AppText>
              </View>
            ) : null}

            {error ? (
              <AppText variant="small" style={{ color: colors.error }} testID="assistant-error">{error}</AppText>
            ) : null}

            {messages.length ? (
              <Button title="Start again" variant="ghost" small onPress={clear}
                testID="assistant-clear" style={{ marginTop: space.sm }} />
            ) : null}
          </ScrollView>

          <View style={{ flexDirection: "row", gap: 8, padding: space.lg, paddingTop: space.sm,
                         borderTopWidth: 1, borderTopColor: colors.border }}>
            <TextInput
              testID="assistant-input" value={draftText} onChangeText={setDraftText}
              placeholder="Ask the assistant" placeholderTextColor={colors.faint}
              multiline onSubmitEditing={() => send(draftText)}
              style={{
                flex: 1, minHeight: 44, maxHeight: 120, paddingHorizontal: 12, paddingTop: 12,
                backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1,
                borderColor: colors.border, color: colors.onSurface, fontFamily: font.body,
              }}
            />
            <Pressable testID="assistant-send" onPress={() => send(draftText)}
              disabled={sending || !draftText.trim()}
              style={{
                width: 44, height: 44, borderRadius: radius.sm, alignItems: "center",
                justifyContent: "center", backgroundColor: colors.brand,
                opacity: sending || !draftText.trim() ? 0.4 : 1,
              }}>
              <Feather name="arrow-up" size={20} color={colors.onBrand || "#000"} />
            </Pressable>
          </View>
        </KeyboardAvoidingView>
      ) : (
        // ------------------------------------------------- draft a program --
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}
          keyboardShouldPersistTaps="handled">
          <Card>
            <AppText variant="small" style={{ color: colors.subtle }}>
              Describe who it&apos;s for and what you want. Every exercise is checked against
              the club&apos;s library, so what comes back can actually be logged. It&apos;s a draft
              you review - nothing reaches a member until you assign it.
            </AppText>
          </Card>

          <TextInput
            testID="assistant-brief" value={brief} onChangeText={setBrief} multiline
            placeholder="e.g. Two lower body days a week for a beginner who can't squat deep yet, machines only"
            placeholderTextColor={colors.faint}
            style={{
              minHeight: 96, padding: 12, backgroundColor: colors.panel2, borderRadius: radius.sm,
              borderWidth: 1, borderColor: colors.border, color: colors.onSurface,
              fontFamily: font.body, textAlignVertical: "top",
            }}
          />

          {/* Choosing the member first lets the brief say who it's for - a youth
              athlete gets a different answer from an experienced lifter. */}
          <AppText variant="label">Who is it for?</AppText>
          <ScrollView horizontal showsHorizontalScrollIndicator={false}
            style={{ flexGrow: 0, flexShrink: 0 }}
            contentContainerStyle={{ gap: 8, paddingVertical: 2, alignItems: "center" }}>
            {members.map((m: any) => {
              const on = forMember === m.id;
              return (
                <Pressable key={m.id} testID={`assistant-member-${m.id}`}
                  onPress={() => setForMember(on ? null : m.id)}
                  style={{
                    paddingHorizontal: 12, paddingVertical: 7, borderRadius: radius.sm,
                    borderWidth: 1, borderColor: on ? colors.brand : colors.border,
                    backgroundColor: on ? colors.brand + "22" : colors.panel2,
                  }}>
                  <AppText variant="small" style={{ color: on ? colors.brand : colors.subtle }}>
                    {m.name}
                  </AppText>
                </Pressable>
              );
            })}
          </ScrollView>

          <Button title="Draft it" icon="edit-3" loading={drafting} onPress={makeDraft}
            testID="assistant-draft" />

          {assigned ? (
            <Card testID="assistant-assigned">
              <AppText variant="body" style={{ color: colors.success }}>
                Saved to {assigned}&apos;s programs.
              </AppText>
            </Card>
          ) : null}

          {draft ? (
            <Card testID="assistant-draft-result">
              <AppText variant="h3" style={{ fontSize: 16 }}>{draft.title}</AppText>
              {draft.rationale ? (
                <AppText variant="small" style={{ color: colors.subtle, marginTop: 4 }}>
                  {draft.rationale}
                </AppText>
              ) : null}

              <View style={{ marginTop: space.md, gap: space.sm }}>
                {draft.pods.map((p, i) => (
                  <View key={i} style={{ borderTopWidth: 1, borderTopColor: colors.border,
                                         paddingTop: space.sm }}>
                    <View style={{ flexDirection: "row", gap: 10 }}>
                      <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>
                        {p.exercise_name}
                      </AppText>
                      <AppText variant="small" style={{ color: colors.brand }}>
                        {p.sets} x {p.reps}
                      </AppText>
                    </View>
                    {p.notes ? (
                      <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                        {p.notes}
                      </AppText>
                    ) : null}
                  </View>
                ))}
              </View>

              {/* Say what could not be used. A quietly shorter program is worse
                  than an honest one. */}
              {draft.dropped?.length ? (
                <AppText variant="small" style={{ color: colors.warning, marginTop: space.md }}
                  testID="assistant-dropped">
                  Left out, because we don&apos;t have {draft.dropped.length === 1 ? "it" : "them"} in
                  the library: {draft.dropped.join(", ")}. Add the exercise first if you want it.
                </AppText>
              ) : null}

              {forMember ? (
                <Button title="Assign to this member" icon="check" loading={assigning}
                  onPress={assign} testID="assistant-assign" style={{ marginTop: space.md }} />
              ) : (
                <AppText variant="small" style={{ color: colors.faint, marginTop: space.md }}>
                  Pick a member above to assign this to them.
                </AppText>
              )}
            </Card>
          ) : null}

          {error ? (
            <AppText variant="small" style={{ color: colors.error }} testID="assistant-error">{error}</AppText>
          ) : null}
        </ScrollView>
      )}
    </View>
  );
}

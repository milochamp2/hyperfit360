import { useState } from "react";
import { View, Pressable, TextInput, Image, ActivityIndicator, Alert, Platform } from "react-native";
import { Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Card, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export const REACTIONS = ["👍", "❤️", "🔥", "💪", "👏"];

/** "Just now", "3h ago", "Mon 2 Nov" - a feed reads by recency, not timestamps. */
export function ago(iso?: string) {
  if (!iso) return "";
  const t = new Date(iso).getTime();
  if (isNaN(t)) return "";
  const mins = Math.round((Date.now() - t) / 60000);
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.round(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(iso).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
}

function confirm(title: string, message: string, onYes: () => void) {
  // Alert.alert's buttons do nothing on the web app, so fall back to the browser's own.
  if (Platform.OS === "web") {
    if (typeof window !== "undefined" && window.confirm(`${title}\n\n${message}`)) onYes();
    return;
  }
  Alert.alert(title, message, [
    { text: "Cancel", style: "cancel" },
    { text: "Remove", style: "destructive", onPress: onYes },
  ]);
}

/**
 * One club update: staff wrote it, everyone can react once and comment.
 * `onChanged` refetches the feed after anything that changes the post itself;
 * reactions and comments update in place so the screen doesn't jump.
 */
export function UpdateCard({ post, staff, onEdit, onChanged }: {
  post: any; staff?: boolean; onEdit?: (p: any) => void; onChanged: () => void;
}) {
  const [reactions, setReactions] = useState<Record<string, number>>(post.reactions || {});
  const [mine, setMine] = useState<string | null>(post.my_reaction || null);
  const [comments, setComments] = useState<any[]>(post.comments || []);
  const [showAll, setShowAll] = useState(false);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const react = async (emoji: string) => {
    // Show it straight away; the server's counts replace the guess.
    const prev = { reactions, mine };
    const next = { ...reactions };
    if (mine) next[mine] = Math.max(0, (next[mine] || 0) - 1);
    if (mine !== emoji) next[emoji] = (next[emoji] || 0) + 1;
    setReactions(next); setMine(mine === emoji ? null : emoji);
    try {
      const d = await api.post(`/community/posts/${post.id}/react`, { emoji });
      setReactions(d.reactions); setMine(d.my_reaction);
    } catch {
      setReactions(prev.reactions); setMine(prev.mine);
    }
  };

  const send = async () => {
    const body = draft.trim();
    if (!body || sending) return;
    setSending(true); setError(null);
    try {
      const d = await api.post(`/community/posts/${post.id}/comments`, { body });
      setComments((c) => [...c, d.comment]); setDraft(""); setShowAll(true);
    } catch (e: any) {
      setError(e?.message || "That comment couldn't be posted.");
    } finally { setSending(false); }
  };

  const removeComment = (c: any) =>
    confirm("Remove this comment?", c.body.slice(0, 80), async () => {
      try {
        await api.del(`/community/posts/${post.id}/comments/${c.id}`);
        setComments((all) => all.filter((x) => x.id !== c.id));
      } catch (e: any) { setError(e?.message || "That comment couldn't be removed."); }
    });

  const removePost = () =>
    confirm("Remove this update?", "It disappears for every member, with its comments.", async () => {
      try { await api.del(`/community/posts/${post.id}`); onChanged(); }
      catch (e: any) { setError(e?.message || "That update couldn't be removed."); }
    });

  const shown = showAll ? comments : comments.slice(-2);
  const hidden = comments.length - shown.length;

  return (
    <Card testID={`update-${post.id}`} style={{ padding: 0, overflow: "hidden" }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 10, padding: space.lg, paddingBottom: space.sm }}>
        <Avatar name={post.author_name} uri={post.author_avatar} size={36} />
        <View style={{ flex: 1 }}>
          <AppText variant="h3" style={{ fontSize: 15 }}>{post.author_name}</AppText>
          <AppText variant="small" style={{ color: colors.faint }}>
            HYPERFIT360 · {ago(post.created_at)}{post.edited_at ? " · edited" : ""}
          </AppText>
        </View>
        {staff && onEdit ? (
          <Pressable testID={`update-edit-${post.id}`} onPress={() => onEdit(post)} hitSlop={8}>
            <Feather name="edit-2" size={17} color={colors.faint} />
          </Pressable>
        ) : null}
        {staff ? (
          <Pressable testID={`update-delete-${post.id}`} onPress={removePost} hitSlop={8} style={{ marginLeft: 8 }}>
            <Feather name="trash-2" size={17} color={colors.error} />
          </Pressable>
        ) : null}
      </View>

      {post.body ? (
        <AppText variant="body" style={{ paddingHorizontal: space.lg, lineHeight: 21, color: colors.onSurface }}>
          {post.body}
        </AppText>
      ) : null}
      {post.photo_url ? (
        <Image testID={`update-photo-${post.id}`} source={{ uri: post.photo_url }} resizeMode="cover"
          style={{ width: "100%", aspectRatio: 4 / 3, marginTop: space.sm, backgroundColor: colors.panel2 }} />
      ) : null}

      <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8, paddingHorizontal: space.lg, paddingTop: space.md }}>
        {REACTIONS.map((e) => {
          const n = reactions[e] || 0;
          const on = mine === e;
          return (
            <Pressable key={e} testID={`update-react-${post.id}-${e}`} onPress={() => react(e)}
              accessibilityLabel={`React ${e}${n ? `, ${n} so far` : ""}`}
              style={{ flexDirection: "row", alignItems: "center", gap: 5, paddingHorizontal: 10, paddingVertical: 5,
                borderRadius: radius.pill, borderWidth: 1,
                borderColor: on ? colors.brand : colors.border, backgroundColor: on ? colors.brandDim : colors.panel2 }}>
              <AppText style={{ fontSize: 15 }}>{e}</AppText>
              {n ? <AppText style={{ fontFamily: font.displaySemi, fontSize: 12, color: on ? colors.brand : colors.subtle }}>{n}</AppText> : null}
            </Pressable>
          );
        })}
      </View>

      <View style={{ padding: space.lg, paddingTop: space.md, gap: space.sm }}>
        {hidden > 0 ? (
          <Pressable onPress={() => setShowAll(true)} testID={`update-more-${post.id}`}>
            <AppText variant="small" style={{ color: colors.brand }}>
              View {hidden} earlier comment{hidden === 1 ? "" : "s"}
            </AppText>
          </Pressable>
        ) : null}
        {shown.map((c) => (
          <View key={c.id} testID={`comment-${c.id}`} style={{ flexDirection: "row", gap: 8, alignItems: "flex-start" }}>
            <Avatar name={c.author_name} uri={c.author_avatar} size={28} />
            <View style={{ flex: 1, backgroundColor: colors.panel2, borderRadius: radius.md, paddingHorizontal: 12, paddingVertical: 8 }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: colors.onSurface }}>{c.author_name}</AppText>
                {c.author_is_staff ? (
                  <View style={{ backgroundColor: colors.brandDim, borderRadius: radius.pill, paddingHorizontal: 6, paddingVertical: 1 }}>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 9, color: colors.brand }}>COACH</AppText>
                  </View>
                ) : null}
                <AppText variant="small" style={{ color: colors.faint, fontSize: 11, flex: 1 }}>{ago(c.created_at)}</AppText>
                {c.can_delete ? (
                  <Pressable testID={`comment-delete-${c.id}`} onPress={() => removeComment(c)} hitSlop={8}>
                    <Feather name="x" size={14} color={colors.faint} />
                  </Pressable>
                ) : null}
              </View>
              <AppText variant="body" style={{ marginTop: 2, fontSize: 14, lineHeight: 19 }}>{c.body}</AppText>
            </View>
          </View>
        ))}

        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: 8, marginTop: 2 }}>
          <TextInput
            testID={`comment-input-${post.id}`}
            value={draft}
            onChangeText={setDraft}
            placeholder="Write a comment…"
            placeholderTextColor={colors.faint}
            multiline
            maxLength={500}
            style={{ flex: 1, backgroundColor: colors.panel2, borderWidth: 1, borderColor: colors.border,
              borderRadius: radius.md, paddingHorizontal: 12, paddingVertical: 8, color: colors.onSurface,
              fontFamily: font.body, fontSize: 14, maxHeight: 100 }}
          />
          <Pressable testID={`comment-send-${post.id}`} onPress={send} disabled={!draft.trim() || sending}
            style={{ width: 38, height: 38, borderRadius: 19, alignItems: "center", justifyContent: "center",
              backgroundColor: draft.trim() ? colors.brand : colors.panel2 }}>
            {sending ? <ActivityIndicator size="small" color={colors.onBrand} />
              : <Feather name="send" size={16} color={draft.trim() ? colors.onBrand : colors.faint} />}
          </Pressable>
        </View>
        {error ? <AppText variant="small" style={{ color: colors.error }}>{error}</AppText> : null}
      </View>
    </Card>
  );
}

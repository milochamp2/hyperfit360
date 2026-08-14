import { useCallback, useState } from "react";
import { View, ScrollView, Share, Platform, StyleSheet } from "react-native";
import { useLocalSearchParams, useRouter, useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, Motto, Logo, EmptyState } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

function Delta({ pct, improved }: { pct: number | null; improved: boolean | null }) {
  if (pct == null) return <AppText variant="small" style={{ width: 58, textAlign: "right" }}>—</AppText>;
  const c = improved ? colors.success : colors.warning;
  return (
    <View style={[styles.delta, { borderColor: c }]}>
      <AppText variant="small" style={{ color: c, fontFamily: font.displaySemi, fontSize: 13 }}>
        {pct > 0 ? "+" : ""}{pct}%
      </AppText>
    </View>
  );
}

function Row({ name, from, to, unit, pct, improved, testID }: any) {
  return (
    <View style={styles.row} testID={testID}>
      <AppText variant="body" style={{ color: colors.onSurface, flex: 1 }}>{name}</AppText>
      <AppText variant="body" style={{ marginRight: 10 }}>
        {from} <AppText variant="body" style={{ color: colors.brand }}>→</AppText>{" "}
        <AppText variant="body" style={{ color: colors.onSurface, fontFamily: font.displaySemi }}>{to ?? "—"}</AppText>
        <AppText variant="small" style={{ color: colors.faint }}> {unit}</AppText>
      </AppText>
      <Delta pct={pct} improved={improved} />
    </View>
  );
}

export default function ReportScreen() {
  const { memberId } = useLocalSearchParams<{ memberId?: string }>();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [sharing, setSharing] = useState(false);
  const [copied, setCopied] = useState(false);
  const [shareUrl, setShareUrl] = useState<string | null>(null);

  const load = useCallback(async () => {
    setData(await api.get(memberId ? `/coach/member/${memberId}/report` : "/member/report"));
  }, [memberId]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const share = async () => {
    setSharing(true);
    setCopied(false);
    try {
      const r = await api.post("/report/share", memberId ? { member_id: memberId } : {});
      const url = `${process.env.EXPO_PUBLIC_BACKEND_URL}/api/share/report/${r.token}`;
      const message = `${data.member.first_name} smashed a 12-week block at HyperFit Mitcham 💪 See the results: ${url}`;
      if (Platform.OS === "web") {
        setShareUrl(url);
        const nav: any = typeof navigator !== "undefined" ? navigator : null;
        try {
          if (nav?.share) {
            await nav.share({ title: "HyperFit Progress Report", text: message, url });
          } else if (nav?.clipboard) {
            await nav.clipboard.writeText(url);
            setCopied(true);
          }
        } catch {}
      } else {
        await Share.share({ message }, { dialogTitle: "Share progress report" });
      }
    } catch {} finally { setSharing(false); }
  };

  if (!data) return <Loading testID="report-loading" />;

  const hasContent = (data.has_tests && data.tests.length) || data.lifts.length;
  const tests = data.tests.filter((t: any) => t.week12 != null);

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="report-screen">
      <Header title="Progress Report" subtitle="Week 1 → Week 12" onBack={() => router.back()} />
      {!hasContent ? (
        <EmptyState icon="award" title="Not enough data yet" subtitle="Complete testing or log a few weeks of training to generate a report." testID="report-empty" />
      ) : (
        <>
          <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 120 }}>
            {/* Branded hero card */}
            <Card style={{ borderColor: colors.brand, paddingVertical: space.xl }} testID="report-hero">
              <Logo size={26} />
              <Motto style={{ fontSize: 11, marginTop: 2 }} />
              <View style={{ borderLeftWidth: 3, borderLeftColor: colors.brand, paddingLeft: 12, marginTop: space.xl }}>
                <AppText variant="display" style={{ fontSize: 34, lineHeight: 36, textTransform: "uppercase" }}>
                  {data.member.first_name}&rsquo;s 12-Week{"\n"}Transformation
                </AppText>
                <AppText variant="small" style={{ marginTop: 6 }}>
                  {data.program} · {data.member.pathway}
                </AppText>
              </View>
              <View style={{ flexDirection: "row", gap: space.sm, marginTop: space.xl }}>
                {[
                  { v: data.stats.sessions, k: "Sessions" },
                  { v: `${(data.stats.total_volume / 1000).toFixed(1)}k`, k: "kg lifted" },
                  { v: data.stats.weeks, k: "Weeks" },
                ].map((s) => (
                  <View key={s.k} style={styles.statTile}>
                    <AppText style={{ fontFamily: font.display, fontSize: 24, color: colors.brand }}>{s.v}</AppText>
                    <AppText variant="label" style={{ fontSize: 9, marginTop: 2 }}>{s.k}</AppText>
                  </View>
                ))}
              </View>
            </Card>

            {tests.length ? (
              <Card testID="report-tests">
                <AppText variant="label" style={{ marginBottom: space.sm }}>Week 1 → Week 12 Testing</AppText>
                {tests.map((t: any) => (
                  <Row key={t.key} testID={`report-test-${t.key}`} name={t.name} from={t.week1} to={t.week12}
                       unit={t.unit} pct={t.change_pct} improved={t.improved} />
                ))}
              </Card>
            ) : null}

            {data.lifts.length ? (
              <Card testID="report-lifts">
                <AppText variant="label" style={{ marginBottom: space.sm }}>Training Lifts · Start → Best</AppText>
                {data.lifts.map((l: any) => (
                  <Row key={l.exercise} testID={`report-lift-${l.exercise.replace(/\s+/g, "-").toLowerCase()}`}
                       name={l.exercise} from={l.start} to={l.best} unit="kg" pct={l.change_pct} improved />
                ))}
              </Card>
            ) : null}

            <View style={{ alignItems: "center", marginTop: space.sm }}>
              <Motto style={{ fontSize: 12 }} />
              <AppText variant="small" style={{ color: colors.faint, marginTop: 4, letterSpacing: 1 }}>
                HYPERFIT MITCHAM · MEMBER PERFORMANCE REPORT
              </AppText>
            </View>
          </ScrollView>

          {/* Share bar */}
          <View style={styles.shareBar}>
            {shareUrl ? (
              <View style={{ marginBottom: space.sm }} testID="report-share-url">
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6, justifyContent: "center" }}>
                  <Feather name={copied ? "check-circle" : "link"} size={13} color={copied ? colors.success : colors.brand} />
                  <AppText variant="small" style={{ color: copied ? colors.success : colors.subtle }}>
                    {copied ? "Link copied — anyone can view it, no login needed." : "Public link (press & hold to copy):"}
                  </AppText>
                </View>
                <AppText variant="small" selectable style={{ color: colors.brand, textAlign: "center", marginTop: 2 }} numberOfLines={1}>
                  {shareUrl}
                </AppText>
              </View>
            ) : (
              <AppText variant="small" style={{ marginBottom: space.sm, textAlign: "center" }}>
                Shares a public page with first name + performance numbers only.
              </AppText>
            )}
            <Button title="Share Report" icon="share-2" onPress={share} loading={sharing} testID="report-share-btn" />
          </View>
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  row: { flexDirection: "row", alignItems: "center", paddingVertical: 9, borderBottomWidth: 1, borderBottomColor: colors.border },
  delta: { borderWidth: 1, borderRadius: radius.sm, paddingHorizontal: 7, paddingVertical: 2, minWidth: 58, alignItems: "center" },
  statTile: { flex: 1, backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: space.md },
  shareBar: {
    position: "absolute", left: 0, right: 0, bottom: 0, padding: space.lg, paddingBottom: space.xl,
    backgroundColor: colors.surface, borderTopWidth: 1, borderTopColor: colors.border,
  },
});

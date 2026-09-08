import { useCallback, useState } from "react";
import { View, ScrollView, Pressable } from "react-native";
import { useLocalSearchParams, useRouter, useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Loading, EmptyState } from "@/src/ui";
import { colors, space, font } from "@/src/theme";

/**
 * One legal document, fetched rather than bundled.
 *
 * The wording lives on the server so the client's lawyer can revise it without
 * an app store release - which matters because a privacy policy that lags the
 * code is a compliance problem, not a typo.
 */
export default function LegalDocument() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const router = useRouter();
  const [doc, setDoc] = useState<any>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(async () => {
    setFailed(false);
    try { setDoc(await api.get(`/legal/${slug}`)); }
    catch { setFailed(true); }
  }, [slug]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (failed) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.surface }} testID="legal-error">
        <Header title="Legal" onBack={() => router.back()} />
        <EmptyState icon="file-text" title="Couldn't load this document"
          subtitle="Check your connection and try again." />
        <Pressable onPress={load} style={{ alignSelf: "center", padding: space.md }}>
          <AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>Retry</AppText>
        </Pressable>
      </View>
    );
  }

  if (!doc) return <Loading testID="legal-loading" />;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID={`legal-${slug}`}>
      <Header title={doc.title} subtitle={`Last updated ${doc.version}`} onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, paddingBottom: 60 }}>
        <AppText variant="body" style={{ color: colors.subtle, marginBottom: space.lg }}>
          {doc.summary}
        </AppText>

        {doc.sections.map((section: any, i: number) => (
          <View key={section.heading} testID={`legal-section-${i}`} style={{ marginBottom: space.lg }}>
            <AppText variant="h3" style={{ fontSize: 16, marginBottom: space.sm }}>
              {section.heading}
            </AppText>
            {section.body.map((para: string, j: number) => (
              <AppText key={j} variant="body" style={{ marginBottom: space.sm, lineHeight: 21 }}>
                {para}
              </AppText>
            ))}
          </View>
        ))}

        {/* A copy people can send to someone else, or read on a bigger screen. */}
        <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.md }}>
          <Feather name="globe" size={13} color={colors.faint} />
          <AppText variant="small" style={{ color: colors.faint, flex: 1 }}>
            Also published at {process.env.EXPO_PUBLIC_BACKEND_URL}/legal/{slug}
          </AppText>
        </View>
      </ScrollView>
    </View>
  );
}

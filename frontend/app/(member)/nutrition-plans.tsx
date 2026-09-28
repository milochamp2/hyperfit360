import { useCallback, useState } from "react";
import { View, ScrollView, Pressable, TextInput, LayoutAnimation, Platform, UIManager } from "react-native";
import { useRouter, useFocusEffect } from "expo-router";
import { Ionicons, Feather } from "@expo/vector-icons";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

export default function NutritionPlans() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [openGoal, setOpenGoal] = useState<string | null>(null);
  const [openPlan, setOpenPlan] = useState<string | null>(null);
  // Per-plan custom calorie entry, keyed by plan so switching plans keeps each value.
  const [custom, setCustom] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    try { setData(await api.get("/member/nutrition-plans")); } catch {}
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="nutrition-plans-loading" />;

  const toggleGoal = (k: string) => { LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut); setOpenGoal(openGoal === k ? null : k); setOpenPlan(null); };
  const togglePlan = (k: string) => { LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut); setOpenPlan(openPlan === k ? null : k); };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="nutrition-plans-screen">
      <Header title="Nutrition Plans" subtitle="Pick a goal, then a style" onBack={() => router.back()} />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        {data.goals.map((g: any) => {
          const gOpen = openGoal === g.key;
          return (
            <View key={g.key}>
              <Card testID={`goal-${g.key}`} onPress={() => toggleGoal(g.key)} style={gOpen ? { borderColor: colors.brand } : undefined}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 14 }}>
                  <View style={{ width: 48, height: 48, borderRadius: radius.md, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                    <Ionicons name={g.icon} size={24} color={colors.brand} />
                  </View>
                  <View style={{ flex: 1 }}>
                    <AppText variant="h3">{g.name}</AppText>
                    <AppText variant="small">{g.blurb}</AppText>
                  </View>
                  <Feather name={gOpen ? "chevron-up" : "chevron-down"} size={20} color={colors.faint} />
                </View>
              </Card>

              {gOpen ? g.plans.map((p: any) => {
                const pOpen = openPlan === p.key;
                return (
                  <View key={p.key} style={{ marginLeft: space.md, marginTop: space.sm }}>
                    <Card testID={`plan-${p.key}`} style={pOpen ? { borderColor: colors.brand } : undefined}>
                      {/* Only the header toggles. With the whole card pressable,
                          a tap on the calorie field below closed the card and
                          unmounted the field, so it could not be typed into. */}
                      <Pressable testID={`plan-toggle-${p.key}`} onPress={() => togglePlan(p.key)}
                        style={{ flexDirection: "row", alignItems: "center" }}>
                        <View style={{ flex: 1 }}>
                          <AppText variant="h3" style={{ fontSize: 15 }}>{p.name}</AppText>
                          <AppText variant="small" style={{ marginTop: 2 }}>{p.points.join(" · ")}</AppText>
                        </View>
                        <Feather name={pOpen ? "chevron-up" : "chevron-down"} size={18} color={colors.faint} />
                      </Pressable>
                      {pOpen ? (
                        <View style={{ marginTop: space.md, paddingTop: space.md, borderTopWidth: 1, borderTopColor: colors.border }}>
                          <AppText variant="label" style={{ marginBottom: 8 }}>Choose your daily calories</AppText>
                          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
                            {data.calorie_levels.map((cal: number) => (
                              <Pressable key={cal} testID={`cal-${p.key}-${cal}`}
                                onPress={() => router.push(`/(member)/nutrition-plan?plan=${p.key}&goal=${g.key}&cal=${cal}`)}
                                style={{ paddingHorizontal: 14, paddingVertical: 9, borderRadius: radius.pill, borderWidth: 1, borderColor: colors.borderStrong, backgroundColor: colors.panel2 }}>
                                <AppText style={{ fontFamily: font.displayMed, fontSize: 13, color: colors.onSurface }}>{cal.toLocaleString()}</AppText>
                              </Pressable>
                            ))}
                          </View>

                          <AppText variant="label" style={{ marginTop: space.md, marginBottom: 8 }}>Or set your own</AppText>
                          <View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}>
                            <View style={{ flex: 1, flexDirection: "row", alignItems: "center", backgroundColor: colors.panel2, borderRadius: radius.md, borderWidth: 1, borderColor: colors.borderStrong, paddingHorizontal: 12 }}>
                              <TextInput
                                testID={`cal-custom-${p.key}`}
                                value={custom[p.key] ?? ""}
                                onChangeText={(t) => setCustom((c) => ({ ...c, [p.key]: t.replace(/[^0-9]/g, "").slice(0, 4) }))}
                                placeholder={`${data.calorie_min}–${data.calorie_max}`}
                                placeholderTextColor={colors.faint}
                                keyboardType="number-pad"
                                style={{ flex: 1, height: 44, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 }}
                              />
                              <AppText variant="small" style={{ color: colors.faint }}>kcal</AppText>
                            </View>
                            {(() => {
                              const n = parseInt(custom[p.key] || "", 10);
                              const ok = !isNaN(n) && n >= data.calorie_min && n <= data.calorie_max;
                              return (
                                <Pressable
                                  testID={`cal-custom-go-${p.key}`}
                                  disabled={!ok}
                                  onPress={() => router.push(`/(member)/nutrition-plan?plan=${p.key}&goal=${g.key}&cal=${n}`)}
                                  style={{ paddingHorizontal: 18, height: 44, justifyContent: "center", borderRadius: radius.md, backgroundColor: ok ? colors.brand : colors.panel2, borderWidth: 1, borderColor: ok ? colors.brand : colors.border }}>
                                  <AppText style={{ fontFamily: font.displaySemi, fontSize: 13, color: ok ? colors.onBrand : colors.faint }}>Use</AppText>
                                </Pressable>
                              );
                            })()}
                          </View>
                          {custom[p.key] && !(parseInt(custom[p.key], 10) >= data.calorie_min && parseInt(custom[p.key], 10) <= data.calorie_max) ? (
                            <AppText variant="small" testID={`cal-custom-err-${p.key}`} style={{ color: colors.warning, marginTop: 6 }}>
                              Enter a target between {data.calorie_min.toLocaleString()} and {data.calorie_max.toLocaleString()} kcal.
                            </AppText>
                          ) : null}
                        </View>
                      ) : null}
                    </Card>
                  </View>
                );
              }) : null}
            </View>
          );
        })}

        <View style={{ flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: space.sm, paddingHorizontal: 4 }}>
          <Feather name="info" size={14} color={colors.faint} style={{ marginTop: 2 }} />
          <AppText variant="small" style={{ flex: 1, color: colors.faint }}>{data.disclaimer}</AppText>
        </View>
      </ScrollView>
    </View>
  );
}

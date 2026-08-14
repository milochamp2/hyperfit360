import { useCallback, useState } from "react";
import { View, ScrollView, Dimensions } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { LineChart, BarChart } from "react-native-gifted-charts";
import { api } from "@/src/api";
import { AppText, Header, Card, Loading, Stat, EmptyState } from "@/src/ui";
import { colors, space, font } from "@/src/theme";

const W = Dimensions.get("window").width - space.lg * 2 - space.lg * 2;

export default function Progress() {
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const load = useCallback(async () => { setData(await api.get("/member/progress")); }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) return <Loading testID="progress-loading" />;

  const hasData = data.sessions > 0;

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="progress-screen">
      <Header title="Progress" subtitle="PBs · volume · consistency" />
      {!hasData ? (
        <EmptyState icon="bar-chart-2" title="No data yet" subtitle="Log your first session to unlock progress charts." testID="progress-empty" />
      ) : (
        <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
          <Card onPress={() => router.push("/report")} style={{ borderColor: colors.brand }} testID="open-report-card">
            <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
              <View style={{ width: 42, height: 42, borderRadius: 21, backgroundColor: colors.brandDim, alignItems: "center", justifyContent: "center" }}>
                <Feather name="award" size={20} color={colors.brand} />
              </View>
              <View style={{ flex: 1 }}>
                <AppText variant="h3">Week 1 → Week 12 Report</AppText>
                <AppText variant="small" style={{ marginTop: 2 }}>Turn your results into a shareable report</AppText>
              </View>
              <Feather name="share-2" size={18} color={colors.brand} />
            </View>
          </Card>

          <Card>
            <View style={{ flexDirection: "row" }}>
              <Stat label="Total volume" value={`${(data.total_volume / 1000).toFixed(1)}k`} unit="kg" accent />
              <Stat label="Sessions" value={data.sessions} />
              <Stat label="PBs tracked" value={data.pbs.length} />
            </View>
          </Card>

          {data.volume_series?.length ? (
            <Card>
              <AppText variant="label" style={{ marginBottom: space.md }}>Weekly volume (kg)</AppText>
              <LineChart
                data={data.volume_series.map((p: any) => ({ value: p.value, label: `W${p.week}` }))}
                width={W}
                height={150}
                thickness={3}
                color={colors.brand}
                startFillColor={colors.brand}
                endFillColor={colors.surface}
                startOpacity={0.25}
                endOpacity={0}
                areaChart
                hideRules
                yAxisColor="transparent"
                xAxisColor={colors.border}
                yAxisTextStyle={{ color: colors.faint, fontSize: 10 }}
                xAxisLabelTextStyle={{ color: colors.faint, fontSize: 10 }}
                dataPointsColor={colors.brand}
                curved
                initialSpacing={12}
              />
            </Card>
          ) : null}

          {data.consistency?.length ? (
            <Card>
              <AppText variant="label" style={{ marginBottom: space.md }}>Consistency (sessions / week)</AppText>
              <BarChart
                data={data.consistency.map((c: any) => ({ value: c.done, label: `W${c.week}`, frontColor: c.done >= c.target ? colors.success : colors.brand }))}
                width={W}
                height={130}
                barWidth={22}
                barBorderRadius={4}
                noOfSections={data.consistency[0]?.target || 2}
                maxValue={data.consistency[0]?.target || 2}
                hideRules
                yAxisColor="transparent"
                xAxisColor={colors.border}
                yAxisTextStyle={{ color: colors.faint, fontSize: 10 }}
                xAxisLabelTextStyle={{ color: colors.faint, fontSize: 10 }}
              />
            </Card>
          ) : null}

          {data.pbs.map((pb: any) => (
            <Card key={pb.exercise}>
              <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.md }}>
                <AppText variant="label">{pb.exercise}</AppText>
                <AppText variant="h3" style={{ color: colors.brand }}>{pb.pb}<AppText variant="small"> kg PB</AppText></AppText>
              </View>
              <LineChart
                data={pb.series.map((p: any) => ({ value: p.value, label: `W${p.week}` }))}
                width={W}
                height={110}
                thickness={2.5}
                color={colors.brand}
                hideRules
                yAxisColor="transparent"
                xAxisColor={colors.border}
                yAxisTextStyle={{ color: colors.faint, fontSize: 10 }}
                xAxisLabelTextStyle={{ color: colors.faint, fontSize: 10 }}
                dataPointsColor={colors.onSurface}
                initialSpacing={12}
              />
            </Card>
          ))}
        </ScrollView>
      )}
    </View>
  );
}

import { useCallback, useState } from "react";
import { View, ScrollView } from "react-native";
import { useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Avatar, Tag, Loading } from "@/src/ui";
import { colors, space, font } from "@/src/theme";

export default function Profile() {
  const { user, logout } = useAuth();
  const [plan, setPlan] = useState<any>(null);
  const [assess, setAssess] = useState<any>(null);

  const load = useCallback(async () => {
    try {
      const plans = await api.get("/admin/plans");
      setPlan(plans.find((p: any) => p.id === user?.pathway));
      setAssess(await api.get("/member/assessments"));
    } catch {}
  }, [user?.pathway]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!user) return <Loading />;
  const p = user.profile || {};

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="profile-screen">
      <Header title="Profile" />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card>
          <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
            <Avatar name={user.name} size={56} />
            <View style={{ flex: 1 }}>
              <AppText variant="h2">{user.name}</AppText>
              <AppText variant="small">{user.email}</AppText>
              <View style={{ flexDirection: "row", gap: 6, marginTop: 6 }}>
                <Tag label={user.role === "youth_athlete" ? "Youth Athlete" : "Member"} severity="low" />
                {plan ? <Tag label={plan.name} severity="low" /> : null}
              </View>
            </View>
          </View>
        </Card>

        <Card>
          <AppText variant="label" style={{ marginBottom: space.sm }}>Membership</AppText>
          {plan ? (
            <>
              <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                <AppText variant="h3">{plan.name}</AppText>
                <AppText variant="h3" style={{ color: colors.brand }}>{plan.price != null ? `$${plan.price}/${plan.cycle}` : "TBC"}</AppText>
              </View>
              {plan.locked_for_life ? <Tag label="Locked for life" severity="low" style={{ alignSelf: "flex-start", marginTop: 8 }} /> : null}
              <AppText variant="body" style={{ marginTop: space.sm }}>{plan.inclusions?.join(" · ")}</AppText>
            </>
          ) : <AppText variant="body">No pathway selected.</AppText>}
        </Card>

        {p.goals?.length ? (
          <Card>
            <AppText variant="label" style={{ marginBottom: space.sm }}>Goals</AppText>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
              {p.goals.map((g: string) => <Tag key={g} label={g} severity="low" />)}
            </View>
            {p.injuries ? <AppText variant="body" style={{ marginTop: space.md }}>Injuries: {p.injuries}</AppText> : null}
          </Card>
        ) : null}

        {assess?.has_baseline ? (
          <Card testID="profile-assessments">
            <AppText variant="label" style={{ marginBottom: space.sm }}>Week 1 / Week 12 testing</AppText>
            {assess.comparison.map((c: any) => (
              <View key={c.key} style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: colors.border }}>
                <AppText variant="body" style={{ color: colors.onSurface, flex: 1 }}>{c.name}</AppText>
                <AppText variant="body">{c.week1}{c.week12 != null ? ` → ${c.week12}` : ""} {c.unit}</AppText>
                {c.change_pct != null ? <AppText variant="body" style={{ color: c.improved ? colors.success : colors.error, width: 60, textAlign: "right" }}>{c.change_pct > 0 ? "+" : ""}{c.change_pct}%</AppText> : <AppText variant="small" style={{ width: 60, textAlign: "right" }}>pending</AppText>}
              </View>
            ))}
          </Card>
        ) : null}

        <Card>
          <AppText variant="label" style={{ marginBottom: space.sm }}>Privacy & consent</AppText>
          <Row icon="check-circle" label="Waiver accepted" ok />
          <Row icon="check-circle" label="Privacy policy accepted (AU)" ok />
          <Row icon="shield" label="Data sharing with coach: on" ok />
          <AppText variant="small" style={{ marginTop: space.sm }}>Consent is revocable. Contact the club to withdraw partner access or export/delete your data.</AppText>
        </Card>

        <Button title="Sign Out" variant="ghost" icon="log-out" onPress={logout} testID="profile-logout" />
      </ScrollView>
    </View>
  );
}

function Row({ icon, label, ok }: any) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 7 }}>
      <Feather name={icon} size={16} color={ok ? colors.success : colors.subtle} />
      <AppText variant="body" style={{ color: colors.onSurface }}>{label}</AppText>
    </View>
  );
}

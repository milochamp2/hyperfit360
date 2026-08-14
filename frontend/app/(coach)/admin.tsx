import { useCallback, useState } from "react";
import { View, ScrollView, Modal, Pressable, Switch } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useFocusEffect } from "expo-router";
import { Feather } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Field, Loading, Tag } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function AdminReports() {
  const { user, logout } = useAuth();
  const isAdmin = user?.role === "admin";
  const [ret, setRet] = useState<any>(null);
  const [plans, setPlans] = useState<any[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [editing, setEditing] = useState<any>(null);

  const load = useCallback(async () => {
    const [r, p] = await Promise.all([api.get("/admin/retention"), api.get("/admin/plans")]);
    setRet(r); setPlans(p);
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!ret) return <Loading testID="admin-loading" />;

  const savePlan = async () => {
    await api.post("/admin/plans", {
      id: editing.id, name: editing.name, price: editing.price === "" || editing.price == null ? null : Number(editing.price),
      cycle: editing.cycle, currency: editing.currency || "AUD", locked_for_life: editing.locked_for_life,
      trial: editing.trial, coached: editing.coached, inclusions: editing.inclusions || [],
      entitlements: editing.entitlements || [], note: editing.note, active: editing.active,
    });
    setEditing(null);
    await load();
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="admin-screen">
      <Header
        title={isAdmin ? "Owner console" : "Reports"}
        subtitle={isAdmin ? "Transparent retention · plans · libraries" : "Transparent retention"}
        right={<Pressable onPress={logout} testID="admin-logout" hitSlop={10}><Feather name="log-out" size={20} color={colors.subtle} /></Pressable>}
      />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
          <Feather name="shield" size={14} color={colors.subtle} />
          <AppText variant="small" style={{ flex: 1 }}>{ret.note}</AppText>
        </View>

        <AppText variant="label">Retention & engagement</AppText>
        {ret.metrics.map((m: any) => (
          <Card key={m.key} testID={`metric-${m.key}`} onPress={() => setExpanded(expanded === m.key ? null : m.key)}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <AppText variant="body" style={{ color: colors.onSurface }}>{m.label}</AppText>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <AppText variant="h3" style={{ color: colors.brand }}>{String(m.value)}</AppText>
                <Feather name={expanded === m.key ? "chevron-up" : "chevron-down"} size={16} color={colors.faint} />
              </View>
            </View>
            {expanded === m.key ? (
              <View style={{ marginTop: space.sm, paddingTop: space.sm, borderTopWidth: 1, borderTopColor: colors.border }}>
                <AppText variant="small">{m.definition}</AppText>
                <AppText variant="small" style={{ color: colors.brand, marginTop: 6 }}>{m.members?.length || 0} member record{(m.members?.length || 0) === 1 ? "" : "s"} behind this figure</AppText>
              </View>
            ) : null}
          </Card>
        ))}

        <AppText variant="label" style={{ marginTop: space.sm }}>Membership plans {isAdmin ? "(tap to edit)" : "(read-only)"}</AppText>
        {plans.map((p) => (
          <Card key={p.id} testID={`plan-${p.id}`} onPress={isAdmin ? () => setEditing({ ...p, price: p.price == null ? "" : String(p.price) }) : undefined} style={!p.active ? { opacity: 0.5 } : undefined}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <View style={{ flex: 1 }}>
                <AppText variant="h3" style={{ fontSize: 16 }}>{p.name}</AppText>
                <AppText variant="small">{p.note}</AppText>
              </View>
              <AppText variant="h3" style={{ color: colors.brand }}>{p.price != null ? `$${p.price}/${p.cycle}` : "TBC"}</AppText>
            </View>
            {p.locked_for_life ? <Tag label="Locked for life" severity="low" style={{ alignSelf: "flex-start", marginTop: 8 }} /> : null}
          </Card>
        ))}

        <Card>
          <AppText variant="label" style={{ marginBottom: 6 }}>Libraries</AppText>
          <AppText variant="body">Exercise & test batteries are configurable. Programs run as editable six-pod Tuesday/Thursday blocks.</AppText>
        </Card>
      </ScrollView>

      {/* Edit plan modal */}
      <Modal visible={!!editing} transparent animationType="slide" onRequestClose={() => setEditing(null)}>
        <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }}>
          <View style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, padding: space.xl, paddingBottom: 40 }}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.lg }}>
              <AppText variant="h2">Edit plan</AppText>
              <Pressable onPress={() => setEditing(null)} testID="plan-edit-close"><Feather name="x" size={24} color={colors.subtle} /></Pressable>
            </View>
            {editing ? (
              <KeyboardAwareScrollView bottomOffset={20} keyboardShouldPersistTaps="handled">
                <Field label="Name" value={editing.name} onChangeText={(v: string) => setEditing((e: any) => ({ ...e, name: v }))} testID="plan-edit-name" />
                <Field label="Price (blank = TBC)" value={editing.price} onChangeText={(v: string) => setEditing((e: any) => ({ ...e, price: v }))} keyboardType="decimal-pad" testID="plan-edit-price" />
                <Field label="Cycle" value={editing.cycle} onChangeText={(v: string) => setEditing((e: any) => ({ ...e, cycle: v }))} testID="plan-edit-cycle" />
                <Field label="Note" value={editing.note} onChangeText={(v: string) => setEditing((e: any) => ({ ...e, note: v }))} multiline testID="plan-edit-note" />
                <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: 8 }}>
                  <AppText variant="body" style={{ color: colors.onSurface }}>Active</AppText>
                  <Switch value={editing.active} onValueChange={(v) => setEditing((e: any) => ({ ...e, active: v }))} trackColor={{ true: colors.brand, false: colors.panel2 }} testID="plan-edit-active" />
                </View>
                <Button title="Save Plan" icon="save" onPress={savePlan} testID="plan-edit-save" style={{ marginTop: space.md }} />
              </KeyboardAwareScrollView>
            ) : null}
          </View>
        </View>
      </Modal>
    </View>
  );
}

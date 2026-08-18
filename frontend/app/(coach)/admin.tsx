import { useCallback, useState } from "react";
import { View, ScrollView, Modal, Pressable } from "react-native";
import { useFocusEffect } from "expo-router";
import { Feather, Ionicons } from "@expo/vector-icons";
import QRCode from "react-native-qrcode-svg";
import * as Clipboard from "expo-clipboard";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Loading, Tag } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

export default function AdminReports() {
  const { user, logout } = useAuth();
  const isAdmin = user?.role === "admin";
  const [ret, setRet] = useState<any>(null);
  const [codes, setCodes] = useState<any[]>([]);
  const [programs, setPrograms] = useState<any[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [showQr, setShowQr] = useState<any>(null);
  const [picker, setPicker] = useState(false);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (isAdmin) {
      const [r, c, p] = await Promise.all([api.get("/admin/retention"), api.get("/admin/access-codes"), api.get("/admin/programs")]);
      setRet(r); setCodes(c); setPrograms(p);
    } else {
      setRet(await api.get("/admin/retention"));
    }
  }, [isAdmin]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!ret) return <Loading testID="admin-loading" />;

  const generate = async (type: "app" | "program", program_id?: string) => {
    setBusy(true);
    try {
      const doc = await api.post("/admin/access-codes", { type, program_id, reusable: true });
      setPicker(false);
      await load();
      setShowQr(doc);
    } catch {} finally { setBusy(false); }
  };

  const deactivate = async (id: string) => {
    await api.del(`/admin/access-codes/${id}`);
    await load();
  };

  const copy = async (code: string) => {
    await Clipboard.setStringAsync(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="admin-screen">
      <Header
        title={isAdmin ? "Owner console" : "Reports"}
        subtitle={isAdmin ? "Retention · access codes" : "Transparent retention"}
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

        {isAdmin ? (
          <>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginTop: space.sm }}>
              <AppText variant="label">Access codes</AppText>
              <Pressable testID="admin-new-code" onPress={() => setPicker(true)} style={{ flexDirection: "row", alignItems: "center", gap: 4 }}>
                <Feather name="plus-circle" size={16} color={colors.brand} />
                <AppText variant="small" style={{ color: colors.brand }}>New code</AppText>
              </Pressable>
            </View>
            <AppText variant="small" style={{ color: colors.faint, marginTop: -4 }}>Members scan or enter a code to unlock the app or a program.</AppText>
            {codes.length === 0 ? (
              <Card><AppText variant="body">No codes yet. Generate one for your members.</AppText></Card>
            ) : codes.map((c) => (
              <Card key={c.id} testID={`code-${c.id}`} style={!c.active ? { opacity: 0.5 } : undefined}>
                <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                  <View style={{ flex: 1 }}>
                    <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                      <AppText variant="h3" style={{ fontSize: 18, letterSpacing: 1 }}>{c.code}</AppText>
                      <Tag label={c.type === "app" ? "App access" : "Program"} severity={c.type === "app" ? "low" : "medium"} />
                    </View>
                    <AppText variant="small" style={{ marginTop: 2 }}>
                      {c.type === "program" ? `Unlocks ${c.program_name || "program"}` : "Unlocks the app"} · used {c.use_count}×
                    </AppText>
                  </View>
                  <View style={{ flexDirection: "row", gap: 4 }}>
                    <Pressable onPress={() => setShowQr(c)} testID={`code-qr-${c.id}`} hitSlop={8} style={{ padding: 8 }}><Ionicons name="qr-code" size={20} color={colors.brand} /></Pressable>
                    {c.active ? <Pressable onPress={() => deactivate(c.id)} testID={`code-off-${c.id}`} hitSlop={8} style={{ padding: 8 }}><Feather name="slash" size={18} color={colors.error} /></Pressable> : null}
                  </View>
                </View>
              </Card>
            ))}
          </>
        ) : null}
      </ScrollView>

      {/* Code type picker */}
      <Modal visible={picker} transparent animationType="slide" onRequestClose={() => setPicker(false)}>
        <View style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.6)", justifyContent: "flex-end" }}>
          <View style={{ backgroundColor: colors.panel, borderTopLeftRadius: radius.xl, borderTopRightRadius: radius.xl, padding: space.xl, paddingBottom: 40 }}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: space.lg }}>
              <AppText variant="h2">Generate a code</AppText>
              <Pressable onPress={() => setPicker(false)} testID="picker-close"><Feather name="x" size={24} color={colors.subtle} /></Pressable>
            </View>
            <Button title="App access code" icon="unlock" onPress={() => generate("app")} loading={busy} testID="gen-app-code" />
            <AppText variant="label" style={{ marginTop: space.lg, marginBottom: space.sm }}>Program unlock code</AppText>
            {programs.map((p) => (
              <Pressable key={p.id} testID={`gen-prog-${p.id}`} onPress={() => generate("program", p.id)} style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: colors.border }}>
                <Ionicons name="barbell" size={18} color={colors.brand} />
                <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{p.name}</AppText>
                <Feather name="chevron-right" size={18} color={colors.faint} />
              </Pressable>
            ))}
          </View>
        </View>
      </Modal>

      {/* QR display */}
      <Modal visible={!!showQr} transparent animationType="fade" onRequestClose={() => setShowQr(null)}>
        <Pressable onPress={() => setShowQr(null)} style={{ flex: 1, backgroundColor: "rgba(0,0,0,0.8)", alignItems: "center", justifyContent: "center", padding: space.xl }}>
          <Pressable onPress={() => {}} style={{ backgroundColor: colors.panel, borderRadius: radius.xl, padding: space.xl, alignItems: "center", width: "100%", maxWidth: 340, borderWidth: 1, borderColor: colors.border }}>
            <AppText variant="label">{showQr?.type === "app" ? "App access code" : "Program unlock code"}</AppText>
            <View style={{ backgroundColor: "#fff", padding: 16, borderRadius: radius.lg, marginVertical: space.lg }}>
              {showQr ? <QRCode value={showQr.code} size={190} backgroundColor="#fff" color="#080B0D" /> : null}
            </View>
            <AppText variant="h1" style={{ letterSpacing: 2 }} testID="qr-code-text">{showQr?.code}</AppText>
            <AppText variant="small" style={{ textAlign: "center", marginTop: 6 }}>Members scan this or type the code on the unlock screen.</AppText>
            <Button title={copied ? "Copied ✓" : "Copy code"} variant="secondary" icon={copied ? "check" : "copy"} onPress={() => copy(showQr.code)} testID="qr-copy" style={{ marginTop: space.lg, alignSelf: "stretch" }} />
            <Button title="Done" variant="ghost" onPress={() => setShowQr(null)} testID="qr-done" style={{ marginTop: space.sm, alignSelf: "stretch" }} />
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

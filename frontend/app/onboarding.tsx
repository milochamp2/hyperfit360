import { useEffect, useState } from "react";
import { View, Pressable, ScrollView } from "react-native";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { Feather } from "@expo/vector-icons";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Button, Field, Card, Logo } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const GOALS = ["Strength", "Fitness", "Body composition", "Sports performance", "Confidence", "Consistency", "Recovery"];
const PARQ = [
  { key: "heart", q: "Heart condition & only do activity recommended by a doctor?" },
  { key: "chest_activity", q: "Chest pain during physical activity?" },
  { key: "dizzy", q: "Dizziness or loss of balance in the last month?" },
  { key: "joint", q: "Bone or joint problem that could worsen with activity?" },
  { key: "meds", q: "Prescribed medication for blood pressure or heart?" },
];
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function Toggle({ value, onChange, testID }: any) {
  return (
    <View style={{ flexDirection: "row", gap: 8 }}>
      {[["Yes", true], ["No", false]].map(([lbl, v]: any) => (
        <Pressable
          key={lbl}
          testID={`${testID}-${lbl}`}
          onPress={() => onChange(v)}
          style={{
            paddingHorizontal: 18, paddingVertical: 8, borderRadius: radius.md, borderWidth: 1,
            borderColor: value === v ? colors.brand : colors.borderStrong,
            backgroundColor: value === v ? colors.brand : colors.panel,
          }}
        >
          <AppText style={{ color: value === v ? colors.onBrand : colors.muted, fontFamily: font.displayMed }}>{lbl}</AppText>
        </Pressable>
      ))}
    </View>
  );
}

function MultiChips({ options, value, onToggle, testIDPrefix }: any) {
  return (
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
      {options.map((o: string) => {
        const active = value.includes(o);
        return (
          <Pressable
            key={o}
            testID={`${testIDPrefix}-${o.replace(/\s+/g, "-").toLowerCase()}`}
            onPress={() => onToggle(o)}
            style={{
              paddingHorizontal: 14, paddingVertical: 9, borderRadius: radius.pill, borderWidth: 1,
              borderColor: active ? colors.brand : colors.borderStrong,
              backgroundColor: active ? colors.brand : colors.panel,
            }}
          >
            <AppText style={{ color: active ? colors.onBrand : colors.muted, fontFamily: font.displayMed, fontSize: 13 }}>{o}</AppText>
          </Pressable>
        );
      })}
    </View>
  );
}

export default function Onboarding() {
  const { refresh, logout } = useAuth();
  const [step, setStep] = useState(0);
  const [plans, setPlans] = useState<any[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [dob, setDob] = useState("");
  const [goals, setGoals] = useState<string[]>([]);
  const [parq, setParq] = useState<Record<string, boolean>>({});
  const [injuries, setInjuries] = useState("");
  const [days, setDays] = useState<string[]>([]);
  const [ec, setEc] = useState({ name: "", phone: "", relationship: "" });
  const [pathway, setPathway] = useState("");
  const [guardian, setGuardian] = useState({ name: "", phone: "", email: "" });
  const [guardianConsent, setGuardianConsent] = useState(false);
  const [waiver, setWaiver] = useState(false);
  const [privacy, setPrivacy] = useState(false);

  useEffect(() => {
    api.get("/admin/plans").then(setPlans).catch(() => {});
  }, []);

  const age = (() => {
    const d = new Date(dob);
    if (isNaN(d.getTime())) return null;
    return (Date.now() - d.getTime()) / (365.25 * 24 * 3600 * 1000);
  })();
  const isMinor = age !== null && age < 18;

  const steps = ["Profile", "Screening", "Emergency", "Pathway", "Consent"];

  const validStep = () => {
    if (step === 0) return /^\d{4}-\d{2}-\d{2}$/.test(dob) && goals.length > 0;
    if (step === 2) return ec.name && ec.phone;
    if (step === 3) return !!pathway;
    if (step === 4) return waiver && privacy && (!isMinor || (guardian.name && guardian.phone && guardianConsent));
    return true;
  };

  const submit = async () => {
    setError("");
    setSubmitting(true);
    try {
      await api.post("/onboarding", {
        dob,
        emergency_contact: ec,
        pathway,
        goals,
        injuries,
        preferred_days: days,
        par_q: parq,
        waiver_accepted: waiver,
        privacy_accepted: privacy,
        sharing: { coach: true, guardian: isMinor, partner: false },
        guardian: isMinor ? guardian : null,
        guardian_consent: isMinor ? guardianConsent : null,
      });
      await refresh();
    } catch (e: any) {
      setError(e?.message || "Could not complete onboarding");
      setSubmitting(false);
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="onboarding-screen">
      <View style={{ paddingTop: 56, paddingHorizontal: space.xl, paddingBottom: space.md }}>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          <Logo size={26} />
          <Pressable onPress={logout} testID="onboarding-logout"><AppText variant="small">Sign out</AppText></Pressable>
        </View>
        <View style={{ flexDirection: "row", gap: 6, marginTop: space.lg }}>
          {steps.map((s, i) => (
            <View key={s} style={{ flex: 1, height: 4, borderRadius: 2, backgroundColor: i <= step ? colors.brand : colors.panel2 }} />
          ))}
        </View>
        <AppText variant="label" style={{ marginTop: space.sm }}>{`Step ${step + 1} / ${steps.length} · ${steps[step]}`}</AppText>
      </View>

      <KeyboardAwareScrollView contentContainerStyle={{ padding: space.xl, paddingBottom: 120 }} bottomOffset={100} keyboardShouldPersistTaps="handled">
        {step === 0 && (
          <View>
            <AppText variant="h2" style={{ marginBottom: space.md }}>Tell us about you</AppText>
            <Field label="Date of birth (YYYY-MM-DD)" placeholder="1994-03-11" value={dob} onChangeText={setDob} testID="ob-dob" />
            {isMinor ? <AppText variant="small" style={{ color: colors.warning, marginTop: -6, marginBottom: space.md }}>Under 18 — guardian consent will be required.</AppText> : null}
            <AppText variant="label" style={{ marginBottom: space.sm }}>Your goals</AppText>
            <MultiChips options={GOALS} value={goals} testIDPrefix="ob-goal" onToggle={(g: string) => setGoals((cur) => cur.includes(g) ? cur.filter((x) => x !== g) : [...cur, g])} />
          </View>
        )}

        {step === 1 && (
          <View>
            <AppText variant="h2" style={{ marginBottom: space.xs }}>Pre-exercise screening</AppText>
            <AppText variant="body" style={{ marginBottom: space.lg }}>PAR-Q. Answer honestly — this keeps training safe.</AppText>
            {PARQ.map((p) => (
              <Card key={p.key} style={{ marginBottom: space.sm }}>
                <AppText variant="body" style={{ marginBottom: space.sm, color: colors.onSurface }}>{p.q}</AppText>
                <Toggle value={parq[p.key]} testID={`ob-parq-${p.key}`} onChange={(v: boolean) => setParq((c) => ({ ...c, [p.key]: v }))} />
              </Card>
            ))}
            <Field label="Injuries / restrictions (optional)" placeholder="e.g. Left knee, avoid deep squats" value={injuries} onChangeText={setInjuries} multiline testID="ob-injuries" style={{ marginTop: space.md }} />
            <AppText variant="label" style={{ marginBottom: space.sm }}>Preferred training days</AppText>
            <MultiChips options={DAYS} value={days} testIDPrefix="ob-day" onToggle={(d: string) => setDays((cur) => cur.includes(d) ? cur.filter((x) => x !== d) : [...cur, d])} />
          </View>
        )}

        {step === 2 && (
          <View>
            <AppText variant="h2" style={{ marginBottom: space.md }}>Emergency contact</AppText>
            <Field label="Name" placeholder="Jess Carter" value={ec.name} onChangeText={(v: string) => setEc((c) => ({ ...c, name: v }))} testID="ob-ec-name" />
            <Field label="Phone" placeholder="+61 400 111 222" value={ec.phone} onChangeText={(v: string) => setEc((c) => ({ ...c, phone: v }))} keyboardType="phone-pad" testID="ob-ec-phone" />
            <Field label="Relationship" placeholder="Partner / Parent" value={ec.relationship} onChangeText={(v: string) => setEc((c) => ({ ...c, relationship: v }))} testID="ob-ec-rel" />
          </View>
        )}

        {step === 3 && (
          <View>
            <AppText variant="h2" style={{ marginBottom: space.md }}>Choose your pathway</AppText>
            {plans.filter((p) => p.active).map((p) => {
              const active = pathway === p.id;
              return (
                <Card key={p.id} testID={`ob-plan-${p.id}`} onPress={() => setPathway(p.id)} style={{ marginBottom: space.sm, borderColor: active ? colors.brand : colors.border }}>
                  <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                    <AppText variant="h3">{p.name}</AppText>
                    <AppText variant="h3" style={{ color: colors.brand }}>{p.price != null ? `$${p.price}` : "TBC"}<AppText variant="small">{p.price != null ? `/${p.cycle}` : ""}</AppText></AppText>
                  </View>
                  <AppText variant="body" style={{ marginTop: 4 }}>{p.inclusions?.slice(0, 3).join(" · ")}</AppText>
                  {active ? <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: space.sm }}><Feather name="check-circle" size={14} color={colors.brand} /><AppText variant="small" style={{ color: colors.brand }}>Selected</AppText></View> : null}
                </Card>
              );
            })}
          </View>
        )}

        {step === 4 && (
          <View>
            {isMinor && (
              <Card style={{ marginBottom: space.lg, borderColor: colors.warning }}>
                <AppText variant="h3" style={{ marginBottom: space.sm }}>Guardian details & consent</AppText>
                <Field label="Guardian name" value={guardian.name} onChangeText={(v: string) => setGuardian((g) => ({ ...g, name: v }))} testID="ob-guardian-name" />
                <Field label="Guardian phone" value={guardian.phone} onChangeText={(v: string) => setGuardian((g) => ({ ...g, phone: v }))} keyboardType="phone-pad" testID="ob-guardian-phone" />
                <Field label="Guardian email" value={guardian.email} onChangeText={(v: string) => setGuardian((g) => ({ ...g, email: v }))} autoCapitalize="none" keyboardType="email-address" testID="ob-guardian-email" />
                <ConsentRow label="I am the parent/guardian and consent to this membership and data handling." value={guardianConsent} onToggle={() => setGuardianConsent((v) => !v)} testID="ob-guardian-consent" />
              </Card>
            )}
            <AppText variant="h2" style={{ marginBottom: space.md }}>Waiver & consent</AppText>
            <ConsentRow label="I accept the pre-exercise waiver and assumption of risk." value={waiver} onToggle={() => setWaiver((v) => !v)} testID="ob-waiver" />
            <ConsentRow label="I accept the Privacy Policy (AU privacy & health records). Consent is revocable." value={privacy} onToggle={() => setPrivacy((v) => !v)} testID="ob-privacy" />
            {error ? <AppText variant="small" style={{ color: colors.error, marginTop: space.sm }} testID="ob-error">{error}</AppText> : null}
          </View>
        )}
      </KeyboardAwareScrollView>

      <View style={{ flexDirection: "row", gap: space.md, padding: space.xl, paddingBottom: 34, borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.surface }}>
        {step > 0 ? <Button title="Back" variant="ghost" onPress={() => setStep((s) => s - 1)} testID="ob-back" style={{ flex: 1 }} /> : null}
        {step < steps.length - 1 ? (
          <Button title="Next" onPress={() => validStep() ? setStep((s) => s + 1) : setError("Complete this step first.")} testID="ob-next" style={{ flex: 2 }} disabled={!validStep()} />
        ) : (
          <Button title="Finish" onPress={submit} loading={submitting} testID="ob-finish" style={{ flex: 2 }} disabled={!validStep()} />
        )}
      </View>
    </View>
  );
}

function ConsentRow({ label, value, onToggle, testID }: any) {
  return (
    <Pressable onPress={onToggle} testID={testID} style={{ flexDirection: "row", gap: 12, alignItems: "center", paddingVertical: 10 }}>
      <View style={{ width: 24, height: 24, borderRadius: 6, borderWidth: 1.5, borderColor: value ? colors.brand : colors.borderStrong, backgroundColor: value ? colors.brand : "transparent", alignItems: "center", justifyContent: "center" }}>
        {value ? <Feather name="check" size={16} color={colors.onBrand} /> : null}
      </View>
      <AppText variant="body" style={{ flex: 1 }}>{label}</AppText>
    </Pressable>
  );
}

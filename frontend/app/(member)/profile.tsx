import { useCallback, useState } from "react";
import { View, ScrollView, LayoutAnimation, Platform, UIManager, TextInput, Pressable, ActivityIndicator, Linking } from "react-native";
import { Ionicons, Feather } from "@expo/vector-icons";
import { useFocusEffect, useRouter } from "expo-router";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Header, Card, Button, Avatar } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";
import { pickAndUpload } from "@/src/upload";
import { DeleteAccountForm } from "@/src/DeleteAccount";
import { ChangePasswordForm } from "@/src/ChangePassword";

if (Platform.OS === "android" && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

const LEGAL_DOCS = [
  { slug: "privacy", title: "Privacy Policy" },
  { slug: "terms", title: "Terms of Use" },
  { slug: "health", title: "Health & Safety Disclaimer" },
];

/**
 * One expandable section of the profile.
 *
 * Only the header toggles it. When the whole card was pressable, a tap on
 * anything inside an open section bubbled up to the toggle and closed it -
 * which unmounted the text inputs mid-tap, so height, weight, the password
 * fields and the delete confirmation could not be typed into at all.
 */
function Row({ icon, title, subtitle, open, onPress, testID, children }: any) {
  return (
    <Card testID={testID} style={{ padding: 0 }}>
      <Pressable
        testID={`${testID}-toggle`}
        onPress={onPress}
        style={({ pressed }: any) => [
          { flexDirection: "row", alignItems: "center", gap: 14, padding: space.lg },
          pressed ? { opacity: 0.85 } : null,
        ]}
      >
        <View style={{ width: 40, height: 40, borderRadius: radius.md, backgroundColor: colors.panel2, alignItems: "center", justifyContent: "center" }}>
          <Ionicons name={icon} size={20} color={colors.brand} />
        </View>
        <View style={{ flex: 1 }}>
          <AppText variant="h3" style={{ fontSize: 15 }}>{title}</AppText>
          <AppText variant="small">{subtitle}</AppText>
        </View>
        <Feather name={open ? "chevron-up" : "chevron-down"} size={18} color={colors.faint} />
      </Pressable>
      {open ? (
        <View style={{ paddingHorizontal: space.lg, paddingBottom: space.lg, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: space.md, gap: 6 }}>
          {children}
        </View>
      ) : null}
    </Card>
  );
}

function workoutDate(iso?: string) {
  if (!iso) return null;
  const d = new Date(iso);
  return isNaN(d.getTime()) ? null : d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
}

function Figure({ label, value, unit }: any) {
  return (
    <View style={{ flex: 1, alignItems: "center" }}>
      <AppText style={{ fontFamily: font.display, fontSize: 22, color: colors.brand }}>
        {value}
        {unit ? <AppText variant="small" style={{ color: colors.brand }}>{unit}</AppText> : null}
      </AppText>
      <AppText variant="small" style={{ color: colors.faint, marginTop: 2, textAlign: "center" }}>{label}</AppText>
    </View>
  );
}

function Line({ label, value }: any) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 4 }}>
      <AppText variant="small">{label}</AppText>
      <AppText variant="body" style={{ color: colors.onSurface, flexShrink: 1, textAlign: "right" }}>{value || "—"}</AppText>
    </View>
  );
}

export default function Profile() {
  const { user, logout, refresh } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState<string | null>(null);
  const [photoBusy, setPhotoBusy] = useState(false);
  const [photoError, setPhotoError] = useState<string | null>(null);
  // Photo storage is a server setting. Until it is on, offering the picker only
  // leads to an upload error, so the controls stay hidden.
  const [photosOn, setPhotosOn] = useState(false);
  const [progress, setProgress] = useState<any>(null);
  const [recent, setRecent] = useState<any[] | null>(null);
  useFocusEffect(useCallback(() => {
    api.get("/media/status").then((m) => setPhotosOn(!!m.configured)).catch(() => setPhotosOn(false));
  }, []));
  const [gym, setGym] = useState<any>(null);
  useFocusEffect(useCallback(() => {
    api.get("/member/gym").then((d) => setGym(d.gym)).catch(() => {});
  }, []));
  const changePhoto = async () => {
    setPhotoError(null);
    try {
      const url = await pickAndUpload("avatar");
      if (!url) return;                       // they backed out of the picker
      setPhotoBusy(true);
      await api.post("/member/avatar", { photo_url: url });
      await refresh();          // re-read the account rather than guessing its new shape
    } catch (e: any) {
      setPhotoError(e?.message || "Couldn't update your photo.");
    } finally { setPhotoBusy(false); }
  };

  const removePhoto = async () => {
    setPhotoError(null);
    setPhotoBusy(true);
    try {
      await api.del("/member/avatar");
      await refresh();
    } catch (e: any) {
      setPhotoError(e?.message || "Couldn't remove your photo.");
    } finally { setPhotoBusy(false); }
  };

  const p = user?.profile || {};
  const isYouth = user?.role === "youth_athlete";

  const [height, setHeight] = useState(p.height_cm != null ? String(p.height_cm) : "");
  const [weight, setWeight] = useState(p.weight_kg != null ? String(p.weight_kg) : "");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const bmi = (() => {
    const h = parseFloat(height), w = parseFloat(weight);
    if (h > 0 && w > 0) return (w / ((h / 100) * (h / 100))).toFixed(1);
    return null;
  })();

  const saveBody = async () => {
    setSaving(true); setSaved(false);
    try {
      const updated = await api.post("/member/profile", {
        height_cm: height ? parseFloat(height) : null,
        weight_kg: weight ? parseFloat(weight) : null,
      });
      if (updated) await refresh();
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch {} finally { setSaving(false); }
  };

  // Failing quietly is right here: a member with nothing logged yet still has
  // a profile to look at, and the card simply does not appear.
  useFocusEffect(useCallback(() => {
    let live = true;
    api.get("/member/progress")
      .then((d) => { if (live) setProgress(d?.summary || null); })
      .catch(() => {});
    // The member's own saved sessions, so their progress lives on their profile.
    api.get("/member/history?limit=5")
      .then((d) => { if (live) setRecent(d?.history || []); })
      .catch(() => { if (live) setRecent([]); });
    return () => { live = false; };
  }, []));

  const expand = (k: string) => {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    setOpen(open === k ? null : k);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }} testID="profile-screen">
      <Header title="Profile & Settings" subtitle="Account, health and app preferences" />
      <ScrollView contentContainerStyle={{ padding: space.lg, gap: space.md, paddingBottom: 40 }}>
        <Card>
          <View style={{ flexDirection: "row", alignItems: "center", gap: space.md }}>
            {/* The photo is the tap target - a separate "edit" link would be a
                second thing to find for something the avatar already implies. */}
            {/* The wrapper is deliberately larger than the avatar so the badge sits
                INSIDE its bounds. Hanging it off the edge with negative offsets
                works on web but is clipped on Android, where a child outside its
                parent is not drawn. */}
            <Pressable
              onPress={changePhoto}
              disabled={photoBusy || !photosOn}
              testID="profile-avatar-edit"
              hitSlop={6}
              style={{ width: 68, height: 68, alignItems: "flex-start", justifyContent: "flex-start" }}
            >
              <Avatar name={user?.name} uri={user?.avatar} size={60} />
              {photosOn ? (
              <View style={{ position: "absolute", right: 0, bottom: 0, width: 24, height: 24, borderRadius: 12, backgroundColor: colors.brand, alignItems: "center", justifyContent: "center", borderWidth: 2, borderColor: colors.surface }}>
                {photoBusy
                  ? <ActivityIndicator size="small" color={colors.onBrand} />
                  : <Feather name="camera" size={11} color={colors.onBrand} />}
              </View>
              ) : null}
            </Pressable>
            <View style={{ flex: 1 }}>
              <AppText variant="h2">{user?.name}</AppText>
              <AppText variant="small">{isYouth ? "Youth Athlete" : "Member"} · HYPERFIT360</AppText>
              {photosOn ? (
              <Pressable onPress={changePhoto} disabled={photoBusy} testID="profile-photo-link">
                <AppText variant="small" style={{ color: colors.brand, marginTop: 4, fontFamily: font.displaySemi }}>
                  {photoBusy ? "Uploading…" : user?.avatar ? "Change photo" : "Add a photo"}
                </AppText>
              </Pressable>
              ) : null}
              {user?.avatar && !photoBusy ? (
                <Pressable onPress={removePhoto} testID="profile-photo-remove">
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>Remove</AppText>
                </Pressable>
              ) : null}
            </View>
          </View>
          {photoError ? (
            <AppText testID="profile-photo-error" variant="small" style={{ color: colors.error, marginTop: space.sm }}>
              {photoError}
            </AppText>
          ) : null}
        </Card>

        {progress && progress.sessions > 0 ? (
          <Card testID="profile-progress">
            <View style={{ flexDirection: "row", alignItems: "center", marginBottom: space.md }}>
              <AppText variant="label" style={{ flex: 1 }}>Your progress</AppText>
              <Pressable onPress={() => router.push("/(member)/progress")} testID="profile-progress-open" hitSlop={8}>
                <AppText variant="small" style={{ color: colors.brand, fontFamily: font.displaySemi }}>See the charts ›</AppText>
              </Pressable>
            </View>

            <View style={{ flexDirection: "row", gap: space.sm }}>
              <Figure label="Sessions logged" value={progress.sessions} />
              <Figure label="Weeks trained" value={progress.weeks_logged} />
              <Figure label="Total lifted" value={Math.round(progress.total_volume / 1000)} unit="t" />
            </View>

            {progress.top_lifts?.length ? (
              <View style={{ marginTop: space.md, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: space.sm }}>
                <AppText variant="small" style={{ color: colors.faint, marginBottom: 6 }}>Your best lifts</AppText>
                {progress.top_lifts.map((l: any) => (
                  <View key={l.exercise} style={{ flexDirection: "row", alignItems: "center", paddingVertical: 5 }}>
                    <AppText variant="body" style={{ flex: 1, color: colors.onSurface }} numberOfLines={1}>{l.exercise}</AppText>
                    <AppText style={{ fontFamily: font.displaySemi, fontSize: 15, color: colors.brand }}>{l.pb} kg</AppText>
                  </View>
                ))}
              </View>
            ) : null}

          </Card>
        ) : null}

        {/* The member's saved workouts, on their own profile: the latest five
            here, each opening that session as logged, and the full history
            with per-lift progress one tap away. */}
        {recent ? (
          <Card testID="profile-workouts">
            <View style={{ flexDirection: "row", alignItems: "center", marginBottom: space.sm }}>
              <AppText variant="label" style={{ flex: 1 }}>My workouts</AppText>
              {recent.length ? (
                <Pressable onPress={() => router.push("/(member)/history")} testID="profile-history-open" hitSlop={8}>
                  <AppText variant="small" style={{ color: colors.brand, fontFamily: font.displaySemi }}>See all ›</AppText>
                </Pressable>
              ) : null}
            </View>
            {recent.length ? recent.map((w: any, i: number) => (
              <Pressable key={`${w.session_id}-${w.week}-${i}`} testID={`profile-workout-${i}`}
                onPress={() => router.push(`/session/${w.session_id}?week=${w.week || 1}`)}
                style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 9,
                         borderTopWidth: i ? 1 : 0, borderTopColor: colors.border }}>
                <View style={{ flex: 1 }}>
                  <AppText variant="body" style={{ color: colors.onSurface }} numberOfLines={1}>{w.title}</AppText>
                  <AppText variant="small" style={{ color: colors.faint, marginTop: 2 }}>
                    {[workoutDate(w.date), w.week ? `Week ${w.week}` : null,
                      w.sets ? `${w.sets} sets` : null,
                      w.volume ? `${w.volume.toLocaleString()} kg lifted` : null].filter(Boolean).join(" · ")}
                  </AppText>
                </View>
                <Feather name="chevron-right" size={17} color={colors.faint} />
              </Pressable>
            )) : (
              <AppText variant="small">
                Every session you save from a program appears here, set by set, so you can look back and track your progress.
              </AppText>
            )}
            {recent.length ? (
              <Button title="All workouts & lift progress" icon="trending-up" variant="secondary" small
                onPress={() => router.push("/(member)/history")} testID="profile-history-all"
                style={{ marginTop: space.sm }} />
            ) : null}
          </Card>
        ) : null}

        <Row icon="person-outline" title="Personal Information" subtitle="Contact & emergency details" open={open === "personal"} onPress={() => expand("personal")} testID="profile-personal">
          <Line label="Email" value={user?.email} />
          <Line label="Mobile" value={user?.mobile} />
          <Line label="Emergency" value={(p.emergency_contact || {}).name} />
          {p.goals?.length ? <Line label="Goals" value={p.goals.join(", ")} /> : null}
        </Row>

        <Row icon="body-outline" title="Height & Weight" subtitle={`${p.height_cm ? p.height_cm + " cm" : "Add height"} · ${p.weight_kg ? p.weight_kg + " kg" : "Add weight"}`} open={open === "body"} onPress={() => expand("body")} testID="profile-body">
          <View style={{ flexDirection: "row", gap: 12 }}>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>Height (cm)</AppText>
              <TextInput testID="profile-height" value={height} onChangeText={setHeight} keyboardType="decimal-pad" placeholder="e.g. 178" placeholderTextColor={colors.faint}
                style={{ height: 44, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 }} />
            </View>
            <View style={{ flex: 1 }}>
              <AppText variant="label" style={{ marginBottom: 6 }}>Weight (kg)</AppText>
              <TextInput testID="profile-weight" value={weight} onChangeText={setWeight} keyboardType="decimal-pad" placeholder="e.g. 76" placeholderTextColor={colors.faint}
                style={{ height: 44, textAlign: "center", backgroundColor: colors.panel2, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.displaySemi, fontSize: 16 }} />
            </View>
          </View>
          {bmi ? <AppText variant="small" style={{ marginTop: 10, color: colors.subtle }}>BMI ≈ <AppText style={{ color: colors.brand, fontFamily: font.displaySemi }}>{bmi}</AppText> — a rough guide only.</AppText> : null}
          <Button title={saved ? "Saved ✓" : "Save"} icon={saved ? "check" : "save"} small variant={saved ? "secondary" : "primary"} onPress={saveBody} loading={saving} testID="profile-body-save" style={{ marginTop: space.md }} />
        </Row>

        <Row icon="medkit-outline" title="Health & Limitations" subtitle="Injuries, warnings & consent" open={open === "health"} onPress={() => expand("health")} testID="profile-health">
          <Line label="Injuries" value={p.injuries} />
          <Line label="Restrictions" value={p.restrictions} />
          <Line label="Training history" value={p.training_history} />
        </Row>

        <Row icon="lock-closed-outline" title="Password"
          subtitle={user?.has_password === false ? "Set a password for email login" : "Change your password"}
          open={open === "password"} onPress={() => expand("password")} testID="profile-password">
          <ChangePasswordForm />
        </Row>

        <Row icon="shield-checkmark-outline" title="Privacy & Consent" subtitle="Data access & sharing" open={open === "privacy"} onPress={() => expand("privacy")} testID="profile-privacy">
          <ConsentLine label="Pre-exercise waiver" at={user?.consent?.waiver?.at} accepted={user?.consent?.waiver?.accepted} />
          <ConsentLine label="Privacy Policy & Terms" at={user?.consent?.privacy?.at} accepted={user?.consent?.privacy?.accepted} />
          <ConsentLine label="Training data shared with your coach" accepted />
          <AppText variant="small" style={{ marginTop: 6 }}>
            Your coach can see your training, check-ins and health answers - that is what they coach from.
            Other members see only what you post in Community.
          </AppText>
          <AppText variant="small" style={{ marginTop: 6 }}>
            To withdraw consent, talk to your coach. To remove everything, use Delete Account below.
          </AppText>
        </Row>

        {isYouth ? (
          <Row icon="people-outline" title="Guardian / Parent" subtitle="Youth only" open={open === "guardian"} onPress={() => expand("guardian")} testID="profile-guardian">
            <Line label="Guardian" value={(p.guardian || {}).name} />
            <Line label="Guardian email" value={(p.guardian || {}).email} />
            <AppText variant="small" style={{ marginTop: 4 }}>Guardian communications are consent-controlled.</AppText>
          </Row>
        ) : null}

        <Row icon="help-circle-outline" title="Help & Support" subtitle="Contact HYPERFIT360" open={open === "help"} onPress={() => expand("help")} testID="profile-help">
          <AppText variant="body">
            Questions about your training? Message your coach from the Programs tab, or send a check-in
            from your program screen. For anything else, the club is here:
          </AppText>
          <ContactLine icon="mail" label={gym?.email || "admin@hyperfit.com.au"}
            onPress={() => Linking.openURL(`mailto:${gym?.email || "admin@hyperfit.com.au"}`).catch(() => {})}
            testID="profile-help-email" />
          <ContactLine icon="phone" label={gym?.phone_display || "0421 327 425"}
            onPress={() => Linking.openURL(`tel:${gym?.phone || "+61421327425"}`).catch(() => {})}
            testID="profile-help-phone" />
          <ContactLine icon="map-pin" label={gym?.address || "3/636 Whitehorse Road, Mitcham VIC 3132"} />
        </Row>

        {/* The documents a member agreed to at signup have to stay reachable
            afterwards - both stores check for this, and it is the difference
            between consent and a checkbox. */}
        <Row icon="document-text-outline" title="Legal" subtitle="Privacy, terms and health"
          open={open === "legal"} onPress={() => expand("legal")} testID="profile-legal">
          {LEGAL_DOCS.map((d) => (
            <Pressable key={d.slug} testID={`legal-link-${d.slug}`}
              onPress={() => router.push(`/legal/${d.slug}`)}
              style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 10 }}>
              <Feather name="file-text" size={15} color={colors.brand} />
              <AppText variant="body" style={{ flex: 1, color: colors.onSurface }}>{d.title}</AppText>
              <Feather name="chevron-right" size={16} color={colors.faint} />
            </Pressable>
          ))}
        </Row>

        <Row icon="information-circle-outline" title="About HYPERFIT360" subtitle="Version & contact" open={open === "about"} onPress={() => expand("about")} testID="profile-about">
          <Line label="App" value="HYPERFIT360" />
          <Line label="Version" value="1.0.0" />
          <Line label="Contact" value="admin@hyperfit.com.au" />
          <AppText variant="small" style={{ marginTop: 4 }}>SELF. CARE. CLUB.</AppText>
        </Row>

        <Button title="Sign Out" variant="ghost" icon="log-out" onPress={logout} testID="profile-logout" style={{ marginTop: space.sm }} />

        {/* Deleting the account has to be possible from inside the app
            (App Store guideline 5.1.1(v)), and has to be hard to do by accident. */}
        <Row icon="trash-outline" title="Delete Account" subtitle="Permanently remove your account and data"
          open={open === "delete"} onPress={() => expand("delete")} testID="profile-delete">
          <DeleteAccountForm />
        </Row>
      </ScrollView>
    </View>
  );
}


function ConsentLine({ label, at, accepted }: { label: string; at?: string; accepted?: boolean }) {
  const when = at ? new Date(at).toLocaleDateString() : null;
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 4 }}>
      <Feather name={accepted ? "check-circle" : "circle"} size={15} color={accepted ? colors.success : colors.faint} />
      <AppText variant="body" style={{ color: colors.onSurface, flex: 1 }}>
        {label}{accepted && when ? ` · ${when}` : accepted ? "" : " · not recorded"}
      </AppText>
    </View>
  );
}

function ContactLine({ icon, label, onPress, testID }: any) {
  const row = (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8 }}>
      <Feather name={icon} size={15} color={onPress ? colors.brand : colors.subtle} />
      <AppText variant="body" style={{ flex: 1, color: onPress ? colors.brand : colors.subtle }}>{label}</AppText>
    </View>
  );
  return onPress ? <Pressable onPress={onPress} testID={testID}>{row}</Pressable> : row;
}

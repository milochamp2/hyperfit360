import { useState } from "react";
import { TextInput, View } from "react-native";
import { useAuth } from "@/src/auth";
import { api, TOKEN_KEY } from "@/src/api";
import { storage } from "@/src/utils/storage";
import { AppText, Button } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const inputStyle = {
  height: 44, paddingHorizontal: 12, backgroundColor: colors.panel2, borderRadius: radius.sm,
  borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.body,
} as const;

const MIN = 8;

/**
 * Change your own password.
 *
 * The only other way to change one is the emailed reset code, which needs an
 * email provider the club has not set up yet - so without this, nobody could
 * change their password at all, including the owner on the seeded default.
 *
 * An Apple or Google account has no password to re-enter; being signed in is
 * what lets them set a first one.
 */
export function ChangePasswordForm() {
  const { user } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [again, setAgain] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [saving, setSaving] = useState(false);

  const hasPassword = user?.has_password !== false;
  const tooShort = next.length > 0 && next.length < MIN;
  const mismatch = again.length > 0 && next !== again;
  const ready = next.length >= MIN && next === again && (!hasPassword || current.length > 0);

  const submit = async () => {
    setSaving(true); setError(null); setDone(false);
    try {
      const res = await api.post("/auth/change-password", {
        current_password: hasPassword ? current : undefined,
        new_password: next,
      });
      // Changing the password ends every earlier session, this one included,
      // so keep the fresh token the server hands back.
      if (res?.access_token) await storage.secureSet(TOKEN_KEY, res.access_token);
      setCurrent(""); setNext(""); setAgain("");
      setDone(true);
    } catch (e: any) {
      setError(e?.message || "Couldn't change the password.");
    } finally { setSaving(false); }
  };

  return (
    <>
      <AppText variant="small" style={{ color: colors.subtle, lineHeight: 19 }}>
        {hasPassword
          ? `Enter your current password, then choose a new one of at least ${MIN} characters.`
          : `You signed in with Apple or Google, so there is no current password. Set one of at least ${MIN} characters to also be able to log in with your email.`}
      </AppText>

      {hasPassword ? (
        <View style={{ marginTop: space.md }}>
          <AppText variant="label" style={{ marginBottom: 6 }}>Current password</AppText>
          <TextInput
            testID="change-password-current"
            value={current}
            onChangeText={(v) => { setCurrent(v); setDone(false); }}
            secureTextEntry
            autoCapitalize="none"
            placeholder="Current password"
            placeholderTextColor={colors.faint}
            style={inputStyle}
          />
        </View>
      ) : null}

      <View style={{ marginTop: space.md }}>
        <AppText variant="label" style={{ marginBottom: 6 }}>New password</AppText>
        <TextInput
          testID="change-password-new"
          value={next}
          onChangeText={(v) => { setNext(v); setDone(false); }}
          secureTextEntry
          autoCapitalize="none"
          placeholder={`At least ${MIN} characters`}
          placeholderTextColor={colors.faint}
          style={inputStyle}
        />
        {tooShort ? (
          <AppText variant="small" style={{ color: colors.warning, marginTop: 6 }}>
            {`${MIN} characters minimum.`}
          </AppText>
        ) : null}
      </View>

      <View style={{ marginTop: space.md }}>
        <AppText variant="label" style={{ marginBottom: 6 }}>New password again</AppText>
        <TextInput
          testID="change-password-again"
          value={again}
          onChangeText={(v) => { setAgain(v); setDone(false); }}
          secureTextEntry
          autoCapitalize="none"
          placeholder="Type it once more"
          placeholderTextColor={colors.faint}
          style={inputStyle}
        />
        {mismatch ? (
          <AppText variant="small" style={{ color: colors.warning, marginTop: 6 }}>
            The two do not match.
          </AppText>
        ) : null}
      </View>

      {error ? (
        <AppText variant="small" testID="change-password-error" style={{ color: colors.error, marginTop: space.sm }}>
          {error}
        </AppText>
      ) : null}
      {done ? (
        <AppText variant="small" testID="change-password-done" style={{ color: colors.success, marginTop: space.sm }}>
          Password changed. Use the new one next time you log in.
        </AppText>
      ) : null}

      <Button
        title={hasPassword ? "Change password" : "Set a password"}
        icon="lock"
        small
        disabled={!ready}
        loading={saving}
        onPress={submit}
        testID="change-password-submit"
        style={{ marginTop: space.md }}
      />
    </>
  );
}

import { useState } from "react";
import { TextInput } from "react-native";
import { useAuth } from "@/src/auth";
import { api } from "@/src/api";
import { AppText, Button } from "@/src/ui";
import { colors, space, radius, font } from "@/src/theme";

const inputStyle = {
  height: 44, paddingHorizontal: 12, backgroundColor: colors.panel2, borderRadius: radius.sm,
  borderWidth: 1, borderColor: colors.border, color: colors.onSurface, fontFamily: font.body,
} as const;

/**
 * Permanent account deletion (App Store guideline 5.1.1(v)).
 *
 * Lives in one place because it has to be reachable from Profile and from the
 * access-code screen: someone who signs up without a gym code never gets past
 * that screen, and still has to be able to remove the account they created.
 */
export function DeleteAccountForm() {
  const { user, logout } = useAuth();
  const [confirm, setConfirm] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Apple and Google accounts have no password to re-enter; the typed DELETE is
  // their confirmation.
  const needsPassword = user?.has_password !== false;

  const submit = async () => {
    setDeleting(true); setError(null);
    try {
      await api.del("/member/account", { confirm, password: needsPassword ? password : undefined });
      await logout();                       // no account left to stay signed in to
    } catch (e: any) {
      setError(e?.message || "Couldn't delete the account.");
    } finally { setDeleting(false); }
  };

  return (
    <>
      <AppText variant="small" style={{ color: colors.subtle, lineHeight: 19 }}>
        This erases your profile, training history, check-ins, coach messages, nutrition
        and recovery logs, and disconnects MyZone. Your posts in Community stay but are
        shown as &quot;Former member&quot;. This cannot be undone.
      </AppText>
      <TextInput
        testID="delete-confirm"
        value={confirm}
        onChangeText={setConfirm}
        placeholder="Type DELETE to confirm"
        placeholderTextColor={colors.faint}
        autoCapitalize="characters"
        autoCorrect={false}
        style={[inputStyle, { marginTop: space.md }]}
      />
      {needsPassword ? (
        <TextInput
          testID="delete-password"
          value={password}
          onChangeText={setPassword}
          placeholder="Your password"
          placeholderTextColor={colors.faint}
          secureTextEntry
          style={[inputStyle, { marginTop: space.sm }]}
        />
      ) : null}
      {error ? (
        <AppText testID="delete-error" variant="small" style={{ color: colors.error, marginTop: space.sm }}>{error}</AppText>
      ) : null}
      <Button
        title="Delete my account"
        variant="danger"
        icon="trash-2"
        disabled={confirm !== "DELETE" || (needsPassword && !password) || deleting}
        loading={deleting}
        onPress={submit}
        testID="delete-submit"
        style={{ marginTop: space.md }}
      />
    </>
  );
}

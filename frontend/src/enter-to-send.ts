import { Platform } from "react-native";

/**
 * Props that make Enter send a message, and Shift+Enter start a new line.
 *
 * Multiline text boxes swallow Enter, which is fine on a phone where people tap
 * the arrow, and wrong everywhere there is a keyboard: pressing Enter appeared
 * to do nothing, so a chat box looked like it did not work at all.
 *
 * Web only. On a phone the return key keeps inserting a line break.
 */
export function enterToSend(send: () => void) {
  if (Platform.OS !== "web") return {};
  return {
    onKeyPress: (e: any) => {
      const ev = e?.nativeEvent ?? {};
      if (ev.key !== "Enter" || ev.shiftKey || ev.altKey || ev.ctrlKey || ev.metaKey) return;
      // Stop the newline this keypress would otherwise insert.
      e?.preventDefault?.();
      send();
    },
  };
}

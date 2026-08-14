import { View } from "react-native";
import { Loading } from "@/src/ui";
import { colors } from "@/src/theme";

// Auth gate in _layout redirects away from "/" based on session state.
export default function Index() {
  return (
    <View style={{ flex: 1, backgroundColor: colors.surface }}>
      <Loading testID="boot-loading" />
    </View>
  );
}

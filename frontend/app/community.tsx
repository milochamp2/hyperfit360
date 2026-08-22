import { useRouter } from "expo-router";
import { CommunityRoom } from "@/src/CommunityRoom";

export default function CommunityRoute() {
  const router = useRouter();
  return <CommunityRoom onBack={() => router.back()} />;
}

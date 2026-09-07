import * as ImagePicker from "expo-image-picker";
import { api } from "@/src/api";

/**
 * Pick an image and upload it, returning the hosted URL.
 *
 * The file goes phone -> Cloudinary directly. Our server only mints the
 * signature, so a slow upload on a bad connection never ties up a worker.
 *
 * Returns null when the person backs out of the picker - that is a normal
 * outcome, not an error worth showing them.
 */
export async function pickAndUpload(kind: "avatar" | "community" | "event"): Promise<string | null> {
  const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
  if (!perm.granted) throw new Error("HYPERFIT360 needs permission to open your photos.");

  const picked = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ["images"],
    allowsEditing: true,
    // Avatars are shown in a circle; an event photo is a wide banner on both
    // the coach's list and the member's dashboard, so crop it that way up front.
    aspect: kind === "avatar" ? [1, 1] : kind === "event" ? [16, 9] : undefined,
    quality: 0.8,                                     // a phone photo, not a print master
  });
  if (picked.canceled || !picked.assets?.length) return null;

  const asset = picked.assets[0];

  // The signature is scoped to a folder and a public_id, so it cannot be reused
  // to upload somewhere else.
  const sig = await api.post("/media/sign", { kind });

  const form = new FormData();
  form.append("file", {
    uri: asset.uri,
    name: asset.fileName || "upload.jpg",
    type: asset.mimeType || "image/jpeg",
  } as any);
  form.append("api_key", String(sig.api_key));
  form.append("timestamp", String(sig.timestamp));
  form.append("folder", sig.folder);
  form.append("public_id", sig.public_id);
  form.append("signature", sig.signature);

  const res = await fetch(sig.url, { method: "POST", body: form });
  if (!res.ok) throw new Error("The photo could not be uploaded. Please try again.");

  const out = await res.json();
  if (!out.secure_url) throw new Error("The photo could not be uploaded. Please try again.");
  return out.secure_url as string;
}

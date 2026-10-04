import { Platform } from "react-native";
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
export async function pickAndUpload(kind: "avatar" | "event" | "machine"): Promise<string | null> {
  // The browser asks for the file through its own picker dialog, and has no
  // media-library permission to grant. Asking anyway fails on some browsers.
  if (Platform.OS !== "web") {
    const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!perm.granted) throw new Error("HYPERFIT360 needs permission to open your photos.");
  }

  const picked = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ["images"],
    allowsEditing: true,
    // Avatars are shown in a circle; an event photo is a wide banner on both
    // the coach's list and the member's dashboard, so crop it that way up front.
    // A gym machine is a tall object in a narrow space, so 4:3 upright is the
    // crop a phone naturally takes of one.
    aspect: kind === "avatar" ? [1, 1] : kind === "event" ? [16, 9]
      : kind === "machine" ? [4, 3] : undefined,
    quality: 0.8,                                     // a phone photo, not a print master
  });
  if (picked.canceled || !picked.assets?.length) return null;

  const asset = picked.assets[0];

  // The signature is scoped to a folder and a public_id, so it cannot be reused
  // to upload somewhere else.
  const sig = await api.post("/media/sign", { kind });

  const form = new FormData();
  const filename = asset.fileName || "upload.jpg";

  if (Platform.OS === "web") {
    // Browser FormData only understands Blobs and strings. Handed React
    // Native's {uri, name, type} it appends the string "[object Object]",
    // which Cloudinary rejects - so read the picked file back as a Blob.
    const blob = await (await fetch(asset.uri)).blob();
    form.append("file", blob, filename);
  } else {
    form.append("file", { uri: asset.uri, name: filename, type: asset.mimeType || "image/jpeg" } as any);
  }

  form.append("api_key", String(sig.api_key));
  form.append("timestamp", String(sig.timestamp));
  form.append("folder", sig.folder);
  form.append("public_id", sig.public_id);
  form.append("signature", sig.signature);

  const res = await fetch(sig.url, { method: "POST", body: form });
  if (!res.ok) {
    // Cloudinary says exactly what was wrong. Swallowing it cost a day of
    // guessing at a working signature and a malformed file field.
    let detail = "";
    try { detail = (await res.json())?.error?.message || ""; } catch { /* not JSON */ }
    throw new Error(detail
      ? `The photo could not be uploaded: ${detail}`
      : "The photo could not be uploaded. Please try again.");
  }

  const out = await res.json();
  if (!out.secure_url) throw new Error("The photo could not be uploaded. Please try again.");
  return out.secure_url as string;
}

// Class logo images. Populated as the client supplies logos for each class.
// Keys match the `logo` field returned by /api/member/classes.
// Until a logo image is added here, the Classes UI falls back to an accent icon tile.
export const CLASS_LOGOS: Record<string, any> = {
  engine: require("@/assets/images/class-engine.png"),
  strength: require("@/assets/images/class-strength.png"),
  hyrox: require("@/assets/images/class-hyrox.png"),
  hybrid: require("@/assets/images/class-hybrid.png"),
  boxing: require("@/assets/images/class-boxing.png"),
  // Hyper Chamber session logos (boxing)
  hc_tempo: require("@/assets/images/hc-tempo.png"),
  hc_stride: require("@/assets/images/hc-stride.png"),
  hc_sweat: require("@/assets/images/hc-sweat.png"),
  hc_skill: require("@/assets/images/hc-skill.png"),
  hc_rumble: require("@/assets/images/hc-rumble.png"),
};

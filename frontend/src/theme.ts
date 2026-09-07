// HyperFit Mitcham theme — dark performance-console.
export const colors = {
  surface: "#080B0D",
  panel: "#10151A",
  panel2: "#1A2129",
  onSurface: "#FFFFFF",
  muted: "#E5E7EB",
  subtle: "#9AA5B1",
  // #5B6672 measured 2.77:1 on panel2 and 3.37:1 on surface - under the 4.5:1
  // WCAG AA wants for small text, and this token dresses 149 labels. Lightened
  // until the worst background clears AA while staying dimmer than `subtle`.
  faint: "#7F8A96",
  brand: "#22E4E4",
  onBrand: "#080B0D",
  brandDim: "#0B4242",
  brandSecondary: "#16A3A3",
  success: "#34D399",
  warning: "#FBBF24",
  error: "#EF4444",
  info: "#60A5FA",
  border: "#1E293B",
  borderStrong: "#334155",
};

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, xxxl: 48 };
export const radius = { sm: 4, md: 8, lg: 12, xl: 16, pill: 999 };

export const font = {
  display: "BarlowCondensed-Bold",
  displaySemi: "BarlowCondensed-SemiBold",
  displayMed: "BarlowCondensed-Medium",
  displayReg: "BarlowCondensed-Regular",
  body: "DMSans",
  serif: "Playfair",
  montserrat: "Montserrat-Bold",
};

export const severityColor = (s?: string) =>
  s === "high" ? colors.error : s === "medium" ? colors.warning : colors.info;

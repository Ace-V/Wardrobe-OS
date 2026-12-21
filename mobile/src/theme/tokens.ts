/**
 * Centralized minimalist fashion-catalogue design tokens for WardrobeOS.
 */

export const colors = {
  canvas: "#FAFAF8",
  surface: "#FFFFFF",
  surfaceMuted: "#F3F2EE",
  ink: "#141413",
  inkSecondary: "#57554F",
  inkMuted: "#8C8980",
  borderSubtle: "#EAE8E3",
  borderStrong: "#D4D0C8",
  accent: "#141413",
  accentMuted: "#F1F0EC",
  danger: "#9E2A2B",
  dangerBg: "#FBECEC",
  success: "#1B6B4A",
  successBg: "#EBF5F0",
  warning: "#9A6700",
  warningBg: "#FDF5E6",
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 28,
} as const;

export const radius = {
  sm: 8,
  md: 12,
  lg: 16,
  pill: 9999,
} as const;

export const availabilityMeta: Record<
  string,
  { label: string; color: string; bg: string }
> = {
  AVAILABLE: { label: "Available", color: "#1B6B4A", bg: "#EBF5F0" },
  IN_LAUNDRY: { label: "In Laundry", color: "#9A6700", bg: "#FDF5E6" },
  STORED_AWAY: { label: "Stored Away", color: "#495867", bg: "#EEF2F6" },
  DONATED: { label: "Donated", color: "#5B4B8A", bg: "#F3F0F9" },
  DISCARDED: { label: "Discarded", color: "#9E2A2B", bg: "#FBECEC" },
};

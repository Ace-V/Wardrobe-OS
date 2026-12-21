/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./App.{ts,tsx}", "./src/**/*.{ts,tsx}"],
  presets: [require("nativewind/preset")],
  theme: {
    extend: {
      colors: {
        canvas: "#FAFAF8",
        surface: "#FFFFFF",
        ink: {
          DEFAULT: "#141413",
          secondary: "#57554F",
          muted: "#8C8980",
        },
        border: {
          subtle: "#EAE8E3",
          strong: "#D4D0C8",
        },
        accent: {
          DEFAULT: "#1F2937",
          soft: "#F1F0EC",
        },
        status: {
          available: "#1B6B4A",
          availableBg: "#EBF5F0",
          laundry: "#9A6700",
          laundryBg: "#FDF5E6",
          stored: "#495867",
          storedBg: "#EEF2F6",
          donated: "#5B4B8A",
          donatedBg: "#F3F0F9",
          discarded: "#9E2A2B",
          discardedBg: "#FBECEC",
        },
      },
      borderRadius: {
        card: "16px",
        control: "12px",
        pill: "9999px",
      },
    },
  },
  plugins: [],
};

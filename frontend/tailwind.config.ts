import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/app/**/*.{ts,tsx}",
    "./src/components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Hepalys palette — derived from the logo
        bg: "#F7F9FA",
        ink: {
          DEFAULT: "#0F172A",
          muted: "#64748B",
          soft: "#94A3B8",
        },
        primary: {
          DEFAULT: "#0D3B4F",  // deep navy
          50: "#F0F7FA",
          100: "#DCEAF1",
          200: "#B6D2DE",
          300: "#7FACBE",
          400: "#3E83A1",
          500: "#1F6F8B",  // accent teal
          600: "#155368",
          700: "#0D3B4F",
          800: "#0A2E3D",
          900: "#06212C",
        },
        alert: {
          DEFAULT: "#E8632A",
          soft: "#FEF1EA",
          ink: "#92290E",
        },
        success: {
          DEFAULT: "#1F6F8B",
          soft: "#E3F0F4",
        },
        border: {
          DEFAULT: "#E2E8F0",
          strong: "#CBD5E1",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 23, 42, 0.04), 0 1px 1px rgba(15, 23, 42, 0.03)",
        elev: "0 4px 24px rgba(15, 23, 42, 0.06), 0 2px 6px rgba(15, 23, 42, 0.04)",
        hero: "0 12px 40px rgba(15, 23, 42, 0.08), 0 4px 12px rgba(15, 23, 42, 0.05)",
      },
      borderRadius: {
        card: "1rem",
      },
      keyframes: {
        pulseSoft: {
          "0%, 100%": { opacity: "1", transform: "scale(1)" },
          "50%": { opacity: "0.92", transform: "scale(1.015)" },
        },
        countUp: {
          "0%": { opacity: "0", transform: "translateY(4px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "pulse-soft": "pulseSoft 1.6s ease-in-out infinite",
        "count-up": "countUp 0.35s ease-out both",
      },
    },
  },
  plugins: [],
};

export default config;

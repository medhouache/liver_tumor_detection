import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { NavBar } from "@/components/NavBar";
import { DisclaimerFooter } from "@/components/DisclaimerFooter";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Hepalys — Liver Tumour Detection",
  description:
    "AI-assisted liver tumour segmentation, fusion and vessel-distance analysis.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="min-h-screen flex flex-col font-sans">
        <NavBar />
        <main className="flex-1 w-full">{children}</main>
        <DisclaimerFooter />
      </body>
    </html>
  );
}

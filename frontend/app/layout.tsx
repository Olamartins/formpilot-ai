import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import { Providers } from "@/components/providers";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: "FormPilot AI — From document to digital form in minutes",
    template: "%s · FormPilot AI",
  },
  description:
    "Upload a Word document or PDF and FormPilot AI extracts the questions, response options and sections, then publishes to Google Forms or prepares a Microsoft Forms import.",
  keywords: ["document to form", "Word to Google Forms", "PDF to form", "questionnaire converter", "survey digitisation", "Microsoft Forms import"],
  openGraph: {
    type: "website",
    siteName: "FormPilot AI",
    title: "FormPilot AI — From document to digital form in minutes",
    description: "Turn questionnaires, surveys and quizzes into publishable online forms automatically.",
    url: SITE_URL,
  },
  twitter: { card: "summary_large_image", title: "FormPilot AI", description: "From document to digital form in minutes." },
  icons: { icon: "/icon.svg" },
};

export const viewport: Viewport = { themeColor: "#3b55f0", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="min-h-screen antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

import type { MetadataRoute } from "next";

const SITE = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000";

export default function sitemap(): MetadataRoute.Sitemap {
  const now = new Date();
  return ["", "/#how-it-works", "/#pricing", "/#faq", "/register", "/login", "/privacy", "/terms"].map((p) => ({
    url: `${SITE}${p}`,
    lastModified: now,
    changeFrequency: "monthly",
    priority: p === "" ? 1 : 0.6,
  }));
}

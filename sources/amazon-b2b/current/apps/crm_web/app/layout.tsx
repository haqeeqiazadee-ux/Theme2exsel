import type { Metadata, Viewport } from "next";
import "./styles.css";

import CrmFooter from "./components/CrmFooter";

/**
 * theme2exsel pairs Mulish (display: 400 and 800) with the system stack for
 * body text — see --display / --body in styles.css. The theme's own woff2
 * files are served from /public/fonts through the @font-face rules at the top
 * of styles.css, so no external font request is made; like the theme, the 800
 * face (every heading) is preloaded.
 */
export const metadata: Metadata = {
  title: "Exsel CRM control room",
  description: "Internal Exsel deal, customer, inventory and commercial operations",
  manifest: "/manifest.webmanifest",
  // PERF-COLD-START (2026-10-19): the icon lives in /public so the CDN serves
  // it directly. As app/icon.svg it was a prerendered app route, which the
  // Netlify Next runtime serves through the server function: every durable-
  // cache miss paid a full function cold start (~4.7 s measured) for 259 bytes.
  icons: { icon: "/icon.svg" },
  robots: { index: false, follow: false, noarchive: true, nosnippet: true },
};

export const viewport: Viewport = {
  themeColor: "#FFFFFF",
  colorScheme: "light",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <head>
        <link rel="preload" href="/fonts/mulish-800.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
      </head>
      <body>
        {children}
        <CrmFooter />
      </body>
    </html>
  );
}

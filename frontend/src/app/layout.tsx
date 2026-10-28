import type { Metadata, Viewport } from "next";
import { Inter, Manrope, Newsreader, Noto_Sans_Devanagari } from "next/font/google";
import { BRAND } from "@/config/brand";
import { appContentSecurityPolicy } from "@/config/csp";
import { AuthProvider } from "@/features/auth/auth-context";
import { ConnectionBanner } from "@/components/layout/connection-banner";
import { DisclaimerBar } from "@/components/layout/disclaimer-bar";
import { NO_FLASH_SCRIPT } from "@/features/settings/theme";
import { t } from "@/i18n";
import "./globals.css";

const manrope = Manrope({ variable: "--font-manrope", subsets: ["latin"], weight: ["500", "600"] });
const inter = Inter({ variable: "--font-inter", subsets: ["latin"], weight: ["400", "500"] });
const newsreader = Newsreader({ variable: "--font-newsreader", subsets: ["latin"], weight: ["400", "500"] });
const devanagari = Noto_Sans_Devanagari({ variable: "--font-devanagari", subsets: ["devanagari"], weight: ["400", "500"] });

export const metadata: Metadata = {
  title: { default: `${BRAND.name} — second-opinion preparation`, template: `%s · ${BRAND.name}` },
  description: BRAND.description,
  applicationName: BRAND.name,
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  // The phone app is not a page to pinch and drag around: the text size follows the phone's font setting instead.
  ...(process.env.NEXT_PUBLIC_TARGET === "app" ? { maximumScale: 1, userScalable: false } : {}),
  viewportFit: "cover", // draw edge to edge; globals.css pads by the safe-area insets so nothing sits under a notch or gesture bar
  themeColor: "#14171c",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    // The font variables must live on <html>: `html { font-family: var(--font-sans) }` (globals.css) reads them there.
    // Declared on <body> they were undefined at <html>, the whole declaration was invalid and body text fell back to
    // the browser default serif.
    <html lang="en" suppressHydrationWarning data-target={process.env.NEXT_PUBLIC_TARGET === "app" ? "app" : undefined} className={`${manrope.variable} ${inter.variable} ${devanagari.variable} ${newsreader.variable}`}>
      {process.env.NEXT_PUBLIC_TARGET === "app" && (
        <head>
          <meta httpEquiv="Content-Security-Policy" content={appContentSecurityPolicy()} />
        </head>
      )}
      <body className="min-h-dvh">
        <script dangerouslySetInnerHTML={{ __html: NO_FLASH_SCRIPT }} />
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[60] focus:rounded-lg focus:bg-primary focus:px-4 focus:py-2 focus:text-primary-foreground"
        >
          {t("common.skipToContent")}
        </a>
        <div className="app-scroll">
          <AuthProvider>
            <ConnectionBanner />
            {children}
            <DisclaimerBar />
          </AuthProvider>
        </div>
      </body>
    </html>
  );
}

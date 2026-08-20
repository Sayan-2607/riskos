import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "RISKOS — Merchant Loss Intelligence",
  description: "AI Merchant Loss Intelligence & Response Engine",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full antialiased">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-full flex flex-col">
        <header className="border-b border-[var(--border)] bg-[var(--surface)]/80 backdrop-blur sticky top-0 z-50">
          <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
            <Link href="/" className="flex items-center gap-2.5 group">
              <span className="relative flex h-2 w-2">
                <span className="pulse-dot absolute inline-flex h-full w-full rounded-full bg-[var(--signal-safe)]" />
              </span>
              <span className="font-display font-bold tracking-tight text-[15px]">
                RISK<span className="text-[var(--signal-amber)]">OS</span>
              </span>
              <span className="hidden sm:inline text-[11px] text-[var(--text-muted)] font-mono ml-1 pt-0.5">
                MERCHANT LOSS INTELLIGENCE
              </span>
            </Link>
            <nav className="flex items-center gap-1 text-[13px] font-medium">
              <NavLink href="/">Control Room</NavLink>
              <NavLink href="/clusters">Risk Clusters</NavLink>
              <NavLink href="/chargebacks">Chargebacks</NavLink>
            </nav>
          </div>
        </header>
        <main className="flex-1">{children}</main>
        <footer className="border-t border-[var(--border)] py-4">
          <div className="max-w-7xl mx-auto px-6 text-[11px] text-[var(--text-muted)] font-mono flex justify-between">
            <span>RISKOS — synthetic demo dataset, not production merchant data</span>
            <span>track 02 · ai risk manager</span>
          </div>
        </footer>
      </body>
    </html>
  );
}

function NavLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="px-3 py-1.5 rounded-md text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--surface-hover)] transition-colors"
    >
      {children}
    </Link>
  );
}

import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Google Cloud JSON Extractor",
  description:
    "Sign in with Google, pick a project, and download a zip with 3 Gemini service-account JSON keys.",
};

function KeyIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="7.5" cy="15.5" r="4.5" />
      <path d="m11 12 9.5-9.5" />
      <path d="m15.5 7.5 3 3" />
      <path d="m18.5 4.5 2 2" />
    </svg>
  );
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="site-header">
          <div className="header-inner">
            <span className="logo-mark" aria-hidden="true"><KeyIcon /></span>
            <span className="brand">
              JSON Extractor
              <small>Google Cloud · Gemini keys</small>
            </span>
            <span className="hydra-badge" title="Built by Hydra Crypto">✦ by Hydra Crypto</span>
            <span className="header-spacer" />
            <span className="header-pill">3 keys · One zip</span>
          </div>
        </header>
        <main className="container">{children}</main>
        <footer className="container footer">
          <span className="hydra-footer">✦ Built by Hydra Crypto</span>
          <span className="footer-dot">·</span>
          <a href="/privacy">Privacy</a>
          <span className="footer-dot">·</span>
          <a href="https://t.me/Hydra_Crypto" target="_blank" rel="noopener noreferrer">Telegram</a>
        </footer>
      </body>
    </html>
  );
}

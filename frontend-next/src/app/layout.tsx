import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Google Cloud JSON Extractor",
  description:
    "Sign in with Google, pick a project, and download a zip with 3 Gemini service-account JSON keys.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="site-header">
          <div className="container header-inner">
            <span className="brand">Google Cloud JSON Extractor</span>
            <span className="header-note">3 Gemini service-account keys · one zip</span>
          </div>
        </header>
        <main className="container">{children}</main>
        <footer className="container footer">
          JSON keys are like passwords — they can use your $300 trial credit.
          Store the zip safely and never share it or commit it to git.
        </footer>
      </body>
    </html>
  );
}

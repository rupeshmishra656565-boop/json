"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { fetchMe, loginUrl, fetchAccessStatus, verifyAccessKey } from "@/lib/api";

function GoogleG() {
  return (
    <svg className="g-logo" viewBox="0 0 24 24" aria-hidden="true">
      <path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47a5.53 5.53 0 0 1-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z" />
      <path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09A12 12 0 0 0 12 24z" />
      <path fill="#FBBC05" d="M5.27 14.29A7.2 7.2 0 0 1 4.89 12c0-.8.14-1.57.38-2.29V6.62H1.29a12 12 0 0 0 0 10.76l3.98-3.09z" />
      <path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42A11.98 11.98 0 0 0 12 0 12 12 0 0 0 1.29 6.62l3.98 3.09C6.22 6.86 8.87 4.75 12 4.75z" />
    </svg>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hasAccess, setHasAccess] = useState(false);
  const [keyInput, setKeyInput] = useState("");
  const [keyError, setKeyError] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);

  useEffect(() => {
    fetchAccessStatus()
      .then((ok) => {
        setHasAccess(ok);
        if (!ok) { setChecking(false); return; }
        return fetchMe().then((me) => {
          if (me) router.replace("/dashboard");
          else setChecking(false);
        });
      })
      .catch((e: Error) => {
        setError(e.message);
        setChecking(false);
      });
  }, [router]);

  async function submitKey() {
    if (!keyInput.trim()) { setKeyError("Enter your access key first."); return; }
    setVerifying(true);
    setKeyError(null);
    try {
      await verifyAccessKey(keyInput.trim());
      setHasAccess(true);
      setChecking(false);
    } catch (e) {
      setKeyError(e instanceof Error ? e.message : "Wrong key.");
    } finally {
      setVerifying(false);
    }
  }

  return (
    <>
      <div className="card hero">
        <div className="hydra-banner">✦ by Hydra Crypto</div>
        <span className="eyebrow">Made for $300 free-trial projects</span>
        <h1>Get 3 Gemini JSON keys<br />in one click.</h1>
        <p className="lead">
          Sign in with Google, pick your Google Cloud project, and download a
          zip with 3 Gemini service-account JSON keys. No browser clicking —
          the backend calls the official Google Cloud APIs.
        </p>
        {!hasAccess ? (
          <div className="key-gate">
            <h2>Enter your access key</h2>
            <p className="muted">
              This site is locked. Ask the admin for a key — each key works
              once and expires after 5 minutes.
            </p>
            <input
              className="key-input"
              value={keyInput}
              onChange={(e) => setKeyInput(e.target.value.toUpperCase())}
              onKeyDown={(e) => { if (e.key === "Enter") submitKey(); }}
              placeholder="HYDRA-XXXX-XXXX"
              autoComplete="off"
            />
            <button className="button button-block" onClick={submitKey} disabled={verifying}>
              {verifying ? "Checking key…" : "Unlock with key"}
            </button>
            {keyError && <p className="alert alert-error" role="alert">{keyError}</p>}
          </div>
        ) : (
          <div className="hero-actions">
            {checking ? (
              <p className="muted">Checking if you are already signed in…</p>
            ) : (
              <a className="button button-google" href={loginUrl()}>
                <GoogleG /> Continue with Google
              </a>
            )}
            <span className="muted">No billing check · No paid upgrade</span>
          </div>
        )}
        {error && (
          <p className="alert alert-error" role="alert">
            Could not reach the backend: {error} — is the backend running?
          </p>
        )}
        <div className="trust-row">
          <span className="trust-chip">✓ 3 service accounts</span>
          <span className="trust-chip">✓ 3 roles each</span>
          <span className="trust-chip">✓ Auto-deletes after download</span>
        </div>
      </div>

      <div className="grid-3">
        <div className="feature">
          <span className="feature-num">1</span>
          <h3>Sign in</h3>
          <p>Use the Google account that owns your project. Nothing to install.</p>
        </div>
        <div className="feature">
          <span className="feature-num">2</span>
          <h3>Pick a project</h3>
          <p>We enable the Gemini APIs and fix the key-creation org policy once, automatically.</p>
        </div>
        <div className="feature">
          <span className="feature-num">3</span>
          <h3>Download the zip</h3>
          <p>3 service accounts, 3 roles each, one JSON key per account — in one zip.</p>
        </div>
      </div>

      <div className="card card-tight">
        <h2>What you get</h2>
        <div className="file-row">
          <span className="file-chip">sa-1.json</span>
          <span className="file-chip">sa-2.json</span>
          <span className="file-chip">sa-3.json</span>
          <span className="file-chip">gemini-keys.zip</span>
        </div>
        <p className="muted">
          Each key has Agent Platform Administrator, Service Usage Consumer and
          Service Account User. The server copy is deleted after you download
          it, or after 10 minutes.
        </p>
      </div>
    </>
  );
}

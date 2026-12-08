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

function TelegramIcon() {
  return (
    <svg className="tg-logo" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M21.9 3.3 18.8 18c-.2 1-.8 1.2-1.7.8l-4.6-3.4-2.2 2.1c-.2.2-.4.4-.9.4l.3-4.6L18 6.9c.4-.3-.1-.5-.6-.2L7.2 13.1 2.7 11.7c-1-.3-1-1 .2-1.4l17.6-6.8c.8-.3 1.5.2 1.4 1.8z" />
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
    if (!keyInput.trim()) { setKeyError("Enter your access key."); return; }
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
    <div className="card hero hero-premium">
      <div className="hydra-banner">✦ by Hydra Crypto</div>
      <h1>Get 3 <span className="accent-text">Gemini</span> JSON keys<br />in one click.</h1>
      {!hasAccess ? (
        <div className="key-gate">
          <label className="key-label" htmlFor="access-key">Access key</label>
          <input
            id="access-key"
            className="key-input"
            value={keyInput}
            onChange={(e) => setKeyInput(e.target.value.toUpperCase())}
            onKeyDown={(e) => { if (e.key === "Enter") submitKey(); }}
            placeholder="HYDRA-XXXX-XXXX"
            autoComplete="off"
          />
          <button className="button button-primary button-block" onClick={submitKey} disabled={verifying}>
            {verifying ? "Checking…" : "Unlock"}
          </button>
          {keyError && <p className="alert alert-error" role="alert">{keyError}</p>}
        </div>
      ) : (
        <div className="hero-actions">
          {checking ? (
            <p className="muted">Checking…</p>
          ) : (
            <a className="button button-google" href={loginUrl()}>
              <GoogleG /> Continue with Google
            </a>
          )}
        </div>
      )}
      {error && <p className="alert alert-error" role="alert">{error}</p>}
      <div className="divider"><span>or</span></div>
      <a
        className="button button-telegram"
        href="https://t.me/Hydra_Crypto"
        target="_blank"
        rel="noopener noreferrer"
      >
        <TelegramIcon /> Join our Telegram channel
      </a>
    </div>
  );
}

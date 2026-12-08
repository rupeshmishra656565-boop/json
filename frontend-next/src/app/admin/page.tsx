"use client";

import { useState } from "react";
import { generateAdminKey, listAdminKeys, revokeAdminKey, type AdminKey } from "@/lib/api";

export default function AdminPage() {
  const [secret, setSecret] = useState("");
  const [unlocked, setUnlocked] = useState(false);
  const [keys, setKeys] = useState<AdminKey[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);

  async function refresh(s: string) {
    try {
      setKeys(await listAdminKeys(s));
      setUnlocked(true);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Wrong secret.");
      setUnlocked(false);
    }
  }

  async function generate() {
    setBusy(true);
    try {
      const k = await generateAdminKey(secret);
      setKeys((prev) => [k, ...prev]);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not generate key.");
    } finally {
      setBusy(false);
    }
  }

  async function revoke(code: string) {
    await revokeAdminKey(secret, code);
    setKeys((prev) => prev.filter((k) => k.code !== code));
  }

  async function copy(code: string) {
    // Robust copy: Clipboard API first, textarea fallback for
    // browsers / WebViews where clipboard.writeText is blocked.
    // Only show "Copied" when it actually worked.
    let ok = false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(code);
        ok = true;
      }
    } catch {
      ok = false;
    }
    if (!ok) {
      try {
        const ta = document.createElement("textarea");
        ta.value = code;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        ok = document.execCommand("copy");
        document.body.removeChild(ta);
      } catch {
        ok = false;
      }
    }
    if (ok) {
      setCopied(code);
      setTimeout(() => setCopied(null), 1500);
    } else {
      setError("Copy failed — long-press the key to copy it manually.");
    }
  }

  return (
    <>
      <div className="card hero hero-premium">
        <div className="hydra-banner">✦ Hydra Crypto — Admin</div>
        <h1>Access keys</h1>
        <div className="key-gate">
          <label className="key-label" htmlFor="admin-secret">Admin secret</label>
          <input
            id="admin-secret"
            type="password"
            value={secret}
            onChange={(e) => setSecret(e.target.value)}
            placeholder="••••••••"
            autoComplete="off"
          />
          {!unlocked ? (
            <button className="button button-primary button-block" onClick={() => refresh(secret)} disabled={!secret}>
              Unlock admin
            </button>
          ) : (
            <button className="button button-primary button-block" onClick={generate} disabled={busy}>
              {busy ? "Generating…" : "＋ Generate new key"}
            </button>
          )}
          {error && <p className="alert alert-error" role="alert">{error}</p>}
        </div>
      </div>

      {unlocked && (
        <div className="card card-tight">
          <div className="topbar">
            <h2 style={{ margin: 0 }}>Keys · {keys.length}</h2>
            <button className="secondary" onClick={() => refresh(secret)}>Refresh</button>
          </div>
          {keys.length === 0 ? (
            <p className="muted">No keys yet.</p>
          ) : (
            <ul className="key-list">
              {keys.map((k) => (
                <li className="key-row" key={k.code}>
                  <div className="key-main">
                    <span className="key-code">{k.code}</span>
                    <span className="key-meta">
                      {k.used ? "Used" : k.expired ? "Expired" : `${Math.floor(k.expires_in_seconds / 60)}m ${k.expires_in_seconds % 60}s left`}
                    </span>
                  </div>
                  <div className="key-actions">
                    <button className="secondary" onClick={() => copy(k.code)}>
                      {copied === k.code ? "Copied ✓" : "Copy"}
                    </button>
                    <button className="secondary" onClick={() => revoke(k.code)}>Revoke</button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </>
  );
}

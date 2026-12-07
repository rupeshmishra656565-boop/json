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
      setError(e instanceof Error ? e.message : "Wrong admin secret.");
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

  function copy(code: string) {
    navigator.clipboard?.writeText(code).catch(() => {});
    setCopied(code);
    setTimeout(() => setCopied(null), 1500);
  }

  return (
    <>
      <div className="card hero">
        <div className="hydra-banner">✦ by Hydra Crypto — Admin</div>
        <h1>Access keys</h1>
        <p className="lead">
          Generate keys for users. Each key works once and expires after
          5 minutes. You can generate as many keys as you want.
        </p>
        <label htmlFor="admin-secret">Admin secret</label>
        <input
          id="admin-secret"
          type="password"
          value={secret}
          onChange={(e) => setSecret(e.target.value)}
          placeholder="ADMIN_SECRET from Render"
          autoComplete="off"
        />
        {!unlocked ? (
          <button className="button button-block" onClick={() => refresh(secret)} disabled={!secret}>
            Unlock admin
          </button>
        ) : (
          <button className="button button-block" onClick={generate} disabled={busy}>
            {busy ? "Generating…" : "＋ Generate new key (5 min)"}
          </button>
        )}
        {error && <p className="alert alert-error" role="alert">{error}</p>}
        <p className="muted">
          Set ADMIN_SECRET in Render &gt; Environment first. Keys are stored
          in memory — if Render sleeps or restarts, old keys are gone and
          you must generate new ones.
        </p>
      </div>

      {unlocked && (
        <div className="card card-tight">
          <h2>Active keys ({keys.length})</h2>
          {keys.length === 0 ? (
            <p className="muted">No keys yet. Generate one above.</p>
          ) : (
            <ul className="steps">
              {keys.map((k) => (
                <li className="step" key={k.code}>
                  <div className="step-body">
                    <span className="step-label" style={{ fontFamily: "monospace" }}>{k.code}</span>
                    <span className="step-hint">
                      {k.used ? "Used" : k.expired ? "Expired" : `Expires in ${Math.floor(k.expires_in_seconds / 60)}m ${k.expires_in_seconds % 60}s`}
                    </span>
                  </div>
                  <button className="secondary" onClick={() => copy(k.code)}>
                    {copied === k.code ? "Copied ✓" : "Copy"}
                  </button>
                  <button className="secondary" onClick={() => revoke(k.code)}>Revoke</button>
                </li>
              ))}
            </ul>
          )}
          <button className="secondary" onClick={() => refresh(secret)}>Refresh list</button>
        </div>
      )}
    </>
  );
}

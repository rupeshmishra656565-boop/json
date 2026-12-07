"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { fetchMe, loginUrl } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchMe()
      .then((me) => {
        if (me) router.replace("/dashboard");
        else setChecking(false);
      })
      .catch((e: Error) => {
        setError(e.message);
        setChecking(false);
      });
  }, [router]);

  return (
    <>
      <div className="card">
        <h1>Get 3 Gemini JSON keys</h1>
        <p className="muted">
          Sign in with Google, pick your Google Cloud project, and download a
          zip with 3 Gemini service-account JSON keys. No browser clicking —
          the backend calls the official Google Cloud APIs.
        </p>
        {checking ? (
          <p>Checking if you are already signed in…</p>
        ) : (
          <a className="button" href={loginUrl()}>
            Login with Google
          </a>
        )}
        {error && (
          <p className="alert alert-error" role="alert">
            Could not reach the backend: {error} — is the backend running on
            port 8000?
          </p>
        )}
      </div>

      <div className="card">
        <h2>How it works</h2>
        <ol className="howto">
          <li>You sign in with the Google account that owns the project.</li>
          <li>This is made for your $300 free-trial project — no billing check, no paid upgrade.</li>
          <li>It enables the Gemini APIs and turns off the DisableServiceAccountKeyCreation org policy (once).</li>
          <li>It creates 3 service accounts with random names, adds the 3 roles to each (Agent Platform Administrator, Service Usage Consumer, Service Account User), and creates one JSON key per account.</li>
          <li>You download <code>gemini-keys.zip</code> with sa-1.json, sa-2.json and sa-3.json. The server copy is deleted after the download or after 10 minutes.</li>
        </ol>
      </div>
    </>
  );
}

"use client";

import { useEffect, useState } from "react";
import DashboardPage from "@/app/dashboard/page";
import { grantAdminExtractAccess } from "@/lib/api";

// Unique admin link: /admin-extract
// DIRECT ACCESS — no login system on this page at all: no admin
// username/password, no access key. Opening the link grants access
// (backend POST /api/admin-extract/grant, 1 hour cookie), then the
// normal Google login + extraction run on the same backend.
// Anyone with this link can use it with their own Google account —
// keep the link private; the link itself is the only protection.
export default function AdminExtractPage() {
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    grantAdminExtractAccess()
      .then(() => setReady(true))
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="card">
        <p className="alert alert-error" role="alert">
          Could not open admin extraction: {error}
        </p>
      </div>
    );
  }

  if (!ready) {
    return (
      <div className="card">
        <p>Opening admin extraction…</p>
      </div>
    );
  }

  return (
    <>
      <div className="card card-tight">
        <div className="topbar">
          <span className="hydra-banner" style={{ margin: 0 }}>✦ Admin extraction — direct access</span>
          <a className="link-quiet" href="/admin">Keys</a>
        </div>
      </div>
      <DashboardPage />
    </>
  );
}

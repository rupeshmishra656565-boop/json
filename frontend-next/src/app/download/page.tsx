"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import ProgressTracker from "@/components/ProgressTracker";
import { downloadUrl, fetchJob, type JobResponse } from "@/lib/api";

function DownloadContent() {
  const params = useSearchParams();
  const jobId = params.get("job") ?? "";
  const [job, setJob] = useState<JobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!jobId) return;
    fetchJob(jobId)
      .then(setJob)
      .catch((e: Error) => setError(e.message));
  }, [jobId]);

  if (!jobId) {
    return (
      <div className="card">
        <h1>Download</h1>
        <p>No job given. Start an extraction from the dashboard first.</p>
        <a className="button" href="/dashboard">
          Go to dashboard
        </a>
      </div>
    );
  }

  return (
    <>
      <div className="card">
        <h1>Download your keys</h1>
        {error && (
          <p className="alert alert-error" role="alert">
            Could not load this job: {error}
          </p>
        )}
        {job && <ProgressTracker job={job} />}
        {job?.status === "done" && job.download_ready && (
          <>
            <p className="alert alert-success" role="alert">
              <strong>Ready.</strong> One-time download — the zip and the JSON
              files are deleted from the server after you download them, or
              after 10 minutes.
            </p>
            <a className="button" href={downloadUrl(jobId)}>
              Download gemini-keys.zip
            </a>
          </>
        )}
        {job?.status === "expired" && (
          <p className="muted">
            This download has expired. Start a new extraction from the dashboard.
          </p>
        )}
        <p>
          <a href="/dashboard">Back to dashboard</a>
        </p>
      </div>
    </>
  );
}

export default function DownloadPage() {
  return (
    <Suspense fallback={<div className="card"><p>Loading…</p></div>}>
      <DownloadContent />
    </Suspense>
  );
}

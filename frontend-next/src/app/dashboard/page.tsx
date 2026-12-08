"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import ProgressTracker from "@/components/ProgressTracker";
import {
  createProject,
  downloadUrl,
  fetchJob,
  fetchMe,
  logoutUrl,
  startJob,
  type JobResponse,
  type MeResponse,
} from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [projectId, setProjectId] = useState("");
  const [newProjectName, setNewProjectName] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [createSuccess, setCreateSuccess] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const [job, setJob] = useState<JobResponse | null>(null);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    fetchMe()
      .then((data) => {
        if (!data) {
          router.replace("/");
          return;
        }
        setMe(data);
        if (data.projects.length > 0) setProjectId(data.projects[0].projectId);
        setLoading(false);
      })
      .catch((e: Error) => {
        setLoadError(e.message);
        setLoading(false);
      });
  }, [router]);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }, []);

  useEffect(() => stopPolling, [stopPolling]);

  const poll = useCallback(
    async (id: string) => {
      try {
        const status = await fetchJob(id);
        setJob(status);
        if (status.status !== "running") stopPolling();
      } catch (e) {
        // Keep polling through transient errors; the next tick retries.
        console.error("Job poll failed:", e);
      }
    },
    [stopPolling]
  );

  async function onCreateProject() {
    setCreating(true);
    setCreateError(null);
    setCreateSuccess(null);
    try {
      const created = await createProject(newProjectName.trim());
      setMe((prev) =>
        prev ? { ...prev, projects: [...prev.projects, { projectId: created.projectId, name: created.name }] } : prev
      );
      setProjectId(created.projectId);
      setNewProjectName("");
      setCreateSuccess(`Created ${created.projectId}${created.billing_linked ? "" : " — link billing in Google Cloud Console if extraction asks for it"}`);
    } catch (e) {
      setCreateError(e instanceof Error ? e.message : "Could not create project.");
    } finally {
      setCreating(false);
    }
  }

  async function onStart() {
    if (!projectId) return;
    setStarting(true);
    setStartError(null);
    setJob(null);
    setJobId(null);
    try {
      const id = await startJob(projectId);
      setJobId(id);
      setJob({ status: "running", progress: ["Job started."], error: null, download_ready: false });
      pollRef.current = setInterval(() => poll(id), 2000);
      await poll(id);
    } catch (e) {
      setStartError(e instanceof Error ? e.message : "Could not start extraction.");
    } finally {
      setStarting(false);
    }
  }

  if (loading) {
    return (
      <div className="card">
        <p>Loading your account…</p>
      </div>
    );
  }

  if (loadError) {
    return (
      <div className="card">
        <p className="alert alert-error" role="alert">
          Could not load your account: {loadError} — is the backend running?
        </p>
        <a className="button secondary" href="/">
          Back to login
        </a>
      </div>
    );
  }

  const running = job?.status === "running";
  const done = job?.status === "done" && job.download_ready && jobId;
  const initial = (me?.email || "?").trim().charAt(0).toUpperCase();

  return (
    <>
      <div className="card">
        <div className="topbar">
          <div className="user-chip">
            <span className="avatar" aria-hidden="true">{initial}</span>
            <span className="who">
              <strong>{me?.email}</strong>
              <span>Signed in · {(me?.projects ?? []).length} project{(me?.projects ?? []).length === 1 ? "" : "s"} found</span>
            </span>
          </div>
          <a className="link-quiet" href={logoutUrl()}>Sign out</a>
        </div>

        <label htmlFor="project">Google Cloud project</label>
        <select
          id="project"
          value={projectId}
          onChange={(e) => setProjectId(e.target.value)}
          disabled={running}
        >
          {(me?.projects ?? []).map((p) => (
            <option key={p.projectId} value={p.projectId}>
              {p.name} ({p.projectId})
            </option>
          ))}
          {me?.projects.length === 0 && (
            <option value="">No projects found — create one in Google Cloud first</option>
          )}
        </select>

        <button className="button-block" onClick={onStart} disabled={!projectId || running || starting}>
          {running ? "Extraction running…" : starting ? "Starting…" : "Start extraction →"}
        </button>
        <div className="divider"><span>or create a new project</span></div>
        <label htmlFor="new-project">New project name</label>
        <input
          id="new-project"
          value={newProjectName}
          onChange={(e) => setNewProjectName(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") onCreateProject(); }}
          placeholder="My Gemini project"
          autoComplete="off"
          disabled={creating || running}
        />
        <button className="button secondary button-block" onClick={onCreateProject} disabled={creating || running}>
          {creating ? "Creating project…" : "＋ Create new project"}
        </button>
        {createSuccess && <p className="alert alert-success" role="alert">{createSuccess}</p>}
        {createError && <p className="alert alert-error" role="alert">{createError}</p>}
        <a
          className="button secondary"
          href={`https://console.cloud.google.com/welcome?project=${encodeURIComponent(projectId)}`}
          target="_blank"
          rel="noopener noreferrer"
          style={{ display: projectId ? undefined : "none" }}
        >
          Upgrade account ↗
        </a>
        {startError && (
          <p className="alert alert-error" role="alert">
            {startError}
          </p>
        )}
      </div>

      {job && (
        <div className="card">
          <h2>Progress</h2>
          <ProgressTracker job={job} />
        </div>
      )}

      {done && (
        <div className="card">
          <p className="alert alert-success" role="alert">
            <strong>Done.</strong> Your zip with sa-1.json, sa-2.json and
            sa-3.json is ready. This is a one-time download — the files are
            deleted from the server after you download them.
          </p>
          <a className="button" href={downloadUrl(jobId)}>
            Download gemini-keys.zip
          </a>
          <a className="button secondary" href={`/download?job=${jobId}`}>
            Open download page
          </a>
        </div>
      )}
    </>
  );
}

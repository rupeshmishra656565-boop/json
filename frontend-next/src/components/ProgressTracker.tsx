import { useMemo } from "react";
import type { JobResponse, JobStatusValue } from "@/lib/api";

interface StepDef {
  id: string;
  label: string;
  hint: string;
  /** Lower-case fragments that mark this step in the progress log. */
  match: string[];
}

const STEPS: StepDef[] = [
  { id: "enable", label: "Enable Gemini API", hint: "aiplatform + generativelanguage", match: ["enabling gemini", "enabled:"] },
  { id: "org", label: "Org policy", hint: "DisableServiceAccountKeyCreation → Off", match: ["org policy", "organisation on this project"] },
  { id: "sa1", label: "Service account 1", hint: "Create + 3 roles + JSON key", match: ["service account 1", "key 1"] },
  { id: "sa2", label: "Service account 2", hint: "Create + 3 roles + JSON key", match: ["service account 2", "key 2"] },
  { id: "sa3", label: "Service account 3", hint: "Create + 3 roles + JSON key", match: ["service account 3", "key 3"] },
  { id: "zip", label: "Zip the 3 JSON files", hint: "gemini-keys.zip", match: ["zipping", "done — your zip"] },
];

type StepState = "done" | "active" | "pending";

function deriveStates(job: JobResponse | null): StepState[] {
  if (!job) return STEPS.map(() => "pending");
  const log = job.progress.map((p) => p.toLowerCase());
  const firstSeen = STEPS.map((s) =>
    log.findIndex((line) => s.match.some((m) => line.includes(m)))
  );
  const started = firstSeen.filter((i) => i >= 0);
  const latestStarted = started.length ? Math.max(...started) : -1;
  return STEPS.map((_, i) => {
    if (job.status === "done") return "done";
    if (firstSeen[i] < 0) return "pending";
    if (firstSeen[i] < latestStarted) return "done";
    return "active";
  });
}

export default function ProgressTracker({ job }: { job: JobResponse | null }) {
  const states = useMemo(() => deriveStates(job), [job]);
  const status: JobStatusValue | null = job?.status ?? null;
  const doneCount = states.filter((s) => s === "done").length;
  const pct = Math.round((doneCount / STEPS.length) * 100);

  return (
    <div>
      <div className="progress-bar" aria-hidden="true">
        <div className="progress-fill" style={{ width: `${pct}%` }} />
      </div>
      <div className="progress-meta">
        <span>{status === "done" ? "All done" : status === "failed" ? "Failed" : `${doneCount} of ${STEPS.length} steps done`}</span>
        <span>{pct}%</span>
      </div>

      <ol className="steps">
        {STEPS.map((step, i) => {
          const state = states[i];
          return (
            <li key={step.id} className={`step step-${state}`}>
              <span className="step-dot" aria-hidden="true">
                {state === "done" ? "✓" : state === "active" ? <span className="spinner" /> : i + 1}
              </span>
              <span className="step-body">
                <span className="step-label">{step.label}</span>
                <span className="step-hint">{step.hint}</span>
              </span>
              <span className="step-state">
                {state === "done" ? "Done" : state === "active" ? "Running…" : "Waiting"}
              </span>
            </li>
          );
        })}
      </ol>

      {job && job.progress.length > 0 && (
        <details className="log" open={status === "running"}>
          <summary>Live log ({job.progress.length} lines)</summary>
          <pre>{job.progress.join("\n")}</pre>
        </details>
      )}

      {status === "failed" && (
        <p className="alert alert-error" role="alert">
          <strong>Extraction failed.</strong> {job?.error || "Unknown error."} Fix the
          cause and run it again — nothing was downloaded.
        </p>
      )}
      {status === "expired" && (
        <p className="alert alert-error" role="alert">
          <strong>Download expired.</strong> The zip was deleted from the server
          (10 minutes, or after the one-time download). Start a new extraction.
        </p>
      )}
    </div>
  );
}

export const metadata = {
  title: "Privacy Policy — JSON Extractor",
  description: "How JSON Extractor handles your Google account, projects and service-account keys.",
};

export default function PrivacyPage() {
  return (
    <div className="card">
      <span className="eyebrow">Privacy Policy</span>
      <h1>Privacy Policy</h1>
      <p className="muted">Last updated: 8 December 2026</p>

      <h2>What this app does</h2>
      <p>
        JSON Extractor signs you in with Google, lists your Google Cloud
        projects, and — only when you click Start extraction — creates 3
        service accounts in the project you pick, adds 3 roles to each, creates
        one JSON key per account, and gives you a zip with those 3 JSON files.
      </p>

      <h2>What we collect and use</h2>
      <p>
        When you sign in, Google shares your email address and an access token
        with this app. We use the email to show who is signed in, and the token
        only to call the official Google Cloud APIs for the project you pick:
        enabling the Gemini APIs, fixing the DisableServiceAccountKeyCreation
        org policy, and creating the service accounts, roles and keys.
      </p>
      <p>
        We do not sell, share or advertise with your data. We do not store
        your Google password. Your access token is kept only in your login
        session on our server, for up to 1 hour, and is never written to a
        file or a log.
      </p>

      <h2>Service-account keys</h2>
      <p>
        The 3 JSON keys are created only in your own Google Cloud project.
        The zip and the JSON files are deleted from our server after you
        download them, or after 10 minutes. Keep the downloaded zip safe —
        anyone with a key can use your project&apos;s credit.
      </p>

      <h2>What we do not collect</h2>
      <p>
        We do not collect your files, your billing information, or any data
        from your Google Cloud projects other than the project list and the
        service accounts and keys created by your own extraction run.
      </p>

      <h2>Contact</h2>
      <p>
        Questions about this policy:{" "}
        <a href="mailto:rupeshmishra656565@gmail.com">rupeshmishra656565@gmail.com</a>
      </p>
      <p>
        <a href="/">← Back to JSON Extractor</a>
      </p>
    </div>
  );
}

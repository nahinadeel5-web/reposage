"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { reposageApi } from "@/lib/reposage-api";
import ThemeToggle from "@/components/ThemeToggle";

const productFeatures = [
  {
    index: "01",
    icon: "⌕",
    title: "Find the code that matters",
    description:
      "Search by intent, not filenames. Trace the implementation across your repository and open the exact source file.",
    detail: "SEMANTIC CODE SEARCH",
  },
  {
    index: "02",
    icon: "⌘",
    title: "See how the system fits together",
    description:
      "Explore repository structure, detected languages, indexed code and the relationships that help explain a project.",
    detail: "REPOSITORY INTELLIGENCE",
  },
  {
    index: "03",
    icon: "✳",
    title: "Ask questions. Get evidence.",
    description:
      "Understand unfamiliar code with AI answers grounded in retrieved source files and clickable line references.",
    detail: "CODE-AWARE AI",
  },
];

export default function Home() {
  const router = useRouter();
  const [repositoryUrl, setRepositoryUrl] = useState("");
  const [message, setMessage] = useState("");
  const [isImporting, setIsImporting] = useState(false);

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isImporting) return;
    const url = repositoryUrl.trim();
    let parsedUrl: URL;

    try {
      parsedUrl = new URL(url);
    } catch {
      setMessage("Enter a valid public GitHub repository URL.");
      return;
    }

    const parts = parsedUrl.pathname.split("/").filter(Boolean);
    if (
      parsedUrl.protocol !== "https:" ||
      parsedUrl.hostname !== "github.com" ||
      parsedUrl.search ||
      parsedUrl.hash ||
      parts.length !== 2 ||
      !/^[A-Za-z0-9_.-]+$/.test(parts[0]) ||
      !/^[A-Za-z0-9_.-]+$/.test(parts[1].replace(/\.git$/i, "")) ||
      parts[0] === "." ||
      parts[1].replace(/\.git$/i, "") === "."
    ) {
      setMessage("Enter a valid public GitHub repository URL.");
      return;
    }

    setIsImporting(true);
    setMessage("Connecting to GitHub and indexing your repository...");
    try {
      const result = await reposageApi.importRepository(url);
      if (!result.repository_id) throw new Error("The import completed without a repository ID.");
      setMessage("Repository ready. Opening your workspace...");
      router.push(`/workspace/?repositoryId=${encodeURIComponent(result.repository_id)}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Repository import failed. Please try again.");
      setIsImporting(false);
    }
  }

  return (
    <main className="cr-site">
      <nav className="cr-nav">
        <a href="#" className="cr-brand" aria-label="RepoSage home">
          <span className="cr-brand-mark">R</span>
          <span>RepoSage<span className="cr-brand-period">.</span></span>
        </a>
        <div className="cr-nav-links">
          <a href="#platform">Platform</a>
          <a href="#workflow">How it works</a>
          <a href="#capabilities">Capabilities</a>
        </div>
        <div className="cr-nav-actions">
          <ThemeToggle />
          <a href="/workspace/" className="cr-login-link">Open workspace</a>
          <a href="#connect" className="cr-nav-cta">Analyze a repository <span>↗</span></a>
        </div>
      </nav>

      <section className="cr-hero" id="platform">
        <div className="cr-hero-copy">
          <div className="cr-kicker"><span className="cr-kicker-dot" /> AI-POWERED CODEBASE INTELLIGENCE</div>
          <h1>Know your codebase.<br /><span>Not just your code.</span></h1>
          <p className="cr-hero-lede">
            RepoSage helps you understand unfamiliar projects, find the right implementation, and get clear answers grounded in your actual source code.
          </p>
          <form className="cr-import-card" id="connect" onSubmit={handleAnalyze}>
            <label htmlFor="repository-url">START WITH A GITHUB REPOSITORY</label>
            <div className="cr-import-row">
              <div className="cr-url-field">
                <span className="cr-github-mark">GH</span>
                <input
                  id="repository-url"
                  type="url"
                  value={repositoryUrl}
                  onChange={(event) => { setRepositoryUrl(event.target.value); setMessage(""); }}
                  placeholder="https://github.com/owner/repository"
                  aria-label="GitHub repository URL"
                  disabled={isImporting}
                  required
                />
              </div>
              <button type="submit" disabled={isImporting}>
                {isImporting ? "Importing…" : "Analyze repository"} <span>↗</span>
              </button>
            </div>
            {message && <p className="cr-form-message" role="status" aria-live="polite">{message}</p>}
            <div className="cr-form-foot"><span>↗ Public GitHub repositories</span><span>·</span><span>No installation required</span></div>
          </form>
        </div>

        <div className="cr-product-stage" aria-label="RepoSage product preview">
          <div className="cr-stage-glow" />
          <div className="cr-stage-topline"><span>REPOSAGE WORKSPACE</span><span className="cr-live-label"><i /> LIVE PRODUCT PREVIEW</span></div>
          <div className="cr-product-window">
            <div className="cr-window-bar">
              <div className="cr-window-dots"><i /><i /><i /></div>
              <div className="cr-window-path">reposage <span>/</span> workspace <span>/</span> assistant</div>
              <span className="cr-window-menu">•••</span>
            </div>
            <div className="cr-app-shell">
              <aside className="cr-app-sidebar">
                <div className="cr-app-workspace"><span className="cr-app-glyph">R</span><span>WORKSPACE</span></div>
                <div className="cr-app-repo-label">CURRENT REPOSITORY</div>
                <div className="cr-app-repo"><span>◈</span> sample-project <b>⌄</b></div>
                <div className="cr-app-nav-label">YOUR TOOLKIT</div>
                <div className="cr-app-nav active"><span>✳</span> AI workspace</div>
                <div className="cr-app-nav"><span>◫</span> Overview</div>
                <div className="cr-app-nav"><span>⌘</span> File explorer</div>
                <div className="cr-app-nav"><span>⌁</span> Architecture</div>
                <div className="cr-app-nav"><span>⌕</span> Code search</div>
                <div className="cr-app-sidebar-bottom"><span className="cr-online-dot" /> Repository indexed</div>
              </aside>
              <section className="cr-app-chat">
                <div className="cr-chat-top">
                  <div><span className="cr-ai-orb">✳</span><div><strong>RepoSage AI</strong><small>Repository context active</small></div></div>
                  <span className="cr-context-chip">sample-project</span>
                </div>
                <div className="cr-chat-body">
                  <div className="cr-chat-welcome">Good afternoon. <span>What are we exploring?</span></div>
                  <p className="cr-chat-hint">Ask questions about the architecture, implementation, or any file in your repository.</p>
                  <div className="cr-user-bubble">Where is authentication handled in this project?</div>
                  <div className="cr-ai-answer">
                    <div className="cr-answer-label"><span className="cr-ai-mini">✳</span> REPOSAGE AI <span className="cr-answer-status">ANSWER WITH EVIDENCE</span></div>
                    <p>Authentication is handled by the API middleware. The request flow validates the session before protected routes are reached.</p>
                    <div className="cr-source-card"><span className="cr-source-icon">⌘</span><span><b>src / middleware / auth.ts</b><small>Lines 18–46 · Source reference</small></span><span className="cr-source-arrow">↗</span></div>
                    <div className="cr-source-card"><span className="cr-source-icon">⌘</span><span><b>src / routes / session.ts</b><small>Lines 7–29 · Source reference</small></span><span className="cr-source-arrow">↗</span></div>
                  </div>
                </div>
                <div className="cr-chat-composer"><span>Ask anything about this codebase…</span><b>↑</b></div>
              </section>
            </div>
          </div>
          <div className="cr-stage-caption"><span>01 / CODEBASE-AWARE AI</span><span>Explore · Understand · Build with confidence</span></div>
        </div>
      </section>

      <section className="cr-proof-strip">
        <span>ONE PLACE TO UNDERSTAND YOUR SOFTWARE</span>
        <div><i>✳</i> Ask your codebase</div><div><i>⌕</i> Search by intent</div><div><i>⌘</i> Follow source references</div>
      </section>

      <section className="cr-capabilities" id="capabilities">
        <div className="cr-section-intro">
          <div><div className="cr-kicker"><span className="cr-kicker-dot" /> THE REPOSAGE TOOLKIT</div><h2>From first file<br /><span>to full context.</span></h2></div>
          <p>Everything you need to get oriented in a codebase and understand how the pieces fit together—without digging through every file by hand.</p>
        </div>
        <div className="cr-feature-grid">
          {productFeatures.map((feature) => (
            <article className="cr-feature-card" key={feature.index}>
              <div className="cr-feature-top"><span className="cr-feature-icon">{feature.icon}</span><span>{feature.index}</span></div>
              <div className="cr-feature-detail">{feature.detail}</div>
              <h3>{feature.title}</h3>
              <p>{feature.description}</p>
              <span className="cr-feature-arrow">↗</span>
            </article>
          ))}
        </div>
      </section>

      <section className="cr-workflow" id="workflow">
        <div className="cr-workflow-heading"><div className="cr-kicker"><span className="cr-kicker-dot" /> A SIMPLE WORKFLOW</div><h2>Get from unfamiliar<br /><span>to confident.</span></h2></div>
        <div className="cr-steps">
          <article><span>01</span><div className="cr-step-icon">GH</div><h3>Connect a repository</h3><p>Paste a public GitHub URL. RepoSage imports the project and prepares its source for exploration.</p></article>
          <article><span>02</span><div className="cr-step-icon">⌕</div><h3>Build understanding</h3><p>Explore the file tree, review detected languages, and search for concepts across the codebase.</p></article>
          <article><span>03</span><div className="cr-step-icon">✳</div><h3>Ask with context</h3><p>Chat with the repository and follow the source references behind each answer.</p></article>
        </div>
      </section>

      <section className="cr-final-cta">
        <div className="cr-kicker"><span className="cr-kicker-dot" /> YOUR NEXT REPOSITORY STARTS HERE</div>
        <h2>Make the codebase<br /><span>make sense.</span></h2>
        <p>Bring a repository. Ask better questions. Understand what you're working with.</p>
        <a href="#connect">Analyze your repository <span>↗</span></a>
      </section>

      <footer className="cr-footer">
        <a href="#" className="cr-brand"><span className="cr-brand-mark">R</span><span>RepoSage<span className="cr-brand-period">.</span></span></a>
        <span>Codebase intelligence for people who build.</span>
        <span>© 2026 RepoSage</span>
      </footer>
    </main>
  );
}

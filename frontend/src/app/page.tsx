
"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { reposageApi } from "@/lib/reposage-api";
import ThemeToggle from "@/components/ThemeToggle";

const features = [
  {
    number: "01",
    icon: "⌕",
    title: "Semantic code search",
    description:
      "Search your repository by intent. Find functions, implementation details and logic without knowing exactly where they live.",
    tag: "DISCOVER",
  },
  {
    number: "02",
    icon: "⌘",
    title: "Architecture intelligence",
    description:
      "Explore how modules, services, components and dependencies fit together across your application.",
    tag: "UNDERSTAND",
  },
  {
    number: "03",
    icon: "</>",
    title: "Evidence-based answers",
    description:
      "Ask questions about your codebase and get explanations grounded in retrieved source files and line references.",
    tag: "INVESTIGATE",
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

    const validPath = parsedUrl.pathname
      .split("/")
      .filter(Boolean);

    if (
      parsedUrl.protocol !== "https:" ||
      parsedUrl.hostname !== "github.com" ||
      parsedUrl.search ||
      parsedUrl.hash ||
      validPath.length !== 2 ||
      !/^[A-Za-z0-9_.-]+$/.test(validPath[0]) ||
      !/^[A-Za-z0-9_.-]+$/.test(validPath[1].replace(/\.git$/i, "")) ||
      validPath[0] === "." ||
      validPath[1].replace(/\.git$/i, "") === "."
    ) {
      setMessage("Enter a valid public GitHub repository URL.");
      return;
    }

    setIsImporting(true);
    setMessage("Connecting to GitHub and importing your repository...");

    try {
      const result = await reposageApi.importRepository(url);

      if (!result.repository_id) {
        throw new Error("The import completed without a repository ID.");
      }

      setMessage("Import successful! Opening your workspace...");

      router.push(
        `/workspace/?repositoryId=${encodeURIComponent(result.repository_id)}`
      );
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Repository import failed. Please try again."
      );

      setIsImporting(false);
    }
  }

  return (
    <main className="site-shell">
      <nav className="navbar">
        <a href="#" className="brand" aria-label="RepoSage home">
          <span className="brand-lockup"><span className="brand-glyph">RS</span><span className="brand-wordmark">RepoSage<span>.</span><small>CODE INTELLIGENCE</small></span></span>
        </a>

        <div className="nav-links">
          <a href="#capabilities">Capabilities</a>
          <a href="#workflow">How it works</a>
          <a href="#about">About</a>
        </div>

        <div className="nav-actions"><ThemeToggle />
        <a href="/workspace/" className="nav-cta">
          Open workspace <span>↗</span>
        </a></div>
      </nav>

      <section className="hero" id="analyze">
        <div className="hero-copy">
          <div className="eyebrow">
            <span className="eyebrow-line" />
            CODEBASE INTELLIGENCE / 01
          </div>

          <h1>
            Get to know
            <br />
            your code
            <br />
            <span>inside out.</span>
          </h1>

          <p className="hero-description">
            Understand unfamiliar repositories, trace application logic
            and explore architecture. Ask better questions about the code
            you actually have.
          </p>

          <form className="repository-form" onSubmit={handleAnalyze}>
            <label htmlFor="repository-url">START WITH A REPOSITORY</label>

            <div className="repository-input-row">
              <div className="input-wrapper">
                <span className="input-prefix">GH</span>

                <input
                  id="repository-url"
                  type="url"
                  value={repositoryUrl}
                  onChange={(event) => {
                    setRepositoryUrl(event.target.value);
                    setMessage("");
                  }}
                  placeholder="github.com/owner/repository"
                  aria-label="GitHub repository URL"
                  disabled={isImporting}
                  required
                />
              </div>

              <button
                type="submit"
                className="analyze-button"
                disabled={isImporting}
                aria-busy={isImporting}
              >
                {isImporting ? "Importing..." : "Analyze"}
                <span>{isImporting ? "…" : "↗"}</span>
              </button>
            </div>

            {message && (
              <p className="form-message" role="status" aria-live="polite">
                {message}
              </p>
            )}
          </form>

          <div className="hero-meta">
            <span><i /> Public repositories</span>
            <span><i /> No installation required</span>
          </div>
        </div>

        <div className="hero-visual">
          <div className="visual-caption">
            <span>01 — REPOSITORY OVERVIEW</span>
            <span className="caption-live"><i /> PRODUCT PREVIEW</span>
          </div>

          <div className="workspace-window">
            <div className="workspace-topbar">
              <div className="window-dots">
                <i />
                <i />
                <i />
              </div>
              <div className="window-title">
                <span>reposage</span> / workspace
              </div>
              <div className="window-actions">•••</div>
            </div>

            <div className="workspace-content">
              <aside className="workspace-sidebar">
                <div className="sidebar-brand">
                  <span className="mini-mark">R</span>
                  <span>WORKSPACE</span>
                </div>

                <div className="sidebar-section-label">PROJECT</div>
                <div className="sidebar-project">
                  <span className="project-icon">◈</span>
                  <span>sample-project</span>
                  <span className="project-chevron">⌄</span>
                </div>

                <div className="sidebar-menu">
                  <div className="sidebar-menu-item active">
                    <span>▦</span> Overview
                  </div>
                  <div className="sidebar-menu-item">
                    <span>⌘</span> Architecture
                  </div>
                  <div className="sidebar-menu-item">
                    <span>⌕</span> Code search
                  </div>
                  <div className="sidebar-menu-item">
                    <span>◫</span> File explorer
                  </div>
                </div>

                <div className="sidebar-section-label source-label">
                  SOURCE TREE
                </div>
                <div className="source-tree">
                  <div>⌄ <span className="tree-folder">src</span></div>
                  <div className="tree-nested">⌄ <span>components</span></div>
                  <div className="tree-file">◈ <span>Header.tsx</span></div>
                  <div className="tree-file">◈ <span>Button.tsx</span></div>
                  <div>› <span className="tree-folder">api</span></div>
                  <div>› <span className="tree-folder">database</span></div>
                  <div className="tree-file">◈ <span>main.py</span></div>
                </div>

                <div className="sidebar-bottom">
                  <span className="avatar">RS</span>
                  <span>Repository session</span>
                </div>
              </aside>

              <div className="workspace-main">
                <div className="workspace-breadcrumb">
                  PROJECTS <span>/</span> SAMPLE-PROJECT
                </div>

                <div className="workspace-heading">
                  <div>
                    <div className="project-status">
                      <i /> ANALYSIS COMPLETE
                    </div>
                    <h2>Repository overview</h2>
                    <p>A high-level look at your codebase.</p>
                  </div>
                  <div className="branch-pill">⑂ main</div>
                </div>

                <div className="metric-grid">
                  <div className="metric-card">
                    <span className="metric-label">FILES INDEXED</span>
                    <strong>248</strong>
                    <small>Source files</small>
                  </div>
                  <div className="metric-card">
                    <span className="metric-label">LANGUAGES</span>
                    <strong>06</strong>
                    <small>Detected</small>
                  </div>
                  <div className="metric-card">
                    <span className="metric-label">CODE CHUNKS</span>
                    <strong>1,024</strong>
                    <small>Searchable sections</small>
                  </div>
                </div>

                <div className="workspace-panels">
                  <div className="panel language-panel">
                    <div className="panel-topline">
                      <span>LANGUAGE BREAKDOWN</span>
                      <span className="panel-menu">•••</span>
                    </div>
                    <div className="language-total">
                      <strong>06</strong>
                      <span>languages found</span>
                    </div>
                    <div className="language-stack">
                      <i className="lang-python" />
                      <i className="lang-typescript" />
                      <i className="lang-css" />
                      <i className="lang-other" />
                    </div>
                    <div className="language-list">
                      <span><i className="legend-python" /> Python <b>42%</b></span>
                      <span><i className="legend-typescript" /> TypeScript <b>31%</b></span>
                      <span><i className="legend-css" /> CSS <b>17%</b></span>
                    </div>
                  </div>

                  <div className="panel insight-panel">
                    <div className="panel-topline">
                      <span>CODEBASE INSIGHT</span>
                      <span className="insight-symbol">✳</span>
                    </div>
                    <div className="insight-title">
                      Understand the connections.
                    </div>
                    <p>
                      Explore how application components communicate
                      across the project.
                    </p>
                    <span className="text-link">Explore architecture ↗</span>
                  </div>
                </div>

                <div className="workspace-query">
                  <span className="query-icon">⌕</span>
                  <span>Ask anything about this repository...</span>
                  <kbd>↵</kbd>
                </div>
              </div>
            </div>
          </div>

          <div className="visual-footnote">
            <span>FIG 01.</span> A clearer view of your codebase.
          </div>
        </div>
      </section>

      <section className="product-demo-section" aria-label="RepoSage product preview">
        <div className="product-demo-heading">
          <div><span className="demo-kicker">INSIDE THE WORKSPACE</span><h2>Everything connected.<br /><span>Nothing buried.</span></h2></div>
          <p>Move naturally between your repository structure, real source code and an AI assistant that can explain what it finds.</p>
        </div>
        <div className="product-demo-window">
          <div className="demo-window-bar"><span className="demo-window-dots"><i/><i/><i/></span><span>reposage / taskboard / src</span><span className="demo-live"><i/> LIVE WORKSPACE</span></div>
          <div className="demo-workbench">
            <aside className="demo-file-pane"><div className="demo-pane-label">EXPLORER</div><strong>⌄ src</strong><span className="demo-tree-indent">⌄ components</span><span className="demo-tree-file">▤ Button.tsx</span><span className="demo-tree-file selected">▤ TaskBoard.tsx</span><span className="demo-tree-indent">› hooks</span><span>› public</span><span>▤ package.json</span></aside>
            <div className="demo-code-pane"><div className="demo-code-tab">◈ TaskBoard.tsx <span>TSX</span></div><div className="demo-code-lines"><p><b>01</b> <em>import</em> { "{ useState }" } <em>from</em> <i>'react'</i>;</p><p><b>02</b></p><p><b>03</b> <em>export default function</em> <strong>TaskBoard</strong>() {"{"}</p><p><b>04</b> &nbsp; <em>const</em> [tasks, setTasks] = useState([]);</p><p><b>05</b> &nbsp; <em>return</em> (</p><p><b>06</b> &nbsp;&nbsp; &lt;main className=<i>"task-board"</i>&gt;</p><p><b>07</b> &nbsp;&nbsp;&nbsp; ...</p><p><b>08</b> &nbsp; );</p><p><b>09</b> {"}"}</p></div></div>
            <aside className="demo-ai-pane"><div className="demo-ai-title"><span>RS</span><div><strong>RepoSage AI</strong><small>Repository-aware assistant</small></div></div><div className="demo-ai-question">How is task state managed?</div><p>Tasks are stored in component state and persisted locally. The board updates when task actions call the state setter.</p><div className="demo-ai-source">↗ TaskBoard.tsx · lines 4–8</div><div className="demo-ai-input">Ask about this codebase… <span>↗</span></div></aside>
          </div>
        </div>
      </section>

      <section className="capability-strip" id="workflow">
        <div className="strip-heading">ONE WORKSPACE</div>
        <div className="strip-item"><span>01</span> Explore source code</div>
        <div className="strip-item"><span>02</span> Understand architecture</div>
        <div className="strip-item"><span>03</span> Ask with evidence</div>
      </section>

      <section className="capabilities-section" id="capabilities">
        <div className="section-heading">
          <div>
            <div className="eyebrow">
              <span className="eyebrow-line" />
              BUILT FOR COMPLEX CODE
            </div>
            <h2>
              Less searching.
              <br />
              <span>More understanding.</span>
            </h2>
          </div>
          <p>
            A set of focused tools to help you move from reading
            individual files to understanding the whole system.
          </p>
        </div>

        <div className="feature-grid">
          {features.map((feature) => (
            <article className="feature-card" key={feature.number}>
              <div className="feature-card-top">
                <span className="feature-icon">{feature.icon}</span>
                <span className="feature-number">{feature.number}</span>
              </div>
              <div className="feature-tag">{feature.tag}</div>
              <h3>{feature.title}</h3>
              <p>{feature.description}</p>
              <span className="feature-corner">↗</span>
            </article>
          ))}
        </div>
      </section>

      <section className="closing-section" id="about">
        <div className="closing-index">REPOSAGE / CODE INTELLIGENCE</div>
        <h2>
          Your codebase has a story.
          <br />
          <span>Understand every layer.</span>
        </h2>
        <a href="#analyze" className="closing-button">
          Analyze a repository <span>↗</span>
        </a>
      </section>

      <footer className="footer">
        <a href="#" className="brand">
          <span className="brand-lockup"><span className="brand-glyph">RS</span><span className="brand-wordmark">RepoSage<span>.</span><small>CODE INTELLIGENCE</small></span></span>
        </a>
        <span className="footer-motto">Code deserves to be understood.</span>
        <span className="footer-copy">© 2026 RepoSage</span>
      </footer>
    </main>
  );
}

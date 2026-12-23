
"use client";

import { useEffect, useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import ThemeToggle from "@/components/ThemeToggle";
import {
  reposageApi,
  type RepositoryDashboard,
  type RepositoryFile,
  type RepositoryFileContent,
  type CodeSearchResult,
} from "@/lib/reposage-api";

type Section = "assistant" | "overview" | "files" | "architecture" | "search";

type FileNode = {
  name: string;
  path: string;
  type: "file" | "folder";
  children?: FileNode[];
};

type Citation = {
  file: string;
  lines: string;
};

type ChatMessage = {
  id: number;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  noEvidence?: boolean;
};

const navigation: {
  id: Section;
  label: string;
  icon: string;
}[] = [
  { id: "assistant", label: "AI workspace", icon: "✳" },
  { id: "overview", label: "Overview", icon: "◫" },
  { id: "files", label: "File explorer", icon: "⌘" },
  { id: "architecture", label: "Architecture", icon: "⌘" },
  { id: "search", label: "Code search", icon: "⌕" },
];

const suggestions = [
  "Explain how this project works",
  "Where are the API endpoints defined?",
  "How does the frontend communicate with the backend?",
  "Give me an overview of the architecture",
];

function getErrorMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : "Something went wrong. Please try again.";
}


function renderInlineMarkdown(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g).map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) return <strong key={index}>{part.slice(2,-2)}</strong>;
    if (part.startsWith("`") && part.endsWith("`")) return <code key={index}>{part.slice(1,-1)}</code>;
    if (part.startsWith("*") && part.endsWith("*")) return <em key={index}>{part.slice(1,-1)}</em>;
    return part;
  });
}

function AssistantMessage({ content }: { content: string }) {
  const lines = content.split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trim();
    if (!line) { i++; continue; }
    if (line.startsWith("```")) {
      const code: string[] = []; i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) code.push(lines[i++]);
      blocks.push(<pre className="assistant-code-block" key={blocks.length}><code>{code.join("\n")}</code></pre>);
      i++; continue;
    }
    const heading = line.match(/^(#{1,3})\s+(.+)$/);
    if (heading) {
      const Tag = heading[1].length === 1 ? "h3" : heading[1].length === 2 ? "h4" : "h5";
      blocks.push(<Tag className="assistant-response-heading" key={blocks.length}>{renderInlineMarkdown(heading[2])}</Tag>);
      i++; continue;
    }
    if (/^[-*•]\s+/.test(line) || /^\d+[.)]\s+/.test(line)) {
      const ordered = /^\d/.test(line); const items: string[] = [];
      const pattern = ordered ? /^\s*\d+[.)]\s+/ : /^\s*[-*•]\s+/;
      while (i < lines.length && pattern.test(lines[i])) items.push(lines[i++].replace(pattern, ""));
      const List = ordered ? "ol" : "ul";
      blocks.push(<List className="assistant-response-list" key={blocks.length}>{items.map((item,n)=><li key={n}>{renderInlineMarkdown(item)}</li>)}</List>);
      continue;
    }
    const paragraph: string[] = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,3})\s+/.test(lines[i].trim()) && !/^\s*[-*•]\s+/.test(lines[i]) && !/^\s*\d+[.)]\s+/.test(lines[i]) && !lines[i].trim().startsWith("```")) paragraph.push(lines[i++].trim());
    blocks.push(<p key={blocks.length}>{renderInlineMarkdown(paragraph.join(" "))}</p>);
  }
  return <div className="assistant-formatted-message">{blocks}</div>;
}

function getLanguageFromPath(path: string): string {
  const extension = path.split(".").pop()?.toLowerCase();

  const languages: Record<string, string> = {
    ts: "TypeScript",
    tsx: "TypeScript React",
    js: "JavaScript",
    jsx: "JavaScript React",
    py: "Python",
    css: "CSS",
    scss: "SCSS",
    html: "HTML",
    json: "JSON",
    md: "Markdown",
    mdx: "MDX",
    yml: "YAML",
    yaml: "YAML",
    sql: "SQL",
    sh: "Shell",
    bash: "Shell",
    toml: "TOML",
    java: "Java",
    go: "Go",
    rs: "Rust",
    cpp: "C++",
    c: "C",
    cs: "C#",
    php: "PHP",
    rb: "Ruby",
    vue: "Vue",
    svelte: "Svelte",
    xml: "XML",
    txt: "Text",
  };

  return languages[extension ?? ""] ?? "Unknown";
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function getMetadataString(
  metadata: Record<string, unknown> | undefined,
  key: string,
): string {
  const value = metadata?.[key];
  return typeof value === "string" ? value : "";
}

function getNumericStat(
  statistics: Record<string, number> | undefined,
  candidates: string[],
): number | null {
  if (!statistics) return null;

  for (const key of candidates) {
    const value = statistics[key];

    if (typeof value === "number" && Number.isFinite(value)) {
      return value;
    }
  }

  return null;
}

function getLanguageEntries(
  languages: Record<string, unknown> | undefined,
): { name: string; count: number }[] {
  if (!languages) return [];

  return Object.entries(languages)
    .map(([name, value]) => {
      if (typeof value === "number") {
        return { name, count: value };
      }

      if (value && typeof value === "object") {
        const item = value as Record<string, unknown>;
        const count =
          typeof item.count === "number"
            ? item.count
            : typeof item.files === "number"
              ? item.files
              : typeof item.percentage === "number"
                ? item.percentage
                : null;

        if (count !== null) return { name, count };
      }

      return null;
    })
    .filter(
      (item): item is { name: string; count: number } =>
        item !== null && item.count >= 0,
    )
    .sort((a, b) => b.count - a.count);
}

function buildFileTree(files: RepositoryFile[]): FileNode[] {
  const root: FileNode[] = [];

  for (const file of files) {
    const parts = file.path
      .replace(/\\/g, "/")
      .split("/")
      .filter(Boolean);

    let currentLevel = root;
    let currentPath = "";

    parts.forEach((part, index) => {
      currentPath = currentPath
        ? `${currentPath}/${part}`
        : part;

      const isFile = index === parts.length - 1;
      let existing = currentLevel.find(
        (node) => node.name === part,
      );

      if (!existing) {
        existing = {
          name: part,
          path: currentPath,
          type: isFile ? "file" : "folder",
          ...(isFile ? {} : { children: [] }),
        };

        currentLevel.push(existing);
      }

      if (!isFile) {
        existing.children ??= [];
        currentLevel = existing.children;
      }
    });
  }

  function sortNodes(nodes: FileNode[]) {
    nodes.sort((a, b) => {
      if (a.type !== b.type) {
        return a.type === "folder" ? -1 : 1;
      }

      return a.name.localeCompare(b.name);
    });

    nodes.forEach((node) => {
      if (node.children) sortNodes(node.children);
    });
  }

  sortNodes(root);
  return root;
}

function countDirectories(nodes: FileNode[]): number {
  let count = 0;

  for (const node of nodes) {
    if (node.type === "folder") {
      count += 1;
      count += countDirectories(node.children ?? []);
    }
  }

  return count;
}

function getInitialExpandedFolders(
  nodes: FileNode[],
): Set<string> {
  const expanded = new Set<string>();

  function visit(items: FileNode[]) {
    for (const item of items) {
      if (item.type === "folder") {
        expanded.add(item.path);
        visit(item.children ?? []);
      }
    }
  }

  visit(nodes);
  return expanded;
}

function FileTree({
  nodes,
  selectedFile,
  onSelect,
  expandedFolders,
  onToggle,
  depth = 0,
}: {
  nodes: FileNode[];
  selectedFile: string;
  onSelect: (path: string) => void;
  expandedFolders: Set<string>;
  onToggle: (path: string) => void;
  depth?: number;
}) {
  return (
    <div className="tree-level">
      {nodes.map((node) => {
        const isExpanded = expandedFolders.has(node.path);

        if (node.type === "folder") {
          return (
            <div key={node.path}>
              <button
                type="button"
                className="tree-item tree-folder"
                style={{ paddingLeft: `${12 + depth * 15}px` }}
                onClick={() => onToggle(node.path)}
              >
                <span className="tree-chevron">
                  {isExpanded ? "⌄" : "›"}
                </span>
                <span className="tree-icon">▰</span>
                <span>{node.name}</span>
              </button>

              {isExpanded && node.children && (
                <FileTree
                  nodes={node.children}
                  selectedFile={selectedFile}
                  onSelect={onSelect}
                  expandedFolders={expandedFolders}
                  onToggle={onToggle}
                  depth={depth + 1}
                />
              )}
            </div>
          );
        }

        return (
          <button
            type="button"
            key={node.path}
            className={`tree-item tree-file ${
              selectedFile === node.path ? "active" : ""
            }`}
            style={{ paddingLeft: `${30 + depth * 15}px` }}
            onClick={() => onSelect(node.path)}
          >
            <span className="tree-file-icon">
              {node.name.endsWith(".py")
                ? "◆"
                : /\.(tsx?|jsx?)$/i.test(node.name)
                  ? "◈"
                  : node.name.endsWith(".md")
                    ? "▤"
                    : "◻"}
            </span>
            <span>{node.name}</span>
          </button>
        );
      })}
    </div>
  );
}

export default function WorkspacePage() {
  const [activeSection, setActiveSection] =
    useState<Section>("assistant");
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);

  const [repositoryId, setRepositoryId] = useState("");
  const [repository, setRepository] =
    useState<RepositoryDashboard | null>(null);

  const [files, setFiles] = useState<RepositoryFile[]>([]);
  const [fileTree, setFileTree] = useState<FileNode[]>([]);
  const [selectedFile, setSelectedFile] = useState("");
  const [selectedContent, setSelectedContent] =
    useState<RepositoryFileContent | null>(null);

  const [expandedFolders, setExpandedFolders] =
    useState<Set<string>>(new Set());

  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [fileError, setFileError] = useState("");
  const [isFileLoading, setIsFileLoading] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] =
    useState<CodeSearchResult[]>([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState("");

  const [chatInput, setChatInput] = useState("");
  const [isThinking, setIsThinking] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);

  // Read the repository ID from the URL and load its real data.
  useEffect(() => {
    const id = new URLSearchParams(
      window.location.search,
    ).get("repositoryId");

    if (!id) {
      setLoadError(
        "No repository was selected. Return to the home page and import a public GitHub repository first.",
      );
      setIsLoading(false);
      return;
    }

    setRepositoryId(id);

    let cancelled = false;

    // Passing the ID as a string parameter avoids the null type error.
    async function loadWorkspace(repositoryId: string) {
      try {
        const [repositoryData, filesData] = await Promise.all([
          reposageApi.getRepository(repositoryId),
          reposageApi.getRepositoryFiles(repositoryId),
        ]);

        if (cancelled) return;

        const tree = buildFileTree(filesData.files);

        setRepository(repositoryData);
        setFiles(filesData.files);
        setFileTree(tree);
        setExpandedFolders(getInitialExpandedFolders(tree));

        const firstFile = filesData.files[0]?.path ?? "";
        setSelectedFile(firstFile);

        setMessages([
          {
            id: Date.now(),
            role: "assistant",
            content:
              `Repository loaded: ${repositoryData.owner}/${repositoryData.repository}. I can answer questions using the indexed code and show supporting file references. Ask me about this codebase.`,
          },
        ]);
      } catch (error) {
        if (!cancelled) {
          setLoadError(getErrorMessage(error));
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    void loadWorkspace(id);

    return () => {
      cancelled = true;
    };
  }, []);

  // Load actual source code whenever a file is selected.
  useEffect(() => {
    if (!repositoryId || !selectedFile) {
      setSelectedContent(null);
      return;
    }

    let cancelled = false;

    async function loadFile() {
      setIsFileLoading(true);
      setFileError("");
      setSelectedContent(null);

      try {
        const content = await reposageApi.getFileContent(
          repositoryId,
          selectedFile,
        );

        if (!cancelled) setSelectedContent(content);
      } catch (error) {
        if (!cancelled) {
          setFileError(getErrorMessage(error));
        }
      } finally {
        if (!cancelled) setIsFileLoading(false);
      }
    }

    void loadFile();

    return () => {
      cancelled = true;
    };
  }, [repositoryId, selectedFile]);

  const statistics = repository?.analysis.statistics;

  const languageEntries = useMemo(
    () => getLanguageEntries(repository?.analysis.languages),
    [repository],
  );

  const totalFiles =
    getNumericStat(statistics, [
      "total_files",
      "file_count",
      "files",
    ]) ?? files.length;

  const totalDirectories =
    getNumericStat(statistics, [
      "total_directories",
      "directory_count",
      "directories",
    ]) ?? countDirectories(fileTree);

  const totalSize =
    getNumericStat(statistics, [
      "total_size_bytes",
      "total_bytes",
      "size_bytes",
    ]) ??
    files.reduce((total, file) => total + file.size_bytes, 0);

  const repositoryName = repository
    ? `${repository.owner}/${repository.repository}`
    : "Repository workspace";

  const repositoryUrl =
    repository?.repository_url ?? "";

  const metadataDescription = getMetadataString(
    repository?.metadata,
    "description",
  );

  const selectedLanguage = selectedFile
    ? getLanguageFromPath(selectedFile)
    : "Unknown";

  const importantFiles = useMemo(
    () => files.slice(0, 6),
    [files],
  );

  function toggleFolder(folderPath: string) {
    setExpandedFolders((current) => {
      const next = new Set(current);

      if (next.has(folderPath)) {
        next.delete(folderPath);
      } else {
        next.add(folderPath);
      }

      return next;
    });
  }

  function openFile(path: string) {
    setSelectedFile(path);
    setActiveSection("files");
  }

  async function runSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const query = searchQuery.trim();
    if (!query || !repositoryId || isSearching) return;

    setIsSearching(true);
    setSearchError("");
    setHasSearched(true);
    setSearchResults([]);

    try {
      const response = await reposageApi.searchCode(
        repositoryId,
        query,
      );

      setSearchResults(response.results ?? []);
    } catch (error) {
      setSearchError(getErrorMessage(error));
    } finally {
      setIsSearching(false);
    }
  }

  async function askQuestion(question: string) {
    const trimmed = question.trim();

    if (!trimmed || !repositoryId || isThinking) return;

    const userMessage: ChatMessage = {
      id: Date.now(),
      role: "user",
      content: trimmed,
    };

    setMessages((current) => [...current, userMessage]);
    setChatInput("");
    setIsThinking(true);

    try {
      const response = await reposageApi.askQuestion(
        repositoryId,
        trimmed,
      );

      const citations: Citation[] = (response.sources ?? []).map(
        (source) => ({
          file: source.file_path,
          lines: `${source.start_line}–${source.end_line}`,
        }),
      );

      setMessages((current) => [
        ...current,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: response.answer,
          citations,
          noEvidence: !response.evidence_found,
        },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: getErrorMessage(error),
          noEvidence: true,
        },
      ]);
    } finally {
      setIsThinking(false);
    }
  }

  function submitChat(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void askQuestion(chatInput);
  }

  function clearChat() {
    setChatInput("");
    setMessages([
      {
        id: Date.now(),
        role: "assistant",
        content:
          "Conversation cleared. Ask me another question about this repository.",
      },
    ]);
  }

  const heading =
    navigation.find((item) => item.id === activeSection)?.label ??
    "Overview";

  if (isLoading) {
    return (
      <main className="workspace-page">
        <div className="workspace-loading">
          <span className="assistant-logo-wordmark">RS</span>
          <h2>Loading your repository</h2>
          <p>Retrieving repository information and file structure...</p>
        </div>
      </main>
    );
  }

  if (loadError || !repository) {
    return (
      <main className="workspace-page">
        <header className="workspace-topbar">
          <a href="/" className="workspace-brand">
            
            <span className="workspace-brand-lockup"><span className="brand-glyph">RS</span><span>RepoSage<span>.</span><small>CODE INTELLIGENCE</small></span></span>
          </a>
          <div className="workspace-topbar-actions"><ThemeToggle /><a href="/" className="workspace-back-link">
            Back to home
          </a></div>
        </header>

        <div className="workspace-error">
          <span className="error-symbol">!</span>
          <h1>Unable to load workspace</h1>
          <p>{loadError || "Repository information is unavailable."}</p>
          <a href="/" className="workspace-retry-link">
            Return to home
          </a>
        </div>
      </main>
    );
  }

  return (
    <main className="workspace-page">
      <header className="workspace-topbar">
        <div className="workspace-brand-group">
          <button type="button" className="sidebar-toggle" onClick={() => setIsSidebarCollapsed((value) => !value)} aria-label={isSidebarCollapsed ? "Show sidebar" : "Hide sidebar"} title={isSidebarCollapsed ? "Show sidebar" : "Hide sidebar"}>
            {isSidebarCollapsed ? "☰" : "‹"}
          </button>
          <a href="/" className="workspace-brand">
            
            <span>RepoSage</span>
          </a>
        </div>

        <div className="workspace-topbar-right">
          <span className="repository-status">
            <span className="status-dot" />
            {repository.status}
          </span>

          <div className="workspace-topbar-actions"><ThemeToggle /><a href="/" className="workspace-back-link">
            Back to home
          </a></div>
        </div>
      </header>

      <div className={`workspace-layout ${isSidebarCollapsed ? "sidebar-collapsed" : ""} ${activeSection === "assistant" ? "assistant-view" : "content-view"}`}>
        <aside className="workspace-sidebar">
          <div className="sidebar-repository">
            <span className="sidebar-eyebrow">WORKSPACE</span>
            <strong>{repository.repository}</strong>
            <span className="sidebar-repo-url">
              {repositoryUrl || repositoryName}
            </span>
          </div>

          <div className="sidebar-section-label">ANALYSIS</div>

          <nav className="workspace-navigation">
            {navigation.map((item) => (
              <button
                type="button"
                key={item.id}
                className={`workspace-nav-item ${
                  activeSection === item.id ? "active" : ""
                }`}
                onClick={() => setActiveSection(item.id)}
              >
                <span className="nav-icon">{item.icon}</span>
                <span>{item.label}</span>
              </button>
            ))}
          </nav>

          <div className="sidebar-bottom">
            <div className="sidebar-demo-note">
              <span className="demo-note-icon">i</span>
              <div>
                <strong>Live repository</strong>
                <p>Data loaded from the backend.</p>
              </div>
            </div>
          </div>
        </aside>

        <section className="workspace-main">
          <div className="workspace-heading">
            <div>
              <div className="workspace-breadcrumb">
                Repositories <span>/</span> {repository.repository}
              </div>

              <h1>{heading}</h1>

              <p>
                {metadataDescription ||
                  "Explore the repository structure and understand how its components work together."}
              </p>
            </div>

            <span className="demo-label">LIVE DATA</span>
          </div>

          {activeSection === "overview" && (
            <div className="workspace-content overview-content">
              <div className="overview-metrics">
                <div className="metric-card">
                  <span className="metric-label">Total files</span>
                  <strong>{totalFiles.toLocaleString()}</strong>
                  <span className="metric-caption">
                    Scanned repository files
                  </span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">Languages</span>
                  <strong>{languageEntries.length}</strong>
                  <span className="metric-caption">
                    Detected languages
                  </span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">Directories</span>
                  <strong>{totalDirectories.toLocaleString()}</strong>
                  <span className="metric-caption">
                    Repository structure
                  </span>
                </div>

                <div className="metric-card">
                  <span className="metric-label">Indexed chunks</span>
                  <strong>
                    {repository.embedding_count.toLocaleString()}
                  </strong>
                  <span className="metric-caption">
                    Available for AI search
                  </span>
                </div>
              </div>

              <div className="overview-grid">
                <section className="workspace-panel language-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Language distribution</h2>
                      <p>Detected in the imported repository</p>
                    </div>
                  </div>

                  <div className="language-list">
                    {languageEntries.length > 0 ? (
                      languageEntries.map((language) => {
                        const total = languageEntries.reduce(
                          (sum, item) => sum + item.count,
                          0,
                        );

                        const percent =
                          total > 0
                            ? Math.round(
                                (language.count / total) * 100,
                              )
                            : 0;

                        return (
                          <div
                            className="language-row"
                            key={language.name}
                          >
                            <div className="language-row-heading">
                              <span>{language.name}</span>
                              <span>{percent}%</span>
                            </div>

                            <div className="language-track">
                              <div
                                className="language-fill"
                                style={{ width: `${percent}%` }}
                              />
                            </div>
                          </div>
                        );
                      })
                    ) : (
                      <div className="code-empty-state">
                        <h3>Language data unavailable</h3>
                        <p>
                          The backend did not return language
                          breakdown information.
                        </p>
                      </div>
                    )}
                  </div>
                </section>

                <section className="workspace-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Repository snapshot</h2>
                      <p>Imported project information</p>
                    </div>

                    <button
                      type="button"
                      className="panel-link"
                      onClick={() => setActiveSection("architecture")}
                    >
                      Explore →
                    </button>
                  </div>

                  <div className="architecture-summary">
                    <div className="architecture-summary-item">
                      <span className="summary-dot frontend-dot" />
                      <div>
                        <strong>Repository</strong>
                        <span>{repositoryName}</span>
                      </div>
                    </div>

                    <div className="architecture-summary-item">
                      <span className="summary-dot backend-dot" />
                      <div>
                        <strong>Primary language</strong>
                        <span>
                          {languageEntries[0]?.name ?? "Not detected"}
                        </span>
                      </div>
                    </div>

                    <div className="architecture-summary-item">
                      <span className="summary-dot database-dot" />
                      <div>
                        <strong>Repository size</strong>
                        <span>{formatBytes(totalSize)}</span>
                      </div>
                    </div>
                  </div>
                </section>
              </div>

              <section className="workspace-panel recent-files-panel">
                <div className="panel-heading">
                  <div>
                    <h2>Repository files</h2>
                    <p>Quick access to scanned project files</p>
                  </div>

                  <button
                    type="button"
                    className="panel-link"
                    onClick={() => setActiveSection("files")}
                  >
                    Browse files →
                  </button>
                </div>

                <div className="recent-files-list">
                  {importantFiles.length > 0 ? (
                    importantFiles.map((file) => (
                      <button
                        type="button"
                        key={file.path}
                        className="recent-file-item"
                        onClick={() => openFile(file.path)}
                      >
                        <span className="recent-file-icon">▤</span>

                        <span className="recent-file-details">
                          <strong>
                            {file.path.split("/").pop()}
                          </strong>
                          <small>{file.path}</small>
                        </span>

                        <span className="recent-file-language">
                          {getLanguageFromPath(file.path)}
                        </span>

                        <span className="recent-file-arrow">→</span>
                      </button>
                    ))
                  ) : (
                    <div className="code-empty-state">
                      <h3>No files available</h3>
                      <p>The backend returned an empty file list.</p>
                    </div>
                  )}
                </div>
              </section>
            </div>
          )}

          {activeSection === "files" && (
            <div className="workspace-content file-explorer-layout">
              <section className="workspace-panel file-tree-panel">
                <div className="panel-heading">
                  <div>
                    <h2>Repository files</h2>
                    <p>{files.length} scanned files</p>
                  </div>
                </div>

                <div className="file-tree">
                  {fileTree.length > 0 ? (
                    <FileTree
                      nodes={fileTree}
                      selectedFile={selectedFile}
                      onSelect={setSelectedFile}
                      expandedFolders={expandedFolders}
                      onToggle={toggleFolder}
                    />
                  ) : (
                    <div className="code-empty-state">
                      <h3>No files found</h3>
                      <p>This repository has no readable files.</p>
                    </div>
                  )}
                </div>
              </section>

              <section className="workspace-panel code-viewer">
                <div className="code-viewer-header">
                  <div>
                    <div className="code-breadcrumb">
                      {selectedFile || "Select a file"}
                    </div>

                    <span className="code-language">
                      {selectedLanguage}
                    </span>
                  </div>
                </div>

                {isFileLoading ? (
                  <div className="code-empty-state">
                    <span>◌</span>
                    <h3>Loading source code...</h3>
                    <p>Retrieving the selected file.</p>
                  </div>
                ) : fileError ? (
                  <div className="code-empty-state">
                    <span>!</span>
                    <h3>Unable to load file</h3>
                    <p>{fileError}</p>
                  </div>
                ) : selectedContent ? (
                  <div className="code-editor">
                    {selectedContent.content
                      .split("\n")
                      .map((line, index) => (
                        <div className="code-line" key={index}>
                          <span className="code-line-number">
                            {index + 1}
                          </span>
                          <span className="code-line-content">
                            {line || " "}
                          </span>
                        </div>
                      ))}
                  </div>
                ) : (
                  <div className="code-empty-state">
                    <span>▤</span>
                    <h3>Select a repository file</h3>
                    <p>
                      Choose a file from the explorer to view its
                      source code.
                    </p>
                  </div>
                )}

                <div className="code-viewer-footer">
                  <span>
                    {selectedContent?.line_count ?? 0} lines
                  </span>
                  <span>Read-only source</span>
                </div>
              </section>
            </div>
          )}

          {activeSection === "architecture" && (
            <div className="workspace-content">
              <section className="workspace-panel architecture-panel">
                <div className="panel-heading">
                  <div>
                    <h2>Repository structure</h2>
                    <p>
                      A high-level view based on the imported files
                      and detected languages.
                    </p>
                  </div>

                  <span className="demo-label">FILE ANALYSIS</span>
                </div>

                <div className="architecture-flow architecture-flow-interactive">
                  <div className="architecture-node">
                    <span className="architecture-node-label">
                      Repository
                    </span>
                    <strong>{repository.repository}</strong>
                    <span className="architecture-node-meta">
                      {totalFiles} files · {totalDirectories} directories
                    </span>
                    <span className="architecture-node-link">
                      Imported from GitHub
                    </span>
                  </div>

                  <div className="architecture-connector">
                    <span>Contains</span>
                    <span className="architecture-connector-line" />
                  </div>

                  <button
                    type="button"
                    className="architecture-node architecture-node-button"
                    onClick={() => setActiveSection("files")}
                  >
                    <span className="architecture-node-label">
                      Source files
                    </span>
                    <strong>{languageEntries.length} languages</strong>
                    <span className="architecture-node-meta">
                      {languageEntries
                        .slice(0, 3)
                        .map((item) => item.name)
                        .join(" · ") || "Language data unavailable"}
                    </span>
                    <span className="architecture-node-link">
                      Browse source files →
                    </span>
                  </button>

                  <div className="architecture-connector">
                    <span>Indexed for retrieval</span>
                    <span className="architecture-connector-line" />
                  </div>

                  <div className="architecture-node architecture-node-database">
                    <span className="architecture-node-label">
                      Search index
                    </span>
                    <strong>
                      {repository.embedding_count} chunks
                    </strong>
                    <span className="architecture-node-meta">
                      Code embeddings for semantic retrieval
                    </span>
                    <span className="architecture-node-link">
                      Used by RepoSage AI
                    </span>
                  </div>
                </div>
              </section>

              <div className="overview-grid">
                <section className="workspace-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Detected languages</h2>
                      <p>Based on backend analysis</p>
                    </div>
                  </div>

                  <div className="architecture-description">
                    {languageEntries.length > 0
                      ? languageEntries
                          .map(
                            (language) =>
                              `${language.name} (${language.count})`,
                          )
                          .join(" · ")
                      : "No language breakdown was returned."}
                  </div>

                  <button
                    type="button"
                    className="panel-link"
                    onClick={() => setActiveSection("files")}
                  >
                    Inspect repository files →
                  </button>
                </section>

                <section className="workspace-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>AI code intelligence</h2>
                      <p>Repository retrieval index</p>
                    </div>
                  </div>

                  <p className="architecture-description">
                    RepoSage indexes code chunks to support semantic
                    search and evidence-based questions. This panel
                    reports the indexed chunk count; it does not
                    claim to have inferred every runtime dependency
                    or execution flow.
                  </p>

                  <button
                    type="button"
                    className="panel-link"
                    onClick={() => setActiveSection("search")}
                  >
                    Search the codebase →
                  </button>
                </section>
              </div>
            </div>
          )}

          {activeSection === "search" && (
            <div className="workspace-content">
              <section className="workspace-panel search-panel">
                <div className="panel-heading">
                  <div>
                    <h2>Semantic code search</h2>
                    <p>
                      Find relevant code using natural-language
                      queries.
                    </p>
                  </div>

                  <span className="demo-label">LIVE SEARCH</span>
                </div>

                <form
                  className="search-input-wrapper"
                  onSubmit={runSearch}
                >
                  <span className="search-input-icon">⌕</span>

                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(event) =>
                      setSearchQuery(event.target.value)
                    }
                    placeholder="e.g. Where is authentication handled?"
                    aria-label="Search repository code"
                  />

                  {searchQuery && (
                    <button
                      type="button"
                      onClick={() => {
                        setSearchQuery("");
                        setSearchResults([]);
                        setHasSearched(false);
                        setSearchError("");
                      }}
                      className="search-clear-button"
                    >
                      Clear
                    </button>
                  )}

                  <button
                    type="submit"
                    disabled={!searchQuery.trim() || isSearching}
                  >
                    {isSearching ? "Searching..." : "Search"}
                  </button>
                </form>

                <div className="search-results-heading">
                  <span>
                    {hasSearched
                      ? "Search results"
                      : "Ready to search"}
                  </span>
                  <span>
                    {hasSearched
                      ? `${searchResults.length} results`
                      : `${files.length} repository files`}
                  </span>
                </div>

                {searchError && (
                  <div className="no-evidence-note">
                    <span>!</span>
                    {searchError}
                  </div>
                )}

                {isSearching && (
                  <div className="code-empty-state">
                    <h3>Searching repository...</h3>
                    <p>Looking for relevant code chunks.</p>
                  </div>
                )}

                {!isSearching &&
                  hasSearched &&
                  !searchError &&
                  searchResults.length === 0 && (
                    <div className="code-empty-state">
                      <span>⌕</span>
                      <h3>No matching code found</h3>
                      <p>
                        Try a different query or use more specific
                        technical terms.
                      </p>
                    </div>
                  )}

                {!isSearching && searchResults.length > 0 && (
                  <div className="recent-files-list">
                    {searchResults.map((result, index) => (
                      <button
                        type="button"
                        key={`${result.file_path}-${result.start_line}-${index}`}
                        className="recent-file-item"
                        onClick={() => openFile(result.file_path)}
                      >
                        <span className="recent-file-icon">▤</span>

                        <span className="recent-file-details">
                          <strong>{result.file_path}</strong>
                          <small>
                            Lines {result.start_line}–{result.end_line}
                          </small>
                        </span>

                        <span className="recent-file-language">
                          {getLanguageFromPath(result.file_path)}
                        </span>

                        <span className="recent-file-arrow">→</span>
                      </button>
                    ))}
                  </div>
                )}

                <p className="search-demo-note">
                  Results are retrieved from the repository's
                  indexed code. Open a result to inspect its source.
                </p>
              </section>
            </div>
          )}
        </section>

        <aside className="workspace-assistant">
          <div className="assistant-header">
            <div className="assistant-heading">
              <span className="assistant-logo-wordmark">RS</span>

              <div>
                <strong>RepoSage AI</strong>
                <span className="assistant-subtitle">Your codebase, explained</span>
                <span className="assistant-connection"><span className="status-dot" /> Connected · Repository context active</span>
              </div>
            </div>

            <div className="assistant-heading-actions">
              <button
                type="button"
                className="clear-chat-button"
                onClick={clearChat}
                title="Clear conversation"
              >
                Clear
              </button>
            </div>
          </div>

          <div className="assistant-context">
            <span className="context-icon">⌘</span>
            <span>ASK YOUR CODEBASE</span>
            <strong>{repository.owner}/{repository.repository}</strong>
          </div>

          <div className="chat-messages">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`chat-message ${
                  message.role === "user"
                    ? "user-message"
                    : "ai-message"
                }`}
              >
                <div className="message-author">
                  {message.role === "user" ? (
                    <span className="user-avatar">You</span>
                  ) : (
                    <span className="message-ai-avatar message-ai-logo">RS</span>
                  )}

                  <strong>
                    {message.role === "user" ? "You" : "RepoSage"}
                  </strong>
                </div>

                <div className="message-content">
                  <AssistantMessage content={message.content} />

                  {message.citations &&
                    message.citations.length > 0 && (
                      <div className="citation-section">
                        <div className="citation-heading">
                          <span>Evidence references</span>
                          <span>{message.citations.length}</span>
                        </div>

                        {message.citations.map(
                          (citation, index) => (
                            <button
                              type="button"
                              key={`${citation.file}-${index}`}
                              className="citation-card"
                              onClick={() => openFile(citation.file)}
                            >
                              <span className="citation-file-icon">
                                ▤
                              </span>

                              <span className="citation-details">
                                <strong>{citation.file}</strong>
                                <small>
                                  Lines {citation.lines}
                                </small>
                              </span>

                              <span className="citation-open">
                                ↗
                              </span>
                            </button>
                          ),
                        )}
                      </div>
                    )}

                  {message.noEvidence && (
                    <div className="no-evidence-note">
                      <span>ⓘ</span>
                      No supporting evidence was returned.
                    </div>
                  )}
                </div>
              </div>
            ))}

            {isThinking && (
              <div className="thinking-indicator">
                <span />
                <span />
                <span />
                <small>RepoSage is thinking...</small>
              </div>
            )}
          </div>

          <div className="assistant-bottom">
            {messages.length <= 1 && (
              <div className="suggested-questions">
                <span className="suggestions-label">
                  TRY ASKING
                </span>

                {suggestions.map((suggestion) => (
                  <button
                    type="button"
                    key={suggestion}
                    onClick={() => void askQuestion(suggestion)}
                    disabled={isThinking}
                  >
                    {suggestion}
                    <span>↗</span>
                  </button>
                ))}
              </div>
            )}

            <form
              className="chat-input-area"
              onSubmit={submitChat}
            >
              <textarea
                value={chatInput}
                onChange={(event) =>
                  setChatInput(event.target.value)
                }
                placeholder="Ask about this codebase..."
                rows={2}
                disabled={isThinking}
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    !event.shiftKey
                  ) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
              />

              <div className="chat-input-footer">
                <span>
                  Enter to send · Shift + Enter for new line
                </span>

                <button
                  type="submit"
                  disabled={!chatInput.trim() || isThinking}
                  aria-label="Send message"
                >
                  ↑
                </button>
              </div>
            </form>

            <p className="assistant-disclaimer">
              Answers are generated from retrieved repository
              evidence. Check the cited source files when reviewing
              important details.
            </p>
          </div>
        </aside>
      </div>
    </main>
  );
}


const API_BASE_URL =
  process.env.NEXT_PUBLIC_REPOSAGE_API_URL ||
  "http://127.0.0.1:8000";

export interface RepositoryImport {
  repository_id: string;
  repository_url: string;
  owner: string;
  repository: string;
  status: string;
  metadata: Record<string, unknown>;
  analysis: {
    statistics: Record<string, number>;
    languages: Record<string, unknown>;
    file_tree: Record<string, unknown>;
    files: Array<{
      path: string;
      size_bytes: number;
    }>;
  };
  embedding_count: number;
}

export interface RepositoryStatus {
  repository_id: string;
  repository_url: string;
  owner: string;
  repository: string;
  status: string;
  error: string | null;
  created_at: number;
  updated_at: number;
  expires_at: number;
}

export interface RepositoryDashboard {
  repository_id: string;
  repository_url: string;
  owner: string;
  repository: string;
  metadata: Record<string, unknown>;
  analysis: RepositoryImport["analysis"];
  embedding_count: number;
  status: string;
}

export interface RepositoryFile {
  path: string;
  size_bytes: number;
}

export interface RepositoryFileContent {
  path: string;
  content: string;
  size_bytes: number;
  line_count: number;
}

export interface CodeSearchResult {
  file_path: string;
  start_line: number;
  end_line: number;
  content: string;
  distance: number;
}

export interface CodeAnswer {
  question: string;
  answer: string;
  sources: Array<{
    file_path: string;
    start_line: number;
    end_line: number;
  }>;
  evidence_found: boolean;
  citation_status: string;
  valid_citations: unknown[];
  invalid_citations: unknown[];
}

async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(
      `${API_BASE_URL}${endpoint}`,
      {
        ...options,
        headers: {
          "Content-Type": "application/json",
          ...options.headers,
        },
      },
    );
  } catch {
    throw new Error(
      "Unable to connect to RepoSage. Check that the backend is running.",
    );
  }

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail =
      data?.detail ||
      `Request failed with status ${response.status}.`;

    throw new Error(
      typeof detail === "string"
        ? detail
        : "An unexpected API error occurred.",
    );
  }

  return data as T;
}

export const reposageApi = {
  importRepository(url: string) {
    return apiRequest<RepositoryImport>(
      "/repositories/import",
      {
        method: "POST",
        body: JSON.stringify({ url }),
      },
    );
  },

  getRepository(repositoryId: string) {
    return apiRequest<RepositoryDashboard>(
      `/repositories/${encodeURIComponent(repositoryId)}`,
    );
  },

  getRepositoryStatus(repositoryId: string) {
    return apiRequest<RepositoryStatus>(
      `/repositories/${encodeURIComponent(repositoryId)}/status`,
    );
  },

  getRepositoryFiles(repositoryId: string) {
    return apiRequest<{
      file_tree: Record<string, unknown>;
      files: RepositoryFile[];
    }>(
      `/repositories/${encodeURIComponent(repositoryId)}/files`,
    );
  },

  getFileContent(repositoryId: string, path: string) {
    const query = new URLSearchParams({ path });

    return apiRequest<RepositoryFileContent>(
      `/repositories/${encodeURIComponent(repositoryId)}/files/content?${query}`,
    );
  },

  searchCode(
    repositoryId: string,
    query: string,
    topK = 5,
  ) {
    return apiRequest<{
      repository_id: string;
      query: string;
      results: CodeSearchResult[];
    }>(
      `/repositories/${encodeURIComponent(repositoryId)}/search`,
      {
        method: "POST",
        body: JSON.stringify({
          query,
          top_k: topK,
        }),
      },
    );
  },

  askQuestion(
    repositoryId: string,
    question: string,
    topK = 5,
  ) {
    return apiRequest<CodeAnswer>(
      `/repositories/${encodeURIComponent(repositoryId)}/ask`,
      {
        method: "POST",
        body: JSON.stringify({
          question,
          top_k: topK,
        }),
      },
    );
  },

  deleteRepository(repositoryId: string) {
    return apiRequest<{
      message: string;
      repository_id: string;
    }>(
      `/repositories/${encodeURIComponent(repositoryId)}`,
      {
        method: "DELETE",
      },
    );
  },
};

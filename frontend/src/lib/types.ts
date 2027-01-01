export type User = {
  id: number;
  email: string;
  full_name: string;
  created_at: string;
};

export type Repository = {
  id: number;
  full_name: string;
  status: "indexing" | "ready" | "failed";
  problem: string;
  commit: string;
  file_count: number;
  skipped_count: number;
  indexed_at: string | null;
  by_meaning: boolean;
};

export type SearchResult = {
  path: string;
  name: string;
  kind: "module" | "class" | "function" | "method";
  start_line: number;
  end_line: number;
  code: string;
  hidden_lines: number;
  matched: string[];
  link: string;
};

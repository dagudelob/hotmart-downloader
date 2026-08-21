export interface Lesson {
  order: number;
  name: string;
  id: string;
  downloaded: boolean;
  misplaced?: boolean;
  has_video: boolean;
  has_pdf: boolean;
  has_attached: boolean;
}

export interface Module {
  order: number;
  name: string;
  lessons: Lesson[];
}

export interface SubdomainItem {
  subdomain: string;
  source: string;
  name: string;
}

export interface DownloadProgress {
  percentage: number;
  status: string;
}

export interface SyncMoveAction {
  lesson_id: string;
  name: string;
  current_path: string;
  current_dir: string;
  expected_path: string;
  expected_dir: string;
  expected_filename?: string;
}

export interface SyncAuditItem {
  lesson_id: string;
  name: string;
  path?: string;
  expected_path?: string;
}

export interface SyncActionsReport {
  moves: SyncMoveAction[];
  missing: SyncAuditItem[];
  ok: SyncAuditItem[];
}

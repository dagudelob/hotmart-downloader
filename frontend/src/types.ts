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

export interface SyncDestinationOption {
  lesson_id: string;
  module_order: number;
  module_name: string;
  lesson_order: number;
  lesson_name: string;
  expected_dir: string;
  expected_path: string;
  expected_filename: string;
  label: string;
}

export interface OrphanSuggestion {
  lesson_id: string;
  lesson_name: string;
  module_name: string;
  expected_dir: string;
  expected_path: string;
  expected_filename: string;
  confidence: number;
  parent_module_matched?: boolean;
}

export interface SyncOrphanItem {
  file_path: string;
  filename: string;
  current_dir: string;
  parent_module_dir?: string;
  file_size: number;
  clean_slug: string;
  suggested_lesson_id: string | null;
  suggested_lesson_name: string | null;
  suggested_expected_dir: string | null;
  suggested_expected_filename: string | null;
  confidence: number;
  size_matched_lesson_name?: string | null;
  parent_suggested_module?: string | null;
  parent_suggested_score?: number;
  suggestions: OrphanSuggestion[];
}

export interface SyncMoveAction {
  lesson_id: string;
  name: string;
  module_name?: string;
  confidence?: number;
  current_path: string;
  current_dir: string;
  expected_path: string;
  expected_dir: string;
  expected_filename?: string;
  file_size?: number;
}

export interface SyncAuditItem {
  lesson_id: string;
  name: string;
  module_name?: string;
  path?: string;
  expected_path?: string;
  expected_dir?: string;
  expected_filename?: string;
}

export interface SyncActionsReport {
  moves: SyncMoveAction[];
  missing: SyncAuditItem[];
  ok: SyncAuditItem[];
  orphans: SyncOrphanItem[];
  available_destinations: SyncDestinationOption[];
}

export interface Lesson {
  order: number;
  name: string;
  id: string;
  downloaded: boolean;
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

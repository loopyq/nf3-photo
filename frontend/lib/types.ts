// Соответствует apps/events/serializers.py и apps/accounts/views.py MeView на backend.

export interface Organizer {
  id: number;
  display_name: string;
  avatar_url: string;
  email: string;
  disk_reconnect_required: boolean;
}

export interface Event {
  id: number;
  title: string;
  slug: string;
  public_url: string;
  is_active: boolean;
  media_count: number;
  created_at: string;
}

export interface MediaItem {
  id: number;
  media_type: "photo" | "video";
  status: "pending" | "completed" | "failed";
  uploader_nickname: string;
  created_at: string;
  preview_url: string | null;
}

// Соответствует apps/uploads/views.py EventMediaPublicListView — общая гостевая лента.
export interface PublicMediaItem {
  id: number;
  media_type: "photo" | "video";
  created_at: string;
  uploader_nickname: string;
  thumb_url: string;
  open_url: string;
}

export interface PublicMediaListResponse {
  items: PublicMediaItem[];
  latest_id: number | null;
}

// available:false — под scope app_folder Яндекс не отдаёт общую квоту Диска
// (403 на GET /v1/disk), обнаружено 2026-09-04. Тогда used_bytes и т.п. просто нет в ответе.
export type DiskQuota =
  | { available: true; used_bytes: number; total_bytes: number; available_bytes: number }
  | { available: false };

export function formatBytes(bytes: number): string {
  if (bytes <= 0) return "0 МБ";
  const gb = bytes / 1024 ** 3;
  if (gb >= 1) return `${gb.toFixed(1)} ГБ`;
  const mb = bytes / 1024 ** 2;
  return `${mb.toFixed(0)} МБ`;
}

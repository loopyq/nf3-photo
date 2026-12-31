"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Video as VideoIcon } from "lucide-react";
import { UploadClient } from "@/components/UploadClient";
import { Lightbox } from "@/components/Lightbox";
import type { PublicMediaItem, PublicMediaListResponse } from "@/lib/types";

// 4 секунды — компромисс между "почти мгновенно" и нагрузкой на сервер при
// десятках одновременных зрителей на одной странице мероприятия. Никакого
// WebSocket/SSE — осознанный выбор под текущую инфраструктуру (см. STATUS.md
// 2026-09-04): gthread-воркеры и без Channels/Redis pub-sub, лёгкий периодический
// опрос надёжнее и не требует менять инфраструктуру ради MVP.
const POLL_INTERVAL_MS = 4000;

interface UploadedMeta {
  id: number;
  media_type: "photo" | "video";
  uploader_nickname: string;
}

export function GuestGallery({
  slug,
  isActive,
  initialItems,
}: {
  slug: string;
  isActive: boolean;
  initialItems: PublicMediaItem[];
}) {
  const [items, setItems] = useState<PublicMediaItem[]>(initialItems);
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const latestIdRef = useRef<number | null>(initialItems[0]?.id ?? null);
  const knownIdsRef = useRef<Set<number>>(new Set(initialItems.map((i) => i.id)));

  const mergeNew = useCallback((incoming: PublicMediaItem[]) => {
    const fresh = incoming.filter((i) => !knownIdsRef.current.has(i.id));
    if (fresh.length === 0) return;
    fresh.forEach((i) => knownIdsRef.current.add(i.id));
    setItems((prev) => [...fresh, ...prev]);
    latestIdRef.current = Math.max(latestIdRef.current ?? 0, ...fresh.map((i) => i.id));
  }, []);

  // Свой же кадр появляется в ленте сразу по завершении загрузки — не дожидаясь
  // следующего опроса сервера (до POLL_INTERVAL_MS задержки).
  const handleUploaded = useCallback(
    (uploaded: UploadedMeta) => {
      mergeNew([
        {
          id: uploaded.id,
          media_type: uploaded.media_type,
          uploader_nickname: uploaded.uploader_nickname,
          created_at: new Date().toISOString(),
          thumb_url: `/api/events/${slug}/media/${uploaded.id}/thumb/`,
          open_url: `/api/events/${slug}/media/${uploaded.id}/open/`,
        },
      ]);
    },
    [mergeNew, slug]
  );

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      // Не дёргаем сервер из свёрнутой/фоновой вкладки — телефон гостя чаще
      // всего лежит в кармане с открытой вкладкой, нет смысла её опрашивать.
      if (document.hidden) return;
      try {
        const params = latestIdRef.current ? `?after_id=${latestIdRef.current}` : "";
        const res = await fetch(`/api/events/${slug}/media/public/${params}`);
        if (!res.ok || cancelled) return;
        const data: PublicMediaListResponse = await res.json();
        mergeNew(data.items);
      } catch {
        // сеть моргнула на площадке — тихо попробуем на следующем тике
      }
    };
    const interval = setInterval(poll, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [slug, mergeNew]);

  return (
    <div className="flex flex-col gap-6">
      {isActive && (
        <div className="mx-auto w-full max-w-md">
          <UploadClient slug={slug} onUploaded={handleUploaded} />
        </div>
      )}

      <div>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-[family-name:var(--font-display)] text-lg font-bold">
            Общая лента
            {items.length > 0 && (
              <span className="ml-1.5 font-mono text-sm font-normal text-muted-foreground">
                ({items.length})
              </span>
            )}
          </h2>
          <span className="inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-wide text-muted-foreground">
            <span className="relative flex size-1.5">
              <span className="absolute inline-flex size-full animate-ping rounded-full bg-success opacity-75" />
              <span className="relative inline-flex size-1.5 rounded-full bg-success" />
            </span>
            в реальном времени
          </span>
        </div>

        {items.length === 0 ? (
          <p className="rounded-xl border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
            Пока никто не загрузил ни одного кадра. Будьте первым!
          </p>
        ) : (
          <div className="grid grid-cols-3 gap-1.5 sm:grid-cols-4 md:grid-cols-5">
            {items.map((item, i) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setLightboxIndex(i)}
                className="animate-photo-in group relative aspect-square overflow-hidden rounded-lg bg-muted focus-visible:outline focus-visible:outline-2 focus-visible:outline-ring"
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={item.thumb_url}
                  alt=""
                  loading="lazy"
                  className="size-full object-cover transition-transform duration-200 group-hover:scale-105"
                />
                {item.media_type === "video" && (
                  <span className="absolute bottom-1 right-1 rounded-full bg-black/50 p-1 text-white">
                    <VideoIcon className="size-3" fill="currentColor" />
                  </span>
                )}
              </button>
            ))}
          </div>
        )}
      </div>

      {lightboxIndex !== null && (
        <Lightbox
          items={items}
          index={lightboxIndex}
          onClose={() => setLightboxIndex(null)}
          onNavigate={setLightboxIndex}
        />
      )}
    </div>
  );
}

"use client";

import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, RotateCw, X } from "lucide-react";
import type { PublicMediaItem } from "@/lib/types";
import { cn } from "@/lib/utils";

const MAX_VIDEO_RETRIES = 2;

/**
 * Видео в лайтбоксе. Отдаётся с нашего backend потоком (apps/uploads/views.py
 * EventMediaOpenView/_proxy_video), не редиректом на CDN Яндекса — так было не
 * всегда (см. STATUS.md 2026-09-04): 302 на прямую ссылку Яндекса работал в
 * изоляции, но на реальной http://localhost:3000 ловил антихотлинк-защиту CDN по
 * Referer страницы — ни referrerpolicy-атрибут на <video>, ни Authorization
 * не помогли, только серверный проброс байтов (у httpx на сервере Referer нет
 * в принципе). Раз видео теперь идёт через наш же домен, обычная простая
 * ошибка загрузки (сеть моргнула и т.п.) — единственное, от чего защищает
 * retry ниже.
 */
function VideoPlayer({ src }: { src: string }) {
  const [retryCount, setRetryCount] = useState(0);
  const [failed, setFailed] = useState(false);

  const handleError = () => {
    if (retryCount < MAX_VIDEO_RETRIES) {
      setRetryCount((n) => n + 1);
    } else {
      setFailed(true);
    }
  };

  if (failed) {
    return (
      <div className="flex flex-col items-center gap-3 rounded-md bg-white/5 p-8 text-center text-white/70">
        <p className="text-sm">Не удалось загрузить видео — Яндекс.Диск не ответил несколько раз подряд.</p>
        <button
          type="button"
          onClick={() => {
            setFailed(false);
            setRetryCount((n) => n + 1);
          }}
          className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1.5 text-xs hover:bg-white/20"
        >
          <RotateCw className="size-3.5" />
          Попробовать снова
        </button>
      </div>
    );
  }

  return (
    <video
      key={retryCount}
      src={`${src}${retryCount > 0 ? `?retry=${retryCount}` : ""}`}
      controls
      playsInline
      onError={handleError}
      className="max-h-full max-w-full rounded-md"
    />
  );
}

/**
 * Полноэкранный просмотр кадра — "нажать и рассмотреть поближе" (запрос
 * пользователя). Показывает тумбу сразу (уже загружена в сетке, есть в кэше
 * браузера) как заглушку под увеличенным изображением, пока то не подгрузится —
 * без этого при плохом Wi-Fi на площадке лайтбокс открывался бы пустым на
 * несколько секунд. Видео — сразу выше качеством не бывает, просто плеер.
 */
export function Lightbox({
  items,
  index,
  onClose,
  onNavigate,
}: {
  items: PublicMediaItem[];
  index: number;
  onClose: () => void;
  onNavigate: (nextIndex: number) => void;
}) {
  const [fullLoaded, setFullLoaded] = useState(false);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const item = items[index];

  useEffect(() => {
    setFullLoaded(false);
  }, [item?.id]);

  useEffect(() => {
    closeButtonRef.current?.focus();
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowLeft" && index > 0) onNavigate(index - 1);
      if (e.key === "ArrowRight" && index < items.length - 1) onNavigate(index + 1);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [index, items.length, onClose, onNavigate]);

  useEffect(() => {
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = "";
    };
  }, []);

  if (!item) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Кадр от ${item.uploader_nickname || "гостя"}`}
      className="fixed inset-0 z-50 flex flex-col bg-black/92 backdrop-blur-sm"
      onClick={onClose}
    >
      <div className="flex items-center justify-between px-4 py-3 text-white/80">
        <span className="font-mono text-xs">
          {index + 1} / {items.length}
          {item.uploader_nickname && <span className="ml-2 text-white/50">— {item.uploader_nickname}</span>}
        </span>
        <button
          ref={closeButtonRef}
          type="button"
          onClick={onClose}
          className="rounded-full p-1.5 transition-colors hover:bg-white/10 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white"
          aria-label="Закрыть"
        >
          <X className="size-5" />
        </button>
      </div>

      <div className="relative flex min-h-0 flex-1 items-center justify-center px-2 pb-4" onClick={(e) => e.stopPropagation()}>
        {index > 0 && (
          <button
            type="button"
            onClick={() => onNavigate(index - 1)}
            className="absolute left-1 z-10 rounded-full bg-black/40 p-2 text-white transition-colors hover:bg-black/60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white sm:left-4"
            aria-label="Предыдущий кадр"
          >
            <ChevronLeft className="size-6" />
          </button>
        )}

        {item.media_type === "video" ? (
          <VideoPlayer key={item.id} src={item.open_url} />
        ) : (
          <>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={item.thumb_url}
              alt=""
              aria-hidden
              className={cn(
                "absolute max-h-full max-w-full scale-105 rounded-md object-contain blur-md transition-opacity duration-300",
                fullLoaded ? "opacity-0" : "opacity-60"
              )}
            />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              key={item.id}
              src={item.open_url}
              alt={`Кадр${item.uploader_nickname ? ` от ${item.uploader_nickname}` : ""}`}
              onLoad={() => setFullLoaded(true)}
              className={cn(
                "relative max-h-full max-w-full rounded-md object-contain transition-opacity duration-300",
                fullLoaded ? "opacity-100" : "opacity-0"
              )}
            />
          </>
        )}

        {index < items.length - 1 && (
          <button
            type="button"
            onClick={() => onNavigate(index + 1)}
            className="absolute right-1 z-10 rounded-full bg-black/40 p-2 text-white transition-colors hover:bg-black/60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white sm:right-4"
            aria-label="Следующий кадр"
          >
            <ChevronRight className="size-6" />
          </button>
        )}
      </div>
    </div>
  );
}

"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, CheckCircle2, ImageUp, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { getDeviceToken } from "@/lib/api.client";

const MAX_FILE_SIZE = 500 * 1024 * 1024; // 500 МБ — см. docs/PLAN.md §1/§11 (без докачки)
const NICKNAME_KEY = "nf3lenta_nickname";

type UploadStatus = "uploading" | "done" | "error";

interface QueueItem {
  id: string;
  name: string;
  status: UploadStatus;
  progress: number;
  error?: string;
}

interface UploadedMeta {
  id: number;
  media_type: "photo" | "video";
  uploader_nickname: string;
}

export function UploadClient({
  slug,
  onUploaded,
}: {
  slug: string;
  /** Вызывается сразу по завершении конкретной загрузки — так свой же кадр
   * появляется в общей ленте мгновенно, не дожидаясь опроса сервера (см.
   * components/GuestGallery.tsx). */
  onUploaded?: (item: UploadedMeta) => void;
}) {
  const [nickname, setNickname] = useState("");
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const galleryInput = useRef<HTMLInputElement>(null);
  const cameraInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setNickname(localStorage.getItem(NICKNAME_KEY) ?? "");
  }, []);

  const persistNickname = (value: string) => {
    setNickname(value);
    localStorage.setItem(NICKNAME_KEY, value);
  };

  const uploadOne = useCallback(
    (file: File) => {
      const id = crypto.randomUUID();

      if (file.size > MAX_FILE_SIZE) {
        setQueue((q) => [
          ...q,
          { id, name: file.name, status: "error", progress: 0, error: "Файл больше 500 МБ — попробуйте снять короче или в меньшем качестве" },
        ]);
        return;
      }

      setQueue((q) => [...q, { id, name: file.name, status: "uploading", progress: 0 }]);

      const formData = new FormData();
      formData.append("file", file);
      if (nickname) formData.append("nickname", nickname);

      const xhr = new XMLHttpRequest();
      xhr.open("POST", `/api/events/${slug}/uploads/`);
      xhr.setRequestHeader("X-Device-Token", getDeviceToken());

      xhr.upload.onprogress = (event) => {
        if (!event.lengthComputable) return;
        const progress = Math.round((event.loaded / event.total) * 100);
        setQueue((q) => q.map((item) => (item.id === id ? { ...item, progress } : item)));
      };

      const mediaType = file.type.startsWith("video/") ? "video" : "photo";

      xhr.onload = () => {
        if (xhr.status === 201) {
          setQueue((q) => q.map((item) => (item.id === id ? { ...item, status: "done", progress: 100 } : item)));
          try {
            const body = JSON.parse(xhr.responseText) as { id: number };
            onUploaded?.({ id: body.id, media_type: mediaType, uploader_nickname: nickname });
          } catch {
            // тело ответа неожиданной формы — не критично, просто не обновляем ленту оптимистично,
            // она всё равно догонит через поллинг
          }
          return;
        }
        let detail = "Не удалось загрузить файл";
        try {
          detail = JSON.parse(xhr.responseText).detail ?? detail;
        } catch {
          // оставляем detail по умолчанию
        }
        setQueue((q) => q.map((item) => (item.id === id ? { ...item, status: "error", error: detail } : item)));
      };

      xhr.onerror = () => {
        setQueue((q) =>
          q.map((item) =>
            item.id === id ? { ...item, status: "error", error: "Обрыв соединения — попробуйте ещё раз" } : item
          )
        );
      };

      xhr.send(formData);
    },
    [nickname, slug]
  );

  const handleFiles = (files: FileList | null) => {
    if (!files) return;
    Array.from(files).forEach(uploadOne);
  };

  return (
    <div className="flex flex-col gap-5">
      <div>
        <Label htmlFor="nickname" className="text-xs text-muted-foreground">
          Как вас подписать? (необязательно)
        </Label>
        <Input
          id="nickname"
          placeholder="Например, Аня"
          value={nickname}
          onChange={(e) => persistNickname(e.target.value)}
          maxLength={80}
          className="mt-1.5"
        />
      </div>

      <div className="grid grid-cols-2 gap-3">
        <Button size="lg" className="h-16 flex-col gap-1" onClick={() => cameraInput.current?.click()}>
          <Camera className="size-5" />
          Сфотографировать
        </Button>
        <Button
          size="lg"
          variant="secondary"
          className="h-16 flex-col gap-1"
          onClick={() => galleryInput.current?.click()}
        >
          <ImageUp className="size-5" />
          Из галереи
        </Button>
      </div>

      {/*
        Только image/* + capture — намеренно без video. На iOS Safari у <input capture>
        для видео своя "быстрая" запись в обход обычного приложения Камеры, которая
        пишет в разы хуже качеством (обнаружено 2026-09-04 — гость снял на iPhone,
        получил 360p). Для фото capture безопасен, деградации качества не даёт.
      */}
      <input
        ref={cameraInput}
        type="file"
        accept="image/*"
        capture="environment"
        className="hidden"
        onChange={(e) => {
          handleFiles(e.target.files);
          e.target.value = "";
        }}
      />
      {/*
        Без capture — на мобильных при тапе открывается системный выбор, который сам
        предлагает "Снять фото или видео" (обычная Камера, полное качество) наравне с
        "Фото" / "Файлы". Так видео пишется нормально — сюда же попадает и выбор уже
        готовых файлов из галереи.
      */}
      <input
        ref={galleryInput}
        type="file"
        accept="image/*,video/*"
        multiple
        className="hidden"
        onChange={(e) => {
          handleFiles(e.target.files);
          e.target.value = "";
        }}
      />

      <p className="text-center text-xs text-muted-foreground">
        Отправляя фото или видео, вы соглашаетесь на их использование в общей ленте мероприятия.{" "}
        <a href="/privacy" className="underline underline-offset-2">
          Политика конфиденциальности
        </a>
        .
      </p>

      {queue.length > 0 && (
        <ul className="flex flex-col gap-2">
          {queue
            .slice()
            .reverse()
            .map((item) => (
              <li
                key={item.id}
                className="animate-stub-in flex items-center gap-3 rounded-lg border-l-2 border-l-primary/50 bg-card px-3 py-2.5 shadow-[0_1px_2px_rgba(0,0,0,0.04)]"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm">{item.name}</p>
                  {item.status === "uploading" && <Progress value={item.progress} className="mt-1.5 h-1.5" />}
                  {item.status === "error" && (
                    <p className="mt-0.5 text-xs text-destructive">{item.error}</p>
                  )}
                </div>
                {item.status === "uploading" && (
                  <Badge variant="secondary" className="font-mono">
                    {item.progress}%
                  </Badge>
                )}
                {item.status === "done" && (
                  <CheckCircle2 className="size-5 shrink-0 text-success" />
                )}
                {item.status === "error" && (
                  <TriangleAlert className="size-5 shrink-0 text-destructive" />
                )}
              </li>
            ))}
        </ul>
      )}
    </div>
  );
}

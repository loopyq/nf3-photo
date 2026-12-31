"use client";

import { useState } from "react";
import { ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { clientMutate, ApiError } from "@/lib/api.client";

export function PublishButton({ slug }: { slug: string }) {
  const [url, setUrl] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  if (url) {
    return (
      <a
        href={url}
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1.5 text-sm text-primary underline underline-offset-2"
      >
        Открыть папку на Яндекс.Диске
        <ExternalLink className="size-3.5" />
      </a>
    );
  }

  return (
    <div className="flex flex-col gap-1">
      <Button
        variant="outline"
        size="sm"
        disabled={pending}
        onClick={async () => {
          setPending(true);
          setError("");
          try {
            const res = await clientMutate<{ yandex_public_url: string }>(
              `/api/events/${slug}/publish/`,
              "POST"
            );
            setUrl(res.yandex_public_url);
          } catch (err) {
            setError(err instanceof ApiError ? err.detail : "Публикация не удалась");
          } finally {
            setPending(false);
          }
        }}
      >
        {pending ? "Публикуем…" : "Получить ссылку на Диске"}
      </Button>
      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}

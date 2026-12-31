import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { ArrowLeft, Image as ImageIcon, Video } from "lucide-react";
import { serverFetchJson } from "@/lib/api.server";
import type { DiskQuota, Event, MediaItem, Organizer } from "@/lib/types";
import { formatBytes } from "@/lib/types";
import { TicketCard } from "@/components/TicketCard";
import { EventActiveToggle } from "@/components/EventActiveToggle";
import { CopyLinkButton } from "@/components/CopyLinkButton";
import { PublishButton } from "@/components/PublishButton";
import { DeleteEventDialog } from "@/components/DeleteEventDialog";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";

export default async function EventDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;

  const me = await serverFetchJson<Organizer>("/api/auth/me/");
  if (!me) redirect("/login");

  const event = await serverFetchJson<Event>(`/api/events/${slug}/`);
  if (!event) notFound();

  const [quota, media] = await Promise.all([
    serverFetchJson<DiskQuota>("/api/events/disk-quota/"),
    serverFetchJson<MediaItem[]>(`/api/events/${slug}/media/`),
  ]);

  const usedRatio = quota?.available && quota.total_bytes > 0 ? (quota.used_bytes / quota.total_bytes) * 100 : 0;
  const quotaLow = quota?.available ? quota.available_bytes < 2 * 1024 ** 3 : false; // < 2 ГБ — см. PLAN.md §11

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col gap-6 px-4 pb-16 pt-6">
      <Link href="/dashboard" className="inline-flex w-fit items-center gap-1.5 text-sm text-muted-foreground">
        <ArrowLeft className="size-4" />К мероприятиям
      </Link>

      <TicketCard
        main={
          <div>
            <h1 className="font-[family-name:var(--font-display)] text-2xl font-bold text-balance">
              {event.title}
            </h1>
            <p className="mt-1 font-mono text-xs text-muted-foreground">{event.public_url}</p>
          </div>
        }
        stub={<Badge variant={event.is_active ? "default" : "secondary"}>{event.is_active ? "активно" : "закрыто"}</Badge>}
      />

      <div className="flex flex-wrap items-center gap-2">
        <EventActiveToggle slug={event.slug} isActive={event.is_active} />
        <CopyLinkButton url={event.public_url} />
        <PublishButton slug={event.slug} />
      </div>

      <div className="rounded-xl border border-border bg-card p-4">
        <p className="mb-2 text-sm font-medium">QR-код для гостей</p>
        <div className="flex items-center gap-4">
          {/* обычный img, не next/image — динамическая картинка с нашего же API, не статика */}
          <img
            src={`/api/events/${event.slug}/qr/`}
            alt="QR-код мероприятия"
            width={120}
            height={120}
            className="rounded-lg border border-border bg-white p-2"
          />
          <div className="flex flex-col gap-1 text-sm text-muted-foreground">
            <p>Распечатайте и поставьте на стол, или покажите на экране.</p>
            <a
              href={`/api/events/${event.slug}/qr/`}
              download={`qr-${event.slug}.png`}
              className="text-primary underline underline-offset-2"
            >
              Скачать PNG
            </a>
          </div>
        </div>
      </div>

      {quota?.available ? (
        <div className="rounded-xl border border-border bg-card p-4">
          <div className="mb-2 flex items-center justify-between text-sm">
            <span className="font-medium">Место на Яндекс.Диске</span>
            <span className="font-mono text-muted-foreground">
              {formatBytes(quota.used_bytes)} / {formatBytes(quota.total_bytes)}
            </span>
          </div>
          <Progress value={usedRatio} className="h-2" />
          {quotaLow && (
            <p className="mt-2 text-xs text-destructive">
              Осталось меньше 2 ГБ — гости с видео быстро исчерпают место. Проверьте тариф Яндекс 360.
            </p>
          )}
        </div>
      ) : (
        <p className="rounded-xl border border-dashed border-border p-4 text-center text-xs text-muted-foreground">
          Остаток места на Диске недоступен для просмотра — проверьте вручную в Яндекс.Диске, если ждёте много видео.
        </p>
      )}

      <div>
        <p className="mb-2 text-sm font-medium">
          Лента загрузок {media && media.length > 0 && <span className="text-muted-foreground">({media.length})</span>}
        </p>
        {!media || media.length === 0 ? (
          <p className="rounded-xl border border-dashed border-border p-6 text-center text-sm text-muted-foreground">
            Пока никто не загрузил ни одного кадра.
          </p>
        ) : (
          <div className="grid grid-cols-3 gap-2">
            {media.map((item) => (
              <div
                key={item.id}
                className="relative flex aspect-square items-center justify-center overflow-hidden rounded-lg bg-muted"
              >
                {item.preview_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={item.preview_url} alt="" className="size-full object-cover" />
                ) : item.media_type === "video" ? (
                  <Video className="size-6 text-muted-foreground" />
                ) : (
                  <ImageIcon className="size-6 text-muted-foreground" />
                )}
                {item.status !== "completed" && (
                  <Badge
                    variant={item.status === "failed" ? "destructive" : "secondary"}
                    className="absolute bottom-1 left-1 text-[10px]"
                  >
                    {item.status === "failed" ? "ошибка" : "грузится"}
                  </Badge>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Опасная зона — отделена от обычных действий (открыть/закрыть, копировать
          ссылку, публикация), чтобы удаление не оказалось соседней кнопкой рядом
          со случайным тапом. Само подтверждение — в DeleteEventDialog. */}
      <div className="mt-2 border-t border-dashed border-border pt-5">
        <DeleteEventDialog slug={event.slug} title={event.title} mediaCount={event.media_count} />
      </div>
    </main>
  );
}

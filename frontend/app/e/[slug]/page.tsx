import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { serverFetch } from "@/lib/api.server";
import { GuestGallery } from "@/components/GuestGallery";
import { TicketCard } from "@/components/TicketCard";
import { StampBadge } from "@/components/StampBadge";
import type { PublicMediaItem, PublicMediaListResponse } from "@/lib/types";

interface EventPublic {
  title: string;
  slug: string;
  is_active: boolean;
}

async function getEvent(slug: string): Promise<EventPublic | null> {
  const res = await serverFetch(`/api/events/${slug}/public/`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`Не удалось получить мероприятие: ${res.status}`);
  return res.json();
}

async function getInitialMedia(slug: string): Promise<PublicMediaItem[]> {
  const res = await serverFetch(`/api/events/${slug}/media/public/`);
  if (!res.ok) return [];
  const data: PublicMediaListResponse = await res.json();
  return data.items;
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const event = await getEvent(slug);
  if (!event) return { title: "Мероприятие не найдено" };
  return { title: event.title };
}

// Билетный номер — не декорация, реальный ориентир: если у гостя не загрузится
// фото и он напишет организатору, легче сослаться на "билет 8XYD-EWIB", чем на
// длинный slug из ссылки. Детерминирован от slug, не случаен при каждом заходе.
function ticketNumber(slug: string): string {
  const clean = slug.replace(/[^a-zA-Z0-9]/g, "");
  return `${clean.slice(0, 4)}-${clean.slice(-4)}`.toUpperCase();
}

export default async function EventGuestPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const event = await getEvent(slug);
  if (!event) notFound();

  // Лента (даже пустая) видна и когда приём закрыт — is_active касается только
  // новых загрузок, уже собранные кадры можно смотреть всегда (см. STATUS.md 2026-09-04).
  const initialMedia = await getInitialMedia(slug);

  return (
    <main className="mx-auto flex min-h-dvh max-w-2xl flex-col gap-7 px-4 pb-12 pt-8">
      <div className="relative mx-auto w-full max-w-md">
        <TicketCard
          main={
            <div>
              <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-muted-foreground">
                Общая лента мероприятия
              </p>
              <h1 className="mt-1.5 font-[family-name:var(--font-display)] text-[2.1rem] font-bold leading-[1.05] text-balance">
                {event.title}
              </h1>
              <p className="mt-2.5 font-mono text-[11px] tracking-wide text-muted-foreground">
                БИЛЕТ № {ticketNumber(event.slug)}
              </p>
            </div>
          }
          stub={
            <>
              <span className="font-[family-name:var(--font-display)] text-xl font-bold text-primary">
                ВХОД
              </span>
              <span className="font-mono text-[10px] uppercase tracking-wide text-muted-foreground">
                гость
              </span>
            </>
          }
        />
        <StampBadge
          className="pointer-events-none absolute -right-3 -top-5 h-24 w-24 sm:-right-5 sm:h-28 sm:w-28"
        />
      </div>

      {!event.is_active && (
        <div className="mx-auto w-full max-w-md rounded-xl border border-border bg-card p-6 text-center text-card-foreground">
          <p className="font-medium">Приём новых фото и видео закрыт</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Организатор завершил сбор кадров. Но всё, что уже загрузили — ниже, смотрите.
          </p>
        </div>
      )}

      <GuestGallery slug={event.slug} isActive={event.is_active} initialItems={initialMedia} />
    </main>
  );
}

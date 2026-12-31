import Link from "next/link";
import { redirect } from "next/navigation";
import { serverFetchJson } from "@/lib/api.server";
import type { Event, Organizer } from "@/lib/types";
import { TicketCard } from "@/components/TicketCard";
import { CreateEventDialog } from "@/components/CreateEventDialog";
import { LogoutButton } from "@/components/LogoutButton";
import { Badge } from "@/components/ui/badge";

export default async function DashboardPage() {
  const me = await serverFetchJson<Organizer>("/api/auth/me/");
  if (!me) redirect("/login");

  const events = (await serverFetchJson<Event[]>("/api/events/")) ?? [];

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col gap-6 px-4 pb-16 pt-6">
      <header className="flex items-center justify-between">
        <div>
          <p className="font-[family-name:var(--font-display)] text-xl font-bold">NF3 Лента</p>
          <p className="text-sm text-muted-foreground">{me.display_name}</p>
        </div>
        <LogoutButton />
      </header>

      {me.disk_reconnect_required && (
        <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2.5 text-sm text-destructive">
          Доступ к Яндекс.Диску отозван — переподключите его, чтобы мероприятия продолжили принимать файлы.{" "}
          <a href="/api/auth/yandex/login/" className="underline underline-offset-2">
            Переподключить
          </a>
        </div>
      )}

      <div className="flex items-center justify-between">
        <h1 className="text-lg font-medium">Мои мероприятия</h1>
        <CreateEventDialog />
      </div>

      {events.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border p-8 text-center">
          <p className="font-medium">Пока нет ни одного мероприятия</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Создайте первое — получите ссылку и QR для гостей.
          </p>
        </div>
      ) : (
        <ul className="flex flex-col gap-3">
          {events.map((event) => (
            <li key={event.id}>
              <Link href={`/dashboard/${event.slug}`} className="block">
                <TicketCard
                  className="transition-shadow hover:shadow-md"
                  main={
                    <div>
                      <p className="font-medium">{event.title}</p>
                      <p className="mt-0.5 font-mono text-xs text-muted-foreground">
                        {event.media_count} {pluralizeShots(event.media_count)}
                      </p>
                    </div>
                  }
                  stub={
                    <Badge variant={event.is_active ? "default" : "secondary"}>
                      {event.is_active ? "активно" : "закрыто"}
                    </Badge>
                  }
                />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}

function pluralizeShots(count: number): string {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return "кадр";
  if ([2, 3, 4].includes(mod10) && ![12, 13, 14].includes(mod100)) return "кадра";
  return "кадров";
}

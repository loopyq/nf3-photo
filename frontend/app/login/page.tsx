import { TriangleAlert } from "lucide-react";
import { TicketMark } from "@/components/TicketMark";
import { Button } from "@/components/ui/button";

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const { error } = await searchParams;

  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col items-center justify-center gap-6 px-4 text-center">
      <div className="animate-ticket-in">
        <TicketMark size={68} />
      </div>

      <div className="animate-ticket-in [animation-delay:80ms]">
        <h1 className="font-[family-name:var(--font-display)] text-4xl font-bold">NF3 Лента</h1>
        <p className="mt-1.5 text-sm text-muted-foreground">
          Личный кабинет организатора мероприятий
        </p>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          <TriangleAlert className="size-4 shrink-0" />
          Не удалось войти через Яндекс. Попробуйте ещё раз.
        </div>
      )}

      <Button asChild size="lg" className="h-11 w-full">
        <a href="/api/auth/yandex/login/">Войти через Яндекс</a>
      </Button>

      <p className="text-xs text-muted-foreground">
        Вход одновременно даёт сервису доступ к папке приложения на вашем Яндекс.Диске —
        туда будут поступать фото и видео с ваших мероприятий.
      </p>
    </main>
  );
}

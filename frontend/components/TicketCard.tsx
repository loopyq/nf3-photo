import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * Сигнатурный элемент бренда — карточка мероприятия выглядит как билетный
 * корешок: основная часть + оторванная "квитанция" сбоку, разделённые
 * перфорацией. Общий для свадьбы/корпоратива/девичника образ — у каждого
 * мероприятия свой пропуск. См. docs/PLAN.md (design brief) в корне проекта.
 */
export function TicketCard({
  main,
  stub,
  animate = true,
  className,
}: {
  main: ReactNode;
  stub: ReactNode;
  animate?: boolean;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "relative flex overflow-hidden rounded-xl bg-card text-card-foreground ring-1 ring-foreground/10",
        "shadow-[0_1px_2px_rgba(0,0,0,0.04),0_10px_24px_-14px_rgba(0,0,0,0.35)]",
        animate && "animate-ticket-in",
        className
      )}
    >
      <div className="min-w-0 flex-1 p-5">{main}</div>

      <div className="relative flex w-28 shrink-0 flex-col items-center justify-center gap-1 border-l border-dashed border-foreground/20 p-3 text-center">
        <span className="ticket-notch ticket-notch--top" aria-hidden />
        <span className="ticket-notch ticket-notch--bottom" aria-hidden />
        {stub}
      </div>
    </div>
  );
}

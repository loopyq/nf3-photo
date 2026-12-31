/** Логотип-марка — тот же силуэт билетного корешка, что и иконка PWA (favicon/иконки
 * сгенерированы тем же приёмом через Pillow, см. docs/STATUS.md). Держим один визуальный
 * образ везде: значок на телефоне, эта марка, перфорация карточек мероприятий. */
export function TicketMark({ size = 64 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden>
      <rect width="64" height="64" rx="16" fill="var(--primary)" />
      <rect x="14" y="24" width="36" height="16" rx="4" fill="var(--primary-foreground)" />
      <circle cx="38" cy="24" r="4.2" fill="var(--primary)" />
      <circle cx="38" cy="40" r="4.2" fill="var(--primary)" />
    </svg>
  );
}

export default function EventNotFound() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center gap-3 px-4 text-center">
      <p className="font-[family-name:var(--font-display)] text-3xl font-bold text-primary">
        Пропуск не найден
      </p>
      <p className="text-sm text-muted-foreground">
        Проверьте ссылку или QR-код — такого мероприятия нет, либо оно было удалено организатором.
      </p>
    </main>
  );
}

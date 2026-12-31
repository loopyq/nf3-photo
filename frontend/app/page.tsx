import Link from "next/link";
import { QrCode, Images, Radio, HardDrive, Ban, Smartphone } from "lucide-react";
import { serverFetchJson } from "@/lib/api.server";
import type { Organizer } from "@/lib/types";
import { TicketMark } from "@/components/TicketMark";
import { StampBadge } from "@/components/StampBadge";
import { Button } from "@/components/ui/button";

export default async function Home() {
  const me = await serverFetchJson<Organizer>("/api/auth/me/");
  const ctaHref = me ? "/dashboard" : "/login";
  const ctaLabel = me ? "В личный кабинет" : "Создать мероприятие";

  return (
    <main className="flex flex-col">
      <header className="mx-auto flex w-full max-w-3xl items-center justify-between px-4 py-5">
        <div className="flex items-center gap-2.5">
          <TicketMark size={30} />
          <span className="font-[family-name:var(--font-display)] text-lg font-bold">NF3 Лента</span>
        </div>
        <Link href={ctaHref} className="text-sm font-medium text-primary underline-offset-2 hover:underline">
          {me ? "Кабинет" : "Войти"}
        </Link>
      </header>

      {/* Hero — не на весь экран (см. artifact-design): высота под контент, не 100vh. */}
      <section className="relative mx-auto w-full max-w-3xl px-4 pt-6 pb-12 text-center sm:pt-10">
        {/* Штамп — угловой акцент относительно всей секции, не относительно узкой
            строки-эпиграфа: иначе на широких экранах он наезжает на заголовок
            (обнаружено на скриншоте 2026-09-04 — "гостей" перечёркивало печатью). */}
        <StampBadge className="pointer-events-none absolute right-2 top-2 h-16 w-16 sm:right-6 sm:top-4 sm:h-20 sm:w-20" />

        <p className="font-mono text-xs uppercase tracking-[0.18em] text-muted-foreground">
          Фото и видео с мероприятий
        </p>

        <h1 className="mx-auto mt-2 max-w-2xl font-[family-name:var(--font-display)] text-[2.6rem] font-bold leading-[1.05] text-balance sm:text-6xl">
          Одна лента на всех гостей — собирается сама, пока идёт праздник
        </h1>

        <p className="mx-auto mt-5 max-w-lg text-base text-muted-foreground">
          Разошлите ссылку или QR-код — гости фотографируют прямо со своих телефонов,
          без установки приложений и регистрации. Каждый кадр сразу виден всем в общей ленте.
        </p>

        <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:justify-center">
          <Button asChild size="lg" className="h-12 px-6 text-base">
            <Link href={ctaHref}>{ctaLabel}</Link>
          </Button>
          <a href="#how" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
            Как это работает
          </a>
        </div>
      </section>

      {/* Как это работает — реальная последовательность шагов, нумерация оправдана. */}
      <section id="how" className="mx-auto w-full max-w-3xl scroll-mt-6 px-4 py-12">
        <p className="mb-8 text-center font-mono text-xs uppercase tracking-[0.16em] text-muted-foreground">
          Как это работает
        </p>

        <div className="grid gap-6 sm:grid-cols-3">
          {[
            {
              icon: HardDrive,
              title: "Организатор создаёт мероприятие",
              body: "Вход через Яндекс — он же сразу подключает папку на вашем Яндекс.Диске, куда будут складываться все кадры.",
            },
            {
              icon: QrCode,
              title: "Гости открывают ссылку или QR",
              body: "Ничего не нужно устанавливать и регистрироваться — страница открывается в браузере телефона, снимать можно сразу.",
            },
            {
              icon: Radio,
              title: "Лента собирается в реальном времени",
              body: "Каждый новый кадр появляется у всех сразу — можно листать общую галерею и открывать фото покрупнее прямо во время мероприятия.",
            },
          ].map((step, i) => (
            <div key={step.title} className="flex flex-col items-center gap-3 text-center">
              <div className="relative flex size-12 items-center justify-center rounded-xl bg-secondary">
                <step.icon className="size-6 text-primary" />
                <span className="absolute -top-2 -left-2 flex size-5 items-center justify-center rounded-full bg-primary font-mono text-[10px] font-bold text-primary-foreground">
                  {i + 1}
                </span>
              </div>
              <h3 className="font-[family-name:var(--font-display)] text-lg font-bold">{step.title}</h3>
              <p className="text-sm text-muted-foreground">{step.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Почему так — реальные, проверяемые свойства сервиса, не маркетинговые обещания. */}
      <section className="mx-auto w-full max-w-3xl px-4 py-12">
        <div className="rounded-xl border border-border bg-card p-6 sm:p-8">
          <ul className="grid gap-5 sm:grid-cols-3">
            <li className="flex flex-col gap-1.5">
              <HardDrive className="size-5 text-primary" />
              <p className="text-sm font-medium">Файлы — на вашем Диске</p>
              <p className="text-xs text-muted-foreground">
                Фото и видео хранятся в Яндекс.Диске организатора. Мы их не храним и не забираем себе.
              </p>
            </li>
            <li className="flex flex-col gap-1.5">
              <Smartphone className="size-5 text-primary" />
              <p className="text-sm font-medium">Без приложений у гостей</p>
              <p className="text-xs text-muted-foreground">
                Работает прямо в браузере телефона — камера, галерея, отправка. Ничего не ставить.
              </p>
            </li>
            <li className="flex flex-col gap-1.5">
              <Ban className="size-5 text-primary" />
              <p className="text-sm font-medium">Бесплатно, без ограничений</p>
              <p className="text-xs text-muted-foreground">
                Сколько угодно мероприятий и кадров — сервис пока без платных тарифов.
              </p>
            </li>
          </ul>
        </div>
      </section>

      <section className="mx-auto w-full max-w-3xl px-4 pb-16 text-center">
        <div className="mx-auto flex max-w-md flex-col items-center gap-4 rounded-xl border border-dashed border-border p-8">
          <Images className="size-7 text-primary" />
          <p className="font-[family-name:var(--font-display)] text-xl font-bold">Готовы собрать первую ленту?</p>
          <Button asChild size="lg" className="h-11 w-full">
            <Link href={ctaHref}>{ctaLabel}</Link>
          </Button>
        </div>
      </section>

      <footer className="mx-auto w-full max-w-3xl px-4 pb-10 text-center text-xs text-muted-foreground">
        <a href="/privacy" className="underline-offset-2 hover:underline">
          Политика конфиденциальности
        </a>
      </footer>
    </main>
  );
}

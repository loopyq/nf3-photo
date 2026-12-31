"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
  DialogTrigger,
  DialogClose,
} from "@/components/ui/dialog";
import { clientMutate, ApiError } from "@/lib/api.client";

/**
 * Удаление мероприятия — необратимо и на нашей стороне (запись в БД), и на
 * Яндекс.Диске организатора (папка удаляется permanently=true, минуя Корзину,
 * см. apps/uploads/providers.py — так просил пользователь: "чтобы на диске
 * тоже удалялись"). Поэтому: явное двухшаговое подтверждение, название
 * мероприятия видно в диалоге (не абстрактное "точно удалить?"), и отдельное,
 * более настойчивое предупреждение, если внутри есть файлы — их не восстановить.
 */
export function DeleteEventDialog({
  slug,
  title,
  mediaCount,
}: {
  slug: string;
  title: string;
  mediaCount: number;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  const confirmDelete = async () => {
    setPending(true);
    setError("");
    try {
      await clientMutate(`/api/events/${slug}/`, "DELETE");
      router.push("/dashboard");
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Не удалось удалить мероприятие");
      setPending(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(next) => !pending && setOpen(next)}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm" className="text-destructive hover:text-destructive">
          <Trash2 className="size-4" />
          Удалить мероприятие
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Удалить «{title}»?</DialogTitle>
          <DialogDescription>
            Мероприятие и ссылка перестанут существовать. Это действие нельзя отменить.
          </DialogDescription>
        </DialogHeader>

        {mediaCount > 0 && (
          <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2.5 text-sm text-destructive">
            Внутри {mediaCount} {pluralizeShots(mediaCount)} — они тоже будут безвозвратно удалены
            с Яндекс.Диска, не только со страницы.
          </div>
        )}

        {error && <p className="text-sm text-destructive">{error}</p>}

        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline" disabled={pending}>
              Отмена
            </Button>
          </DialogClose>
          <Button
            variant="default"
            className="bg-destructive text-destructive-foreground shadow-none hover:bg-destructive/90"
            onClick={confirmDelete}
            disabled={pending}
          >
            {pending ? "Удаляем…" : "Да, удалить безвозвратно"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function pluralizeShots(count: number): string {
  const mod10 = count % 10;
  const mod100 = count % 100;
  if (mod10 === 1 && mod100 !== 11) return "кадр";
  if ([2, 3, 4].includes(mod10) && ![12, 13, 14].includes(mod100)) return "кадра";
  return "кадров";
}

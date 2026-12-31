"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { clientMutate } from "@/lib/api.client";

export function EventActiveToggle({ slug, isActive }: { slug: string; isActive: boolean }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [active, setActive] = useState(isActive);

  const toggle = () => {
    const next = !active;
    startTransition(async () => {
      await clientMutate(`/api/events/${slug}/`, "PATCH", { is_active: next });
      setActive(next);
      router.refresh();
    });
  };

  return (
    <Button variant={active ? "secondary" : "default"} size="sm" onClick={toggle} disabled={pending}>
      {active ? "Закрыть приём" : "Открыть приём"}
    </Button>
  );
}

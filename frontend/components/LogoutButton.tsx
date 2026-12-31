"use client";

import { useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { Button } from "@/components/ui/button";
import { clientMutate } from "@/lib/api.client";

export function LogoutButton() {
  const router = useRouter();
  return (
    <Button
      variant="ghost"
      size="sm"
      onClick={async () => {
        await clientMutate("/api/auth/logout/", "POST");
        router.push("/login");
        router.refresh();
      }}
    >
      <LogOut className="size-4" />
      Выйти
    </Button>
  );
}

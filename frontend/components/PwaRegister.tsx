"use client";

import { useEffect } from "react";

export function PwaRegister() {
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;

    // updateViaCache: "none" — браузер иначе может отдавать sw.js из своего
    // HTTP-кэша при проверке обновлений (до суток) и не заметить новую версию.
    // Так каждая проверка идёт в обход кэша, напрямую к серверу.
    navigator.serviceWorker
      .register("/sw.js", { updateViaCache: "none" })
      .then((registration) => registration.update())
      .catch(() => {
        // офлайн-кэш — не критично, тихо игнорируем сбой регистрации
      });
  }, []);
  return null;
}

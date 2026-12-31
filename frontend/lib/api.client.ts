/** Только для "use client" компонентов — обычный fetch("/api/...") тем же origin. */
import { ApiError, parseErrorDetail } from "./api-error";

export { ApiError };

function readCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : "";
}

/** POST/PATCH/DELETE из браузера от имени организатора — с CSRF-токеном из cookie
 * (см. apps/accounts/auth.py на backend — CSRF проверяется явно). */
export async function clientMutate<T>(
  path: string,
  method: "POST" | "PATCH" | "DELETE",
  body?: unknown
): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": readCookie("csrftoken"),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new ApiError(res.status, await parseErrorDetail(res));
  // 204 No Content (например DELETE) — тела нет, res.json() бросил бы
  // "Unexpected end of JSON input". Все остальные ответы у нас всегда с телом.
  if (res.status === 204) return undefined as T;
  return res.json();
}

/** Случайный идентификатор устройства гостя — для rate-limit device+event на backend
 * (см. docs/PLAN.md §8). Один на браузер, не привязан к личности. */
export function getDeviceToken(): string {
  const KEY = "nf3lenta_device_token";
  let token = localStorage.getItem(KEY);
  if (!token) {
    token = crypto.randomUUID();
    localStorage.setItem(KEY, token);
  }
  return token;
}

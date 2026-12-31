/**
 * Только для Server Components/Actions — использует next/headers, поэтому не
 * может попасть в клиентский бандл (см. lib/api.client.ts для браузерных вызовов).
 * Идёт напрямую на Django по localhost, минуя nginx, вручную прокидывая cookie
 * входящего запроса — иначе сессия организатора потеряется.
 */
import { cookies } from "next/headers";
import { ApiError, parseErrorDetail } from "./api-error";

const SERVER_API_BASE = process.env.API_BASE_URL ?? "http://127.0.0.1:8010";

export async function serverFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const cookieStore = await cookies();
  return fetch(`${SERVER_API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init.headers ?? {}),
      cookie: cookieStore.toString(),
      // Этот вызов идёт напрямую на Django по localhost, минуя nginx — сам по себе
      // он plain HTTP. Django с SECURE_SSL_REDIRECT (см. config/settings.py,
      // PRODUCTION_SECURITY) иначе решает, что запрос небезопасен, и уводит его в
      // редирект на https://127.0.0.1:8010, которого не существует (TLS только на
      // nginx) — веб-страница из-за этого падала 500-й. Помечаем как уже защищённый:
      // это правда, реальный пользовательский запрос уже пришёл на нас через HTTPS
      // на nginx, это лишь внутренний, доверенный хоп до backend.
      "x-forwarded-proto": "https",
    },
    cache: "no-store",
  });
}

export async function serverFetchJson<T>(path: string, init: RequestInit = {}): Promise<T | null> {
  const res = await serverFetch(path, init);
  if (res.status === 401 || res.status === 403) return null;
  if (!res.ok) throw new ApiError(res.status, await parseErrorDetail(res));
  return res.json();
}

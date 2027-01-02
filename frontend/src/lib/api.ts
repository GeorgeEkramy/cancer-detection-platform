/**
 * API client. The access token lives in memory only, so injected scripts cannot
 * read it from storage; the refresh token is an HttpOnly cookie.
 */
import type { Analysis, ArchiveInstance, ArchiveSeries, ArchiveStudy, Session } from "./types";
import { AppError, type Problem, type Values } from "./errors";
import { msg } from "../i18n";

const BASE = "/api/v1";
const CSRF_HEADERS = { "X-Requested-With": "earlylight" };
const TIMEOUT_MS = 30_000;
/** A picture of a few megabytes takes minutes to leave on a slow line. */
const UPLOAD_TIMEOUT_MS = 180_000;

let accessToken: string | null = null;
let refreshing: Promise<Session | null> | null = null;
let onSignedOut: () => void = () => {};

export function setSignOutHandler(handler: () => void) {
  onSignedOut = handler;
}

/** fetch, with failures of the network turned into sentences. */
async function call(path: string, init: RequestInit): Promise<Response> {
  try {
    const limit = init.body instanceof Blob ? UPLOAD_TIMEOUT_MS : TIMEOUT_MS;
    return await fetch(`${BASE}${path}`, { ...init, signal: AbortSignal.timeout(limit) });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") {
      throw new AppError(msg("The server took too long to answer. Please try again."), {}, 408);
    }
    throw new AppError(msg("The server cannot be reached. Check your internet connection and try again."), {}, 0);
  }
}

async function read<T>(response: Response): Promise<T> {
  try {
    return (await response.json()) as T;
  } catch {
    throw new AppError(msg("The answer from the server could not be read. Please try again."), {}, 502);
  }
}

async function toError(response: Response): Promise<AppError> {
  const { status } = response;
  if (status === 429) {
    const seconds = response.headers.get("Retry-After");
    return seconds
      ? new AppError(msg("Too many requests. Try again in {seconds} seconds."), { seconds }, status)
      : new AppError(msg("Too many requests. Try again shortly."), {}, status);
  }
  // A proxy in front of the server answers with a web page, not with JSON.
  const body: { message?: string; values?: Values; errors?: Problem[] } | null = await response.json().catch(() => null);
  if (body?.message) return new AppError(body.message, body.values, status, body.errors);
  if (status === 413) return new AppError(msg("The file is too large. Choose a smaller one."), {}, status);
  if (status >= 500) {
    return new AppError(msg("The server is not available right now. Please try again in a minute."), {}, status);
  }
  return new AppError(msg("The request failed (error {status}). Please try again."), { status }, status);
}

async function requestRefresh(): Promise<Session | null> {
  const response = await call("/auth/refresh", { method: "POST", headers: CSRF_HEADERS });
  if (response.status === 401 || response.status === 403) return null; // not signed in, which is not a failure
  if (!response.ok) throw await toError(response); // a server hiccup must not sign anybody out
  const session = await read<Session>(response);
  accessToken = session.access_token;
  return session;
}

/**
 * Refresh tokens work once, so concurrent callers must share one request.
 * The Web Lock extends that across browser tabs.
 */
export function refreshSession(): Promise<Session | null> {
  refreshing ??= (
    navigator.locks ? navigator.locks.request("earlylight-refresh", requestRefresh) : requestRefresh()
  ).finally(() => {
    refreshing = null;
  }) as Promise<Session | null>;
  return refreshing;
}

async function signedIn(response: Response): Promise<Session> {
  if (!response.ok) throw await toError(response);
  const session = await read<Session>(response);
  accessToken = session.access_token;
  return session;
}

export async function login(username: string, password: string, code?: string): Promise<Session> {
  return signedIn(
    await call("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password, code }),
    }),
  );
}

/**
 * What this server lets a visitor do: try the shared demo, create an account, use hospital sign-in,
 * or bring studies in from a hospital archive.
 */
export async function authOptions(): Promise<{ demo: boolean; signup: boolean; sso: boolean; dicomweb: boolean }> {
  const response = await call("/auth/options", {});
  const body = response.ok
    ? await read<{ demo?: boolean; signup?: boolean; sso?: boolean; dicomweb?: boolean }>(response)
    : {};
  return {
    demo: body.demo === true,
    signup: body.signup === true,
    sso: body.sso === true,
    dicomweb: body.dicomweb === true,
  };
}

export async function demoLogin(): Promise<Session> {
  return signedIn(await call("/auth/demo", { method: "POST", headers: CSRF_HEADERS }));
}

const withBody = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { ...CSRF_HEADERS, "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export async function register(username: string, password: string): Promise<Session> {
  return signedIn(await call("/auth/register", withBody({ username, password })));
}

export async function resetPassword(username: string, recovery_code: string, new_password: string): Promise<Session> {
  return signedIn(await call("/auth/reset", withBody({ username, recovery_code, new_password })));
}

/** Other devices are signed out; this one gets a new session. */
export async function changePassword(current_password: string, new_password: string): Promise<void> {
  accessToken = (await post<Session>("/auth/password", { current_password, new_password })).access_token;
}

export async function deleteAccount(password: string): Promise<void> {
  await authorised("/auth/delete", withBody({ password }));
  accessToken = null;
}

export async function logout(): Promise<void> {
  // Signing out here must work even when the server cannot be told.
  await call("/auth/logout", { method: "POST", headers: CSRF_HEADERS }).catch(() => {});
  accessToken = null;
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const headers = new Headers(init.headers);
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  return call(path, { ...init, headers });
}

async function authorised(path: string, init: RequestInit = {}): Promise<Response> {
  let response = await send(path, init);
  if (response.status === 401) {
    if (await refreshSession()) response = await send(path, init);
    else onSignedOut();
  }
  if (!response.ok) throw await toError(response);
  return response;
}

/**
 * The picture is the whole request body, and the server does not keep it. Answers about the patient go in a
 * header, not in the address, which servers write to their logs.
 */
/** Some hosts refuse a request of more than about 4.5 MB, before the server sees it. */
const SEND_BYTES = 4_000_000;

/** A larger picture is saved again as JPEG with the same number of pixels, so that sizes measured on it stay true. */
export async function fitForSending(picture: Blob): Promise<Blob> {
  if (picture.size <= SEND_BYTES) return picture;
  try {
    const bitmap = await createImageBitmap(picture); // turned the way its EXIF says, as the server would
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    canvas.getContext("2d")!.drawImage(bitmap, 0, 0);
    bitmap.close();
    return await canvas.convertToBlob({ type: "image/jpeg", quality: 0.9 });
  } catch {
    return picture; // an old browser, or not a picture after all: the server says what is wrong
  }
}

export async function analyse(task: string, picture: Blob, answers?: Record<string, unknown>): Promise<Analysis> {
  const body = await fitForSending(picture);
  const headers: Record<string, string> = { "Content-Type": body.type };
  if (answers && Object.keys(answers).length) headers["X-Answers"] = JSON.stringify(answers);
  const response = await authorised(`/analyse/${task}`, { method: "POST", body, headers });
  return read<Analysis>(response);
}

export async function get<T>(path: string): Promise<T> {
  return read<T>(await authorised(path));
}

export async function post<T>(path: string, body: unknown, method: "POST" | "PATCH" = "POST"): Promise<T> {
  const response = await authorised(path, { method, body: JSON.stringify(body), headers: { "Content-Type": "application/json" } });
  if (response.status === 204) return undefined as T; // done, with nothing to say
  return read<T>(response);
}

export async function remove(path: string): Promise<void> {
  await authorised(path, { method: "DELETE" }); // failures are thrown there
}

/** Searches of the hospital archive go in the body, not the address, so names stay out of logs. */
export type ArchiveSearchBy = "name" | "patient_id" | "accession";

export async function archiveStudies(by: ArchiveSearchBy, term: string, date: string): Promise<ArchiveStudy[]> {
  const body: Record<string, string> = { [by]: term };
  if (date) body.date = date;
  return post<ArchiveStudy[]>("/dicomweb/studies", body);
}

export function archiveSeries(study: string): Promise<ArchiveSeries[]> {
  return post<ArchiveSeries[]>("/dicomweb/series", { study });
}

export function archiveInstances(study: string, series: string): Promise<ArchiveInstance[]> {
  return post<ArchiveInstance[]>("/dicomweb/instances", { study, series });
}

/** One rendered picture from the archive. It passes through memory and is not kept. */
export async function archiveImage(study: string, series: string, instance: string): Promise<Blob> {
  const response = await authorised("/dicomweb/image", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ study, series, instance }),
  });
  try {
    const picture = await response.blob();
    if (picture.type !== "image/png" && picture.type !== "image/jpeg") throw new Error();
    return picture;
  } catch {
    throw new AppError(msg("The answer from the server could not be read. Please try again."), {}, 502);
  }
}

export async function download(path: string, filename: string): Promise<void> {
  const response = await authorised(path);
  try {
    saveFile(await response.blob(), filename);
  } catch {
    throw new AppError(msg("The download was interrupted. Please try again."), {}, 0);
  }
}

export function saveFile(blob: Blob, filename: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  URL.revokeObjectURL(link.href);
}

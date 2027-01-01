import { afterEach, expect, it, vi } from "vitest";
import { analyse, fitForSending, get } from "../lib/api";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it("gives a picture longer to arrive than any other request", async () => {
  vi.stubGlobal("fetch", async () => new Response("{}"));
  const limit = vi.spyOn(AbortSignal, "timeout");

  await get("/models");
  await analyse("breast", new Blob(["x"], { type: "image/png" }));

  expect(limit.mock.calls.map(([ms]) => ms)).toEqual([30_000, 180_000]);
});

it("sends a small picture as it is, and saves a large one again at the same size in pixels", async () => {
  const made: number[][] = [];
  vi.stubGlobal("createImageBitmap", async () => ({ width: 4000, height: 3000, close: () => {} }));
  vi.stubGlobal(
    "OffscreenCanvas",
    class {
      constructor(...size: number[]) {
        made.push(size);
      }
      getContext = () => ({ drawImage: () => {} });
      convertToBlob = async ({ type }: { type: string }) => new Blob(["smaller"], { type });
    },
  );

  const small = new Blob(["x"], { type: "image/png" });
  expect(await fitForSending(small)).toBe(small);
  const large = new Blob([new Uint8Array(5_000_000)], { type: "image/png" });
  expect((await fitForSending(large)).type).toBe("image/jpeg");
  expect(made).toEqual([[4000, 3000]]);
});

it("leaves a picture the browser cannot redraw for the server to judge", async () => {
  vi.stubGlobal("createImageBitmap", async () => Promise.reject(new Error("not a picture")));
  const large = new Blob([new Uint8Array(5_000_000)], { type: "image/png" });
  expect(await fitForSending(large)).toBe(large);
});

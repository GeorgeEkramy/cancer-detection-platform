/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { copyFileSync, createReadStream, mkdirSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";

const here = (path: string) => new URL(path, import.meta.url);

// The reader for photos and scans, downloaded only when a picture of a paper is opened.
const OCR_LANGUAGES = ["eng", "ara", "chi_sim", "deu", "fra", "hin", "ita", "por", "rus", "spa"];
const FILES: Record<string, URL> = Object.fromEntries([
  ["ocr/worker.min.js", here("node_modules/tesseract.js/dist/worker.min.js")],
  ...["", "simd-", "relaxedsimd-"].map((kind) => {
    const name = `tesseract-core-${kind}lstm.wasm.js`;
    return [`ocr/${name}`, here(`node_modules/tesseract.js-core/${name}`)];
  }),
  ...OCR_LANGUAGES.map((code) => [`ocr/${code}.traineddata.gz`, here(`node_modules/@tesseract.js-data/${code}/4.0.0_best_int/${code}.traineddata.gz`)]),
]);

/** Serve those files in development, and put them beside the built app. */
function downloads(): Plugin {
  return {
    name: "downloads",
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const name = request.url?.split("?")[0]!.slice(1) ?? "";
        if (!Object.hasOwn(FILES, name)) return next();
        response.setHeader("Content-Type", name.endsWith(".js") ? "text/javascript" : "application/octet-stream");
        createReadStream(FILES[name]!).on("error", next).pipe(response);
      });
    },
    writeBundle(options) {
      mkdirSync(`${options.dir}/ocr`, { recursive: true });
      for (const [name, from] of Object.entries(FILES)) copyFileSync(from, `${options.dir}/${name}`);
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), downloads()],
  optimizeDeps: { include: ["pdfjs-dist", "tesseract.js"] }, // loaded late: found then, the page would reload
  server: {
    fs: { allow: [".."] }, // the answers' names are shared with the models
    // Same origin in development too, so the refresh cookie works as in production.
    proxy: { "/api": process.env.API_URL ?? "http://127.0.0.1:8000" },
  },
  test: { environment: "jsdom", setupFiles: "./src/test/setup.ts", testTimeout: 20_000 }, // axe and lazy pages on a slow machine
});

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { routes } from "./src/pages/routes.js";

// Emit real HTML entry files so existing Nginx paths and page metadata still work.
function staticPages() {
  return {
    name: "static-pages",
    enforce: "post",
    generateBundle(_, bundle) {
      const index = bundle["index.html"].source;
      for (const [url, page] of Object.entries(routes)) {
        if (url === "/") continue;
        this.emitFile({
          type: "asset",
          fileName: `${url.slice(1)}index.html`,
          source: index
            .replace(/<title>.*?<\/title>/, `<title>${page.title}</title>`)
            .replace(
              /(<meta name="description" content=")[^"]*/,
              `$1${page.description}`,
            ),
        });
      }
      this.emitFile({ type: "asset", fileName: "404.html", source: index });
    },
  };
}

export default defineConfig({ plugins: [react(), staticPages()] });

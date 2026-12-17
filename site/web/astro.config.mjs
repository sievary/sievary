// @ts-check
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://sievary.github.io",
  base: "/sievary",
  trailingSlash: "ignore",
  build: { format: "directory", inlineStylesheets: "always" },
  prefetch: { prefetchAll: true, defaultStrategy: "hover" },
  devToolbar: { enabled: false },
});

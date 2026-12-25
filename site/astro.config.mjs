import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://mstack.xiaoming728.com",
  trailingSlash: "never",
  build: { format: "file" },
  // 压缩器会把 animation-timeline 并进 animation 简写，浏览器不认，滚动动效会整条失效。
  vite: { build: { cssMinify: false } },
});

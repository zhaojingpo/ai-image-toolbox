// Cloudflare Worker 入口：转发静态资源并附加安全响应头。
// 所有图片处理都在浏览器本地完成，本 Worker 不接收、不存储任何用户图片。
const IMGLY_UPSTREAM =
  "https://staticimgly.com/@imgly/background-removal-data/1.7.0/dist/";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // AI 抠图模型代理：大陆用户只需连本站域名，由 Cloudflare 边缘回源模型文件并缓存
    if (url.pathname.startsWith("/proxy/imgly/")) {
      const upstream = IMGLY_UPSTREAM + url.pathname.slice("/proxy/imgly/".length);
      const resp = await fetch(upstream, {
        cf: { cacheEverything: true, cacheTtl: 31536000 },
      });
      const headers = new Headers(resp.headers);
      headers.set("Access-Control-Allow-Origin", "*");
      headers.set("Cache-Control", "public, max-age=31536000, immutable");
      headers.set("Cross-Origin-Resource-Policy", "cross-origin");
      return new Response(resp.body, { status: resp.status, headers });
    }
    if (url.pathname.startsWith("/npm/")) {
      const resp = await fetch("https://cdn.jsdelivr.net" + url.pathname + url.search, {
        cf: { cacheEverything: true, cacheTtl: 86400 },
      });
      const headers = new Headers(resp.headers);
      headers.set("Access-Control-Allow-Origin", "*");
      headers.set("Cache-Control", "public, max-age=86400");
      return new Response(resp.body, { status: resp.status, headers });
    }
    if (url.pathname.startsWith("/proxy/cdn/")) {
      const rest = url.pathname.slice("/proxy/cdn/".length);
      const upstream = rest.startsWith("cdnjs/")
        ? "https://cdnjs.cloudflare.com/" + rest.slice("cdnjs/".length)
        : "https://cdn.jsdelivr.net/" + rest;
      const resp = await fetch(upstream + url.search, {
        cf: { cacheEverything: true, cacheTtl: 86400 },
      });
      const headers = new Headers(resp.headers);
      headers.set("Access-Control-Allow-Origin", "*");
      headers.set("Cache-Control", "public, max-age=86400");
      headers.set("Cross-Origin-Resource-Policy", "cross-origin");
      return new Response(resp.body, { status: resp.status, headers });
    }
    if (url.pathname.startsWith("/proxy/hf/")) {
      const upstream = "https://hf-mirror.com/" + url.pathname.slice("/proxy/hf/".length);
      const resp = await fetch(upstream + url.search, {
        cf: { cacheEverything: true, cacheTtl: 86400 },
      });
      const headers = new Headers(resp.headers);
      headers.set("Access-Control-Allow-Origin", "*");
      headers.set("Cache-Control", "public, max-age=86400");
      headers.set("Cross-Origin-Resource-Policy", "cross-origin");
      return new Response(resp.body, { status: resp.status, headers });
    }
    const response = await env.ASSETS.fetch(request);
    const headers = new Headers(response.headers);
    headers.set("X-Content-Type-Options", "nosniff");
    headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
    headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
    // 跨源隔离：让 AI 抠图的 WASM 推理可用多线程（SharedArrayBuffer）
    headers.set("Cross-Origin-Opener-Policy", "same-origin");
    headers.set("Cross-Origin-Embedder-Policy", "credentialless");
    if ((headers.get("content-type") || "").includes("text/html")) {
      headers.set("Cache-Control", "public, max-age=300");
    }
    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers,
    });
  },
};

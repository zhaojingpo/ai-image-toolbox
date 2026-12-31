// Cloudflare Worker 入口：转发静态资源并附加安全响应头。
// 所有图片处理都在浏览器本地完成，本 Worker 不接收、不存储任何用户图片。
export default {
  async fetch(request, env) {
    const response = await env.ASSETS.fetch(request);
    const headers = new Headers(response.headers);
    headers.set("X-Content-Type-Options", "nosniff");
    headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
    headers.set("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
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

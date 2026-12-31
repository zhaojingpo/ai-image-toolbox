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
    if (url.pathname.startsWith('/api/clone-')) {
      if (!env.CLONE_PASSCODE || request.headers.get('X-Clone-Passcode') !== env.CLONE_PASSCODE)
        return Response.json({error:'unauthorized', message:'克隆功能需要访问口令'}, {status:401});
    }
    if (url.pathname === '/api/clone-voices' && request.method === 'GET') {
      if (!env.SILICONFLOW_API_KEY) return Response.json({error:'not_configured', message:'真神经克隆尚未配置密钥'}, {status:501});
      const r = await fetch('https://api.siliconflow.cn/v1/audio/voice/list',
        {headers:{Authorization:'Bearer '+env.SILICONFLOW_API_KEY}});
      const data = await r.json().catch(()=>({}));
      if (!r.ok) return Response.json({error:'list_failed', message:(data.message||'获取音色列表失败')+''}, {status:502});
      const voices = (data.result||data.data||[]).map(v=>({uri:v.uri, name:v.customName||v.name||'未命名音色'}));
      return Response.json({voices});
    }
    if (url.pathname === '/api/clone-voices/delete' && request.method === 'POST') {
      if (!env.SILICONFLOW_API_KEY) return Response.json({error:'not_configured'}, {status:501});
      let body; try { body = await request.json(); } catch(e) { return Response.json({error:'bad_json'}, {status:400}); }
      if (!body.uri) return Response.json({error:'bad_uri'}, {status:400});
      const r = await fetch('https://api.siliconflow.cn/v1/audio/voice/deletions', {method:'POST',
        headers:{Authorization:'Bearer '+env.SILICONFLOW_API_KEY,'Content-Type':'application/json'},
        body: JSON.stringify({uri:body.uri})});
      if (!r.ok) { const d = await r.json().catch(()=>({}));
        return Response.json({error:'delete_failed', message:(d.message||'删除失败')+''}, {status:502}); }
      return Response.json({ok:true});
    }
    if (url.pathname === '/api/clone-tts' && request.method === 'POST') {
      if (!env.SILICONFLOW_API_KEY) return Response.json({error:'not_configured', message:'真神经克隆尚未配置密钥'}, {status:501});
      let body;
      try { body = await request.json(); } catch(e) { return Response.json({error:'bad_json'}, {status:400}); }
      const text = (body.text||'').trim();
      if (!text || text.length > 1000) return Response.json({error:'bad_text', message:'文字需在 1–1000 字之间'}, {status:400});
      const headers = {Authorization:'Bearer '+env.SILICONFLOW_API_KEY, 'Content-Type':'application/json'};
      let voiceUri = (body.voiceUri||'').trim();
      if (!voiceUri) {
        const refText = (body.refText||'').trim();
        const audio = body.audio||'';
        if (!refText) return Response.json({error:'bad_ref_text', message:'请填写参考语音对应的文字'}, {status:400});
        if (!audio.startsWith('data:audio/') || audio.length > 8*1024*1024) return Response.json({error:'bad_audio', message:'参考语音需为音频文件且小于约 6MB'}, {status:400});
        const name = (((body.voiceName||'').trim().replace(/[^A-Za-z0-9_-]/g,'-').replace(/^-+|-+$/g,'')) || ('clone-' + Date.now().toString(36))).slice(0,40);
        const up = await fetch('https://api.siliconflow.cn/v1/uploads/audio/voice', {method:'POST', headers,
          body: JSON.stringify({model:'FunAudioLLM/CosyVoice2-0.5B', customName:name, text:refText, audio})});
        const upData = await up.json().catch(()=>({}));
        if (!up.ok || !upData.uri) return Response.json({error:'upload_failed', message:(upData.message||upData.error||'参考语音上传失败')+''}, {status:502});
        voiceUri = upData.uri;
      }
      const sp = await fetch('https://api.siliconflow.cn/v1/audio/speech', {method:'POST', headers,
        body: JSON.stringify({model:'FunAudioLLM/CosyVoice2-0.5B', input:text, voice:voiceUri,
          response_format:'mp3', speed: Math.min(2, Math.max(0.5, +body.speed||1))})});
      if (!sp.ok) {
        const err = await sp.json().catch(()=>({}));
        return Response.json({error:'speech_failed', message:(err.message||err.error||'合成失败')+''}, {status:502});
      }
      const audioBuf = await sp.arrayBuffer();
      return new Response(audioBuf, {headers:{'Content-Type':'audio/mpeg','Cache-Control':'no-store','X-Voice-Uri':voiceUri}});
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

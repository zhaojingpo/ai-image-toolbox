#!/usr/bin/env python3
"""部署到 Cloudflare Worker ai-image-toolbox：HTML gzip+base64 内嵌（避免命令行长度限制），含 ISNet 模型代理路由。"""
import gzip, base64, pathlib, json, subprocess, sys

root = pathlib.Path(__file__).resolve().parent.parent
html = (root / 'public/index.html').read_bytes()
gz = base64.b64encode(gzip.compress(html, 9)).decode()
worker = """const HTML_GZ_B64 = "__GZ__";
const IMGLY_UPSTREAM = 'https://staticimgly.com/@imgly/background-removal-data/1.7.0/dist/';
let htmlCache = null;
async function getHtml() {
  if (htmlCache) return htmlCache;
  const bin = atob(HTML_GZ_B64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  htmlCache = await new Response(stream).text();
  return htmlCache;
}
export default { async fetch(request, env) {
  const url = new URL(request.url);
  if (url.pathname.startsWith('/proxy/imgly/')) {
    const upstream = IMGLY_UPSTREAM + url.pathname.slice('/proxy/imgly/'.length);
    const resp = await fetch(upstream, {cf:{cacheEverything:true, cacheTtl:31536000}});
    const headers = new Headers(resp.headers);
    headers.set('Access-Control-Allow-Origin','*');
    headers.set('Cache-Control','public, max-age=31536000, immutable');
    headers.set('Cross-Origin-Resource-Policy','cross-origin');
    return new Response(resp.body, {status: resp.status, headers});
  }
  if (url.pathname.startsWith('/npm/')) {
    const resp = await fetch('https://cdn.jsdelivr.net' + url.pathname + url.search, {cf:{cacheEverything:true, cacheTtl:86400}});
    const headers = new Headers(resp.headers);
    headers.set('Access-Control-Allow-Origin','*');
    headers.set('Cache-Control','public, max-age=86400');
    return new Response(resp.body, {status: resp.status, headers});
  }
  if (url.pathname.startsWith('/proxy/cdn/')) {
    const rest = url.pathname.slice('/proxy/cdn/'.length);
    const upstream = rest.startsWith('cdnjs/')
      ? 'https://cdnjs.cloudflare.com/' + rest.slice('cdnjs/'.length)
      : 'https://cdn.jsdelivr.net/' + rest;
    const resp = await fetch(upstream + url.search, {cf:{cacheEverything:true, cacheTtl:86400}});
    const headers = new Headers(resp.headers);
    headers.set('Access-Control-Allow-Origin','*');
    headers.set('Cache-Control','public, max-age=86400');
    headers.set('Cross-Origin-Resource-Policy','cross-origin');
    return new Response(resp.body, {status: resp.status, headers});
  }
  if (url.pathname.startsWith('/proxy/hf/')) {
    const upstream = 'https://hf-mirror.com/' + url.pathname.slice('/proxy/hf/'.length);
    const resp = await fetch(upstream + url.search, {cf:{cacheEverything:true, cacheTtl:86400}});
    const headers = new Headers(resp.headers);
    headers.set('Access-Control-Allow-Origin','*');
    headers.set('Cache-Control','public, max-age=86400');
    headers.set('Cross-Origin-Resource-Policy','cross-origin');
    return new Response(resp.body, {status: resp.status, headers});
  }
  if (url.pathname.startsWith('/api/clone-')) {
    if (!env.CLONE_PASSCODE || request.headers.get('X-Clone-Passcode') !== env.CLONE_PASSCODE)
      return Response.json({error:'unauthorized', message:'克隆功能需要访问验证码'}, {status:401});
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
  if (url.pathname === '/api/ip') {
    const q = (url.searchParams.get('q')||'').trim();
    const target = q || request.headers.get('CF-Connecting-IP') || '';
    let geo = null;
    try {
      const r = await fetch('http://ip-api.com/json/' + encodeURIComponent(target) +
        '?lang=zh-CN&fields=status,message,country,regionName,city,isp,org,as,asname,query,proxy,hosting,mobile,lat,lon,timezone');
      geo = await r.json();
    } catch(e) {}
    return Response.json({
      ip: target,
      self: !q,
      country: request.cf && request.cf.country,
      city: request.cf && request.cf.city,
      region: request.cf && request.cf.region,
      timezone: request.cf && request.cf.timezone,
      asn: request.cf && request.cf.asn,
      asOrganization: request.cf && request.cf.asOrganization,
      colo: request.cf && request.cf.colo,
      geo
    }, {headers:{'Cache-Control':'no-store'}});
  }
  if (url.pathname === '/api/copywriting' && request.method === 'POST') {
    if (!env.CLONE_PASSCODE || request.headers.get('X-Clone-Passcode') !== env.CLONE_PASSCODE)
      return Response.json({error:'unauthorized', message:'文案生成需要访问验证码'}, {status:401});
    if (!env.SILICONFLOW_API_KEY) return Response.json({error:'not_configured', message:'尚未配置密钥'}, {status:501});
    let body; try { body = await request.json(); } catch(e) { return Response.json({error:'bad_json'}, {status:400}); }
    const topic = (body.topic||'').trim().slice(0,500);
    if (!topic) return Response.json({error:'bad_topic', message:'请填写主题'}, {status:400});
    const kind = body.kind || 'titles';
    const prompts = {
      titles: '你是自媒体爆款标题专家。针对主题生成 10 个吸引点击但不标题党的中文标题，风格多样（数字型、悬念型、痛点型、反差型、教程型各至少1个），每个一行，不要编号外的解释。',
      script: '你是短视频口播稿作者。针对主题写一篇 60-90 秒口播稿：开头3秒钩子、中间干货分点、结尾互动引导，口语化，适合直接念。',
      tags: '你是自媒体运营。针对主题生成：1) 15个话题标签（#开头）2) 一段100字内的发布文案 3) 最佳发布时间建议。分三部分输出。',
      rewrite: '你是文案润色专家。把用户给的文案改写得更吸引人、更口语化，保留原意，给出3个版本，每个版本前标注风格。'
    };
    const r = await fetch('https://api.siliconflow.cn/v1/chat/completions', {method:'POST',
      headers:{Authorization:'Bearer '+env.SILICONFLOW_API_KEY,'Content-Type':'application/json'},
      body: JSON.stringify({model:'Qwen/Qwen2.5-7B-Instruct', temperature:0.85, max_tokens:1200,
        messages:[{role:'system',content:prompts[kind]||prompts.titles},{role:'user',content:'主题：'+topic}]})});
    const data = await r.json().catch(()=>({}));
    if (!r.ok) return Response.json({error:'llm_failed', message:(data.message||'生成失败')+''}, {status:502});
    const text = data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content || '';
    return Response.json({text});
  }
  if (url.pathname === '/api/mail/reply' && request.method === 'POST') {
    if (!env.CLONE_PASSCODE || request.headers.get('X-Clone-Passcode') !== env.CLONE_PASSCODE)
      return Response.json({error:'unauthorized', message:'回复邮件需要访问验证码'}, {status:401});
    if (!env.BREVO_API_KEY && !env.RESEND_API_KEY)
      return Response.json({error:'not_configured', message:'发信服务尚未配置，暂时不能回复'}, {status:501});
    let body; try { body = await request.json(); } catch(e) { return Response.json({error:'bad_json'}, {status:400}); }
    const from = (body.from||'').toLowerCase().trim();
    const toRaw = (body.to||'').trim();
    const toMatch = toRaw.match(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}/);
    if (!/^[a-z0-9._-]{2,64}@(19860213\\.xyz|19wu\\.eu\\.cc|aistore\\.eu\\.cc|cppm\\.qzz\\.io|docker\\.qzz\\.io|istoreos\\.eu\\.cc|linco\\.eu\\.cc|medsap\\.eu\\.cc|openal\\.qzz\\.io|rejoin\\.eu\\.cc|scm\\.qzz\\.io|solar\\.qzz\\.io)$/.test(from) || !toMatch || !body.text)
      return Response.json({error:'bad_params', message:'参数不正确'}, {status:400});
    const subject=(body.subject||'Re:').slice(0,200), text=String(body.text).slice(0,10000);
    if (env.BREVO_API_KEY) {
      const r = await fetch('https://api.brevo.com/v3/smtp/email', {method:'POST',
        headers:{'api-key':env.BREVO_API_KEY,'Content-Type':'application/json',Accept:'application/json'},
        body: JSON.stringify({sender:{email:from}, to:[{email:toMatch[0]}], subject, textContent:text})});
      const data = await r.json().catch(()=>({}));
      if (!r.ok) return Response.json({error:'send_failed', message:data.message||'发送失败'}, {status:502});
      return Response.json({ok:true, id:data.messageId});
    }
    if (!from.endsWith('@19860213.xyz')) return Response.json({error:'domain_not_verified', message:'该域名暂未开通发信，回复请切换到 19860213.xyz 邮箱'}, {status:400});
    const r = await fetch('https://api.resend.com/emails', {method:'POST',
      headers:{Authorization:'Bearer '+env.RESEND_API_KEY,'Content-Type':'application/json'},
      body: JSON.stringify({from, to:[toMatch[0]], subject, text})});
    const data = await r.json().catch(()=>({}));
    if (!r.ok) return Response.json({error:'send_failed', message:data.message||'发送失败'}, {status:502});
    return Response.json({ok:true, id:data.id});
  }
  if (url.pathname === '/api/mail') {
    const box = (url.searchParams.get('box')||'').toLowerCase().trim();
    if (!/^[a-z0-9._-]{3,64}@(19860213\\.xyz|19wu\\.eu\\.cc|aistore\\.eu\\.cc|cppm\\.qzz\\.io|docker\\.qzz\\.io|istoreos\\.eu\\.cc|linco\\.eu\\.cc|medsap\\.eu\\.cc|openal\\.qzz\\.io|rejoin\\.eu\\.cc|scm\\.qzz\\.io|solar\\.qzz\\.io)$/.test(box))
      return Response.json({error:'bad_box', message:'邮箱地址不正确'}, {status:400});
    if (!env.TEMP_MAIL) return Response.json({error:'not_configured'}, {status:501});
    if (request.method === 'POST') { // 清空
      const list = await env.TEMP_MAIL.list({prefix:'mail:'+box+':'});
      for (const k of list.keys) await env.TEMP_MAIL.delete(k.name);
      return Response.json({ok:true});
    }
    const list = await env.TEMP_MAIL.list({prefix:'mail:'+box+':'});
    const mails = [];
    for (const k of list.keys.slice(-30)) {
      const v = await env.TEMP_MAIL.get(k.name);
      if (v) { try { mails.push(JSON.parse(v)); } catch(e){} }
    }
    mails.sort((a,b)=>b.ts-a.ts);
    return Response.json({mails}, {headers:{'Cache-Control':'no-store'}});
  }
  if (url.pathname !== '/' && url.pathname !== '/index.html') return new Response('Not Found', {status:404});
  return new Response(await getHtml(), {headers: {'content-type':'text/html; charset=utf-8','cache-control':'public, max-age=300','x-content-type-options':'nosniff','referrer-policy':'strict-origin-when-cross-origin','cross-origin-opener-policy':'same-origin','cross-origin-embedder-policy':'credentialless'}});
},
async email(message, env) {
  try {
    if (!env.TEMP_MAIL) return;
    const to = (message.to||'').toLowerCase();
    const raw = await new Response(message.raw).text();
    const headerEnd = raw.indexOf('\\r\\n\\r\\n');
    const head = headerEnd >= 0 ? raw.slice(0, headerEnd) : raw.slice(0, 4000);
    let body = headerEnd >= 0 ? raw.slice(headerEnd + 4) : '';
    const getHeader = (name) => {
      const m = head.match(new RegExp('^' + name + ':\\s*(.+)$', 'mi'));
      return m ? m[1].trim() : '';
    };
    const decodeWords = (s) => s.replace(/=\\?([^?]+)\\?([BbQq])\\?([^?]*)\\?=/g, (m, cs, enc, txt) => {
      try {
        if (enc.toUpperCase() === 'B') {
          const bin = atob(txt); const bytes = Uint8Array.from(bin, c => c.charCodeAt(0));
          return new TextDecoder(cs).decode(bytes);
        }
        const qp = txt.replace(/_/g, ' ').replace(/=([0-9A-Fa-f]{2})/g, (x, h) => String.fromCharCode(parseInt(h, 16)));
        const bytes = Uint8Array.from(qp, c => c.charCodeAt(0));
        return new TextDecoder(cs).decode(bytes);
      } catch(e) { return txt; }
    });
    // 取 text/plain 部分（multipart 时截取）
    const plainIdx = body.search(/Content-Type:\\s*text\\/plain/i);
    if (plainIdx >= 0) {
      body = body.slice(plainIdx);
      const blank = body.indexOf('\\r\\n\\r\\n');
      if (blank >= 0) body = body.slice(blank + 4);
      const boundary = body.search(/\\r\\n--/);
      if (boundary >= 0) body = body.slice(0, boundary);
    }
    const cte = (head + body.slice(0,0)).match(/Content-Transfer-Encoding:\\s*(\\S+)/i);
    // 正文解码：base64 / quoted-printable 尽力而为
    const trimmed = body.trim();
    if (/^[A-Za-z0-9+/=\\r\\n]+$/.test(trimmed) && trimmed.length > 40 && !trimmed.includes(' ')) {
      try {
        const bin = atob(trimmed.replace(/\\s/g, ''));
        body = new TextDecoder('utf-8').decode(Uint8Array.from(bin, c => c.charCodeAt(0)));
      } catch(e) {}
    } else if (body.includes('=')) {
      try {
        const qp = body.replace(/=\\r\\n/g, '').replace(/=([0-9A-Fa-f]{2})/g, (x, h) => String.fromCharCode(parseInt(h, 16)));
        body = new TextDecoder('utf-8').decode(Uint8Array.from(qp, c => c.charCodeAt(0)));
      } catch(e) {}
    }
    body = body.replace(/<[^>]+>/g, ' ').replace(/[ \\t]+/g, ' ').replace(/\\n{3,}/g, '\\n\\n').trim().slice(0, 20000);
    const mail = {
      from: decodeWords(getHeader('From') || message.from || ''),
      subject: decodeWords(getHeader('Subject') || '(无主题)'),
      text: body,
      ts: Date.now()
    };
    const key = 'mail:' + to + ':' + mail.ts + ':' + Math.random().toString(36).slice(2, 8);
    await env.TEMP_MAIL.put(key, JSON.stringify(mail), {expirationTtl: 86400});
  } catch(e) { console.error('mail handler error', e); }
}
 };
""".replace('__GZ__', gz)
code = """
async () => {
  const worker = %s;
  const metadata = { main_module: "worker.js", compatibility_date: "2025-01-01", bindings: [{type:"kv_namespace", name:"TEMP_MAIL", namespace_id:"1f1a6d5f2676436a92c290013d218aac"}] };
  const form = new FormData();
  form.append("metadata", new Blob([JSON.stringify(metadata)], {type:"application/json"}));
  form.append("worker.js", new Blob([worker], {type:"application/javascript+module"}), "worker.js");
  const up = await cloudflare.request({method:"PUT", path:`/accounts/${accountId}/workers/scripts/ai-image-toolbox`, body:form});
  return {uploaded: up.success, modified_on: up.result && up.result.modified_on};
}
""" % json.dumps(worker)
r = subprocess.run(['/opt/hatch/bin/cloudflare', 'execute', '--arguments-json', json.dumps({"code": code})],
                   capture_output=True, text=True, timeout=120)
print(r.stdout[-800:]); print(r.stderr[-300:])
sys.exit(r.returncode)

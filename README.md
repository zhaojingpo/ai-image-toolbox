# AI 图像工具箱

免费、免登录、无广告的在线图片工具箱，全部在浏览器本地处理，图片不上传服务器。

**在线使用：[tool.19860213.xyz](https://tool.19860213.xyz)**（备用：[ai-image-toolbox.zhaojingpo-237.workers.dev](https://ai-image-toolbox.zhaojingpo-237.workers.dev)）

## 功能

| 工具 | 说明 |
| --- | --- |
| ✂️ AI 抠图 | 真 AI 神经网络（ISNet，浏览器本地运行，免 token）：极速版约 40MB / 精细版约 80MB，首次下载后缓存；另有智能边缘、纯色背景极速模式，橡皮擦修边，导出透明 PNG |
| 🔍 AI 超清 | 原尺寸 / 2 倍 / 4 倍 / 4K 分级放大 + 降噪 + 色彩增强 + 锐化 |
| 🪪 AI 证件照 | 一寸、二寸、签证、结婚证等 14 种标准尺寸，自动抠图换底色，6 寸打印排版 |
| 🗜️ AI 压缩 | 批量压缩，三档质量，WebP/JPG/PNG，ZIP 打包下载 |
| 🕰️ AI 修复 | 老照片一键修复、褪色去黄、黑白增强，滑杆微调 |
| 💧 AI 水印 | 批量加文字/Logo 水印（含全图平铺），涂抹去水印 |
| 📐 统一尺寸 | 批量改尺寸，等比留白 / 裁切填满 / 拉伸，ZIP 打包 |

## 特点

- **隐私优先**：纯静态页面，所有处理都在浏览器 Canvas 本地完成，服务器看不到任何图片
- **零追踪**：无统计/广告脚本，ZIP 打包本地实现；仅 AI 抠图首次使用时从 jsDelivr 下载模型文件到浏览器缓存
- **批量处理**：压缩、加水印、改尺寸支持多张批量 + ZIP 下载
- **多端可用**：响应式设计，支持拖放、点击选择、Ctrl+V 粘贴截图

## 本地运行

直接用浏览器打开 `public/index.html` 即可，或起一个静态服务器：

```bash
npx serve public
```

## 部署到 Cloudflare Workers

```bash
npm install
npx wrangler deploy
```

`wrangler.toml` 已配置静态资源目录 `public/`，Worker 入口 `src/index.js` 负责转发静态资源并附加安全响应头。

## 说明

抠图使用 @imgly/background-removal 的 ISNet 模型在浏览器本地推理（首次从 CDN 下载模型并缓存），不调用云端接口、无 token 成本；超清为本地分级放大 + 细节增强。页面文案对此有如实说明。

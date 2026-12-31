# AI 图像工具箱

免费、免登录、无广告的在线图片工具箱，全部在浏览器本地处理，图片不上传服务器。

**在线使用：[tool.19860213.xyz](https://tool.19860213.xyz)**（备用：[ai-image-toolbox.zhaojingpo-237.workers.dev](https://ai-image-toolbox.zhaojingpo-237.workers.dev)）

## 功能

| 工具 | 说明 |
| --- | --- |
| ✂️ AI 抠图 | 真 AI 神经网络（ISNet，浏览器本地运行，免 token）：极速版约 40MB / 精细版约 80MB，首次下载后缓存；另有智能边缘、纯色背景极速模式，橡皮擦修边，导出透明 PNG |
| 🔍 AI 超清 | 默认极速分级放大；真 AI 模式用 Swin2SR 本地超分（首次下载约 15MB） |
| 🪪 AI 证件照 | 一寸、二寸、签证、结婚证等 14 种标准尺寸；默认极速抠图换底，真 AI 模式用 ISNet（约 40MB，与抠图共用） |
| 🗜️ AI 压缩 | 批量压缩，三档质量，WebP/JPG/PNG，ZIP 打包下载 |
| 🕰️ AI 修复 | 默认极速一键修复；真 AI 模式叠加 Swin2SR 增强细节（约 15MB，与超清共用） |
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

所有工具默认极速模式（本地算法，秒出结果）；抠图/证件照/超清/修复可切换真 AI 模式，选中时会弹窗提醒模型下载大小等注意事项，确认后才下载。AI 模型（ISNet、Swin2SR）均在浏览器本地推理、缓存后离线可用，不调用云端接口、无 token 成本；压缩/改尺寸/水印为确定性算法，AI 无收益，故只有极速模式并在弹窗中说明。

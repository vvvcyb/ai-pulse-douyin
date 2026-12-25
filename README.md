# AI Pulse Douyin（海外科技推文转竖屏图文卡片工作台）

面向新媒体与内容运营团队的本地自动化素材生产工具：输入任意公开 X / Twitter 链接（或定时巡检科技领袖动态），自动完成 **免登录抓取真推文与真互动数据 → 合规安全门禁 → 多模型中文精翻与深度要点拆解 → Playwright 渲染 1080×1440 竖屏高清卡片（底部预留平台安全区） → 本地工作台人工微调重绘与一键复制文案**。

## 实机出图效果（Gemini 3.5 Flash Lite 真实生成）

<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/demo-karpathy.png" alt="长推文自动适配效果" width="100%" />
      <br /><sub>超长推文自动节选 + 紧凑防溢出（带真实 334.2 万浏览量与互动数）</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/demo-sama.png" alt="短推文实时出图效果" width="100%" />
      <br /><sub>短推文精翻 + 深度拆解（带真实 3378.5 万浏览量与互动数）</sub>
    </td>
  </tr>
</table>

---

## 核心特性

- **单条链接免登录直抓**：粘贴 `https://x.com/<user>/status/<id>`，直接拉取原文、发推时间与真实浏览/点赞/转发/收藏数；无真实数据时自动隐藏，不伪造假数字。
- **4 路模型无缝切换 + 自动容灾**：支持 **Google Gemini（免费层可用，内置多 Flash 模型 503 自动回退）**、**OpenAI 兼容 API**、**DeepSeek** 与 **本地 Ollama**；未配置有效额度时透明标注 `template_fallback`，不拿假模板冒充真翻译。
- **长短推文自适应防溢出**：超过一定长度的推文自动节选精华并切换紧凑布局，确保 1080×1440 画布内原文、中文精翻、01–03 深度详解与底部抖音防遮挡安全区全部完整可见（完整长译文保留在文案文件 `douyin_post.txt`）。
- **前置合规审查 + 本地可视化工作台**：内置政治与极限词拦截/清洗；FastAPI + Vue 3 工作台支持浏览器贴链接抓取、手动微调标题/译文/要点并秒级重绘成图、一键复制文案及可选飞书/企微 Webhook 推送。

---

## 快速开始

### 1. 安装依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 2. 配置模型（四选一）

```bash
cp .env.example .env
```

编辑 `.env`，按需填写任意一种模型配置：
- **Google Gemini（免费层起步）**：`LLM_PROVIDER=gemini`、`GEMINI_API_KEY=...`、`LLM_MODEL=gemini-3.5-flash-lite`
- **OpenAI 兼容接口**：`LLM_PROVIDER=openai_compatible`、`OPENAI_COMPATIBLE_BASE_URL`、`OPENAI_COMPATIBLE_API_KEY`
- **DeepSeek**：`LLM_PROVIDER=deepseek`、`DEEPSEEK_API_KEY=...`
- **本地 Ollama**：`LLM_PROVIDER=ollama`、`OLLAMA_MODEL=...`

### 3. 命令行一键抓链接出图

```bash
# 传入任意公开 X / Twitter 推文链接自动抓取出图
python generate.py --url "https://x.com/karpathy/status/1980397031542989305"

# 或手动指定作者与文本
python generate.py --author karpathy --text "Your tweet text here..."
```

### 4. 启动本地创作者工作台

```bash
python web_server.py
# 浏览器打开 http://127.0.0.1:8501
```

在工作台点「粘贴一条新推文出图」→ 粘贴 X 链接点「一键抓取」→ 生成后可在右侧实时修改文案并一键重绘卡片。

---

## 适用边界与说明

- 本仓库为**纯素材生产与人工审核工作台**，公开版不内置任何平台自动发布或绕过风控脚本，成图与文案请人工复核后自行发布。
- 公开单推抓取依赖 `api.fxtwitter.com`，批量巡检依赖公开 `syndication` / RSSHub；网络受限时可在 `.env` 配置 `OUTBOUND_PROXY`。
- 输出产物保存在本地 `output/<author_id>_<id>/`（含 `01_card.png`、`douyin_post.txt`、`data.json`）。

## License

[MIT License](LICENSE)

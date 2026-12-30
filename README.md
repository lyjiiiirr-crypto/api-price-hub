# API Price Hub

收集全网 API 中转站公开模型价格的 GitHub 工具。自动抓取各中转站公开的模型价格信息，按 **ASR / TTS / LLM / VL / 图片 / 视频 / Embedding / Rerank** 分类，并按价格排序，输出 JSON / CSV / Markdown 报告。

> 仅采集公开价格页面/接口，不需要 API Key。实际价格与计费以各站点为准。

## 功能

- 🌐 **多源采集**：内置 OpenRouter、SiliconFlow（硅基流动）、PPIO（派欧云）等公开价格源；支持扩展任意 OpenAI 兼容 / OneAPI-NewAPI 中转站
- 🗂 **自动分类**：按模型名/模态自动归类为 `ASR` / `TTS` / `LLM` / `VL` / `Image` / `Video` / `Embedding` / `Rerank`
- 💰 **表格排列与价格排序**：按分类列出模型，再按各供应商（站点）报价从低到高排序；另附「站点 × 分类」总览表
- 📄 **多格式输出**：生成 `prices.json`、`prices.csv`、`prices.md`
- 🧩 **易扩展**：新增一个中转站只需在配置里加一行

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 运行
python main.py -o output

# 3. 查看报告
cat output/prices.md
```

命令行参数：

```bash
python main.py --help

options:
  -o, --output-dir   输出目录（默认 output）
  -f, --format       输出格式：all/json/csv/markdown（默认 all）
  -v, --verbose      详细日志
```

## 输出示例

`output/prices.md` 会按分类生成表格，例如：

| # | 模型 | 来源 | 输入价 | 输出价 | 单位 | 上下文 |
|---:|---|---|---:|---:|---|---:|
| 1 | `deepseek/deepseek-chat`<br>DeepSeek Chat | [openrouter](https://openrouter.ai) | 0.14 | 0.28 | usd_per_1m_tokens | 65536 |

> 注意：不同模型计费单位不同（`usd_per_1m_tokens` / `usd_per_image` / `usd_per_minute` / `usd_per_second` / `usd_per_char` 等），对比时请看 `price_unit` 列。

## 添加新的中转站

大多数中转站基于 OneAPI/NewAPI，提供公开的 `/api/pricing` 接口。只需编辑 `api_price_hub/config.py`：

```python
OPENAI_LIKE_SOURCES = [
    {
        "name": "my-relay",              # 名称（用于报告展示）
        "site_url": "https://api.example.com",
        "pricing_url": "https://api.example.com/api/pricing",  # 可选
        "currency": "USD",               # USD 或 CNY
    },
]
```

如果某个站点有特殊的 API 结构，可以在 `api_price_hub/fetchers/` 下新增一个 fetcher（继承 `BaseFetcher`），然后在 `aggregator.py` 里注册。

## 项目结构

```
.
├── main.py                     # CLI 入口
├── requirements.txt
├── api_price_hub/
│   ├── config.py               # 数据源配置（在这里添加中转站）
│   ├── models.py               # 数据模型
│   ├── classifier.py           # 模型分类规则（ASR/TTS/LLM/VL/Image/Video...）
│   ├── aggregator.py           # 聚合与排序
│   ├── report.py               # JSON/CSV/Markdown 报告生成
│   └── fetchers/
│       ├── base.py             # Fetcher 基类
│       ├── openrouter.py       # OpenRouter
│       ├── siliconflow.py      # 硅基流动
│       ├── ppio.py             # PPIO 派欧云
│       └── openai_like.py      # 通用 OpenAI/OneAPI/NewAPI 适配器
└── .github/workflows/
    └── update-prices.yml       # 定时自动更新（GitHub Actions）
```

## GitHub Actions 自动更新

仓库内置了 workflow（`.github/workflows/update-prices.yml`），会定时抓取并把结果提交到 `output/` 目录。你也可以在 Actions 页面手动触发。

## 注意事项

- 各站点接口可能变动或有访问限制，抓取失败会被跳过并记录日志，不影响其他源。
- 价格单位不统一：token 类模型通常为 `USD/1M tokens`；图片按张、视频按秒/次、语音按分钟/字符等，请以 `price_unit` 为准。
- 本项目不代表任何站点的官方报价。

## License

MIT

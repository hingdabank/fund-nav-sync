# 基金与 ETF 净值自动同步（GitHub Actions）

每天北京时间 22:00（周一至周五）自动拉取场内 ETF 收盘价与场外基金最新单位净值，生成 `nav.csv` 和 `nav.json` 并提交回本仓库。

## 文件说明

- `funds.csv`：需要追踪的基金列表（`code` 为 6 位代码，`type` 填 `etf` 表示场内 ETF、`fund` 表示场外基金）。
- `fetch_nav.py`：拉取脚本（仅依赖 `requests`）。
- `.github/workflows/update_nav.yml`：GitHub Actions 定时任务配置。
- `nav.csv` / `nav.json`：自动生成的最新行情文件。

## 在表格中读取

将下方链接中的 `<你的用户名>` 和 `<仓库名>` 替换为实际值：

`https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/nav.csv`

- **Google 表格**：在单元格中输入 `=IMPORTDATA("https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/nav.csv")`
- **Excel（Windows / Mac）**：`数据` -> `获取数据` -> `自其他源` -> `从 Web`，粘贴上述链接，之后点“全部刷新”即可。

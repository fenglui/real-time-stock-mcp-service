# 实时股票分析 MCP 服务

---

这是一个实时股票数据服务的MCP服务器。它通过东方财富网和雪球网获取金融数据，并将这些数据以工具的形式暴露给支持MCP的Agent。

> **代码仓库：** https://github.com/fenglui/real-time-stock-mcp-service.git

- 免费获取数据（雪球接口需要登录 Cookie，可用 `scripts/refresh_cookies.py` 自动刷新）

## 功能特性

- 📊 查找股票
- 📈 K线数据查询（支持B股，H股，大盘，分时图）
- 📉 技术指标分析 （MA，MACD，BOLL，RSI等等）
- 💰 基本面数据分析（主营构成、经营范围等）
- 📊 财务分析（财务比率、业绩概况等）
- 💰 估值分析数据（市盈率、市净率等）
- 📈 市场行情跟踪（板块行情、同行对比、资金流向等）
- 🤖 智能点评和评分  

共36个MCP工具

## 使用方法

您可以通过以下2种方式使用本服务：

### 1. 本地stdio模式(安装软件包运行)

直接从本仓库安装（不要用 `uvx real-time-stock-mcp-service`，那会拉到 PyPI 上的旧版本，没有北交所支持和 `.env` 读取）：

```json
{
  "mcpServers": {
    "stock-mcp": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/fenglui/real-time-stock-mcp-service",
        "real-time-stock-mcp-service"
      ],
      "env": {}
    }
  }
}
```

> Cookie 不用写在这里。服务启动时会读取**源码目录的 `.env`**（见下文「Cookie 环境变量」），真实环境变量优先于 `.env`。`env` 里留空即可，填了反而会在 `.env` 更新后仍旧使用旧值。
>
> 用 uvx 安装（包不在本机仓库目录）时，`.env` 路径不在预期位置，请加一条 `"STOCK_MCP_ENV_FILE": "D:\\path\\to\\.env"` 指过来。

### 2. 本地stdio模式(源代码运行)

```json
{
  "mcpServers": {
    "stock-mcp": {
      "command": "path/to/python.exe",
      "args": ["-m", "stock_mcp"],
      "cwd": "path/to/real-time-stock-mcp-service",
      "env": {}
    }
  }
}
```

> **注意：** 将路径替换为你的实际项目路径。Cookie 同样不需要写在 `env`，交给 `.env` 管理。

### Cookie 环境变量

Cookie 只需放在**源码目录的 `.env`**（真实环境变量优先，`.env` 其次）。服务启动时自动读取，所以 `.env` 更新后不必改任何 MCP 配置。

| 环境变量 | 说明 |
|----------|------|
| `XUEQIU_COOKIE` | 雪球 Cookie，**必需**。未登录时接口直接返回 400 |
| `EASTMONEY_COOKIE` | 东方财富 Cookie，**建议保留**。风控收紧时无 Cookie 会被直接重置连接（实测带 Cookie 才返回数据）；整站 Cookie 过大也可能被重置，代码会自动改用无 Cookie 重试一次 |
| `LOG_LEVEL` | 可选，日志级别，默认 `INFO` |
| `STOCK_MCP_ENV_FILE` | 可选，显式指定 `.env` 路径（uvx 安装模式用；源码运行时无需设置） |

#### 自动刷新 Cookie（Windows + GeminiBrowser）

如果本机有已登录 eastmoney / xueqiu 的 Chromium 内核浏览器（本项目按 GeminiBrowser 验证），可以让脚本每天自动把最新 Cookie 写进 `.env`，不用再手动复制：

1. **首次**：不用手动配置。`scripts/refresh_cookies.py` 发现 9222 端口没在监听时，会自己带 `--remote-debugging-port=9222` 重启 GeminiBrowser（关掉当前窗口，用 `--restore-last-session` 恢复标签页），所以浏览器怎么启动的都行。
2. **抓取**：`python scripts/refresh_cookies.py`（加 `--dry-run` 只校验不写文件）。
3. **每日自动**：`scripts/refresh_cookies.bat` 由计划任务 `RefreshStockMcpCookies` 每天 09:10 调用，日志见 `logs/refresh_cookies.log`。

脚本会打开一个新标签分别访问两个站点、读取 Cookie、用它们真实请求一次接口校验，校验通过才覆盖 `.env`；浏览器没开或校验失败时保持原 Cookie 不动。

> MCP 服务只在启动时读取环境变量，Cookie 刷新后重启 MCP 服务即可生效。
> 计划任务默认「只在用户登录时运行」，注销状态下不会触发。

**手动获取（其它浏览器）：**

1. 浏览器登录 [eastmoney.com](https://www.eastmoney.com) 或 [xueqiu.com](https://xueqiu.com)
2. 打开开发者工具（F12）→ Network → 任意请求 → Request Headers
3. 复制 `Cookie` 字段的完整内容，写入 `.env`：`XUEQIU_COOKIE=xxx`（每行一个键）

> **安全提示：** `.env` 已加入 `.gitignore`，请勿把 Cookie 提交到 Git。


#### 视频教程参考：
- [火遍全网的MCP是什么？怎么用？如何自己开发一个MCP服务？一个视频带你入门！](https://www.bilibili.com/video/BV13R5EzbE6E/?spm_id_from=333.337.search-card.all.click&vd_source=08fc400fe0cfc7eaa723687b764b29f3)
- [Cherry Studio MCP 使用入门教程：从配置到使用](https://www.bilibili.com/video/BV1bkdAYTEYp/?spm_id_from=333.337.search-card.all.click&vd_source=08fc400fe0cfc7eaa723687b764b29f3)

## 核心设计

本项目采用**依赖注入**设计模式：

1. `crawler` 模块获取数据
2. `data_source_interface.py` 定义抽象数据源接口
3. `stock_data_source.py` 提供具体实现
4. 各工具模块通过依赖注入获取数据源实例

这种设计使得：
- ✅ 易于扩展新功能
- ✅ 可以轻松切换不同数据源
- ✅ 便于单元测试
- ✅ 代码解耦，维护性强

## 工具模块

项目包含36个MCP工具，按领域分模块：

- `search.py` - 股票搜索和交易日信息
- `real_time_data.py` - 实时股票行情数据
- `kline_data.py` - K线数据和技术指标
- `fundamental.py` - 基本面数据（主营构成、经营范围等）
- `valuation.py` - 估值分析数据（市盈率、市净率等）
- `financial_analysis.py` - 财务分析数据（财务比率、业绩概况等）
- `market.py` - 市场行情数据（板块行情、资金流向等）
- `smart_review.py` - 智能点评和评分


## 开发指南

详情请查看[开发指南](DEVELOPMENT.md)  

## 注意事项

⚠️ **重要提醒**：
1. 本服务提供的数据仅供参考，不构成投资建议
2. 仅允许个人学习、研究、使用，禁止用于商业用途。严禁滥用！
3. 请遵守数据使用协议和相关法律法规

## 开源协议

[MIT License](LICENSE)

## 贡献

欢迎提交 Issue 和 Pull Request！

## 联系方式

如有问题，请提交 Issue 或联系项目开发者。  
求一个star，感激不尽！
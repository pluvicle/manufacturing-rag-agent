# 技术与验收记录

返回 [项目 README](../README.md)。以下命令从项目根目录运行，实测数据均为模拟业务数据。

## 验证 Gemini API

在项目根目录的 `.env` 中填写 Google AI Studio 的 `GEMINI_API_KEY`。如果该文件不存在，在 WSL Bash 中运行 `cp -n .env.example .env`。保存后运行 `uv run --locked python check_gemini.py`，预期返回模型名和 OK。已依据用户终端截图确认真实文本请求通过。已用 `uv run --locked python check_gemini.py --tool` 实测工具调用及工具结果回传。

## 文档加载与分片

在 WSL Bash 中运行 `uv run --locked python documents.py`。已用两份模拟 Markdown 文档生成四个分片。每个分片最多 320 字符，保留来源文件、章节和序号。

## 知识召回

在 WSL Bash 中运行 `uv run --locked python retrieve.py 'E17 异常振动时应该记录什么？' --top-k 1`。首次查询将 ChromaDB 索引写入本地 `.chroma/`，后续进程复用文档向量，使用余弦距离检索并打印来源。按分片内容、来源、模型和索引版本生成索引标识。分片变化时会切到对应索引。旧索引仍留在本地。已用 E17 异常与抽检不合格两个问题验证首条结果。检索结果已接入 Gemini 问答。

## 带来源的问答

在 WSL Bash 中运行 `uv run --locked python ask.py 'E17 出现异常振动时，应记录什么？'`。已实测 E17 问题返回正确细节和来源，知识库外的问题返回拒答提示。当前拒答由提示词引导。

持久化验收覆盖跨进程复用、更新文档后迁移到新索引，以及删除全部文档后返回空结果。真实 Gemini 问答验证了三条库内问题的答案和来源，以及两条缺乏依据问题的拒答，五条均通过。

## 重排

问答先从 ChromaDB 召回最多 10 段，再用 FastEmbed 的 `BAAI/bge-reranker-base` 对问题和每段正文打分，取前 3 段交给 Gemini。第一次运行会下载约 1 GB 的重排模型，之后使用本地缓存。用 `uv run --locked python retrieve.py 'E17 异常振动时要记录哪两项信息？' --rerank` 查看重排结果。省略 `--rerank` 可查看原始召回顺序。

实测 3 个库内问题，Top-1 命中从 3/3 到 3/3，3 个问题的候选顺序发生变化。另复测了两个带来源的回答和两个拒答，均通过。该结果只覆盖模拟知识库的样例。

## Text-to-SQL 数据与验收基准

在项目的 WSL Bash 中运行 `uv run --locked python init_business_db.py`，创建或复用 `business.sqlite3` 并以只读连接运行 8 条验收查询。数据库由 `business_fixture.sql` 生成。业务口径见 [业务字典](../business_dictionary.md)，已知答案见 `sql_reference.py`。

实测 E17 在 2026 年 11 月发生 3 次故障，同月收到 2 条报修。E17 抽检不合格率为 2/25，即 8%，直接平均各次抽检比率则会得到 13.33%。已覆盖零故障设备、无抽检和不存在的设备。查询计划会返回可核对的统计意图和 SQL，执行后的实际结果交给 Gemini 用自然语言解释。

### 运行自然语言查询

在项目的 WSL Bash 中运行：

```bash
uv run --locked python ask_sql.py '2026 年 11 月 E17 实际发生多少次故障？'
uv run --locked python ask_sql.py '2026 年 11 月 E17 的抽检不合格率是多少？' --inspect
```

`--inspect` 同时输出统计口径、执行的 SQL、原始结果和自然语言回答。SQLGlot 校验单条 SELECT，SQLite 以只读模式连接并限制表、列和函数。每次最多返回 50 行。仅指定月份时先追问年份。

六条端到端用例已通过，覆盖故障次数、不合格率、零故障、无抽检、设备不存在和年份澄清。另离线验证了普通 SELECT、COUNT(*) 和拒绝写操作、多语句、未知字段及系统表。留出问题对照见下节。

### Text-to-SQL 留出问题对照

运行 `uv run --locked python evaluate_text_sql.py`。使用同一个 Gemini 模型、SQLite 数据、只读执行和自然语言解释逻辑。基础版只提供表结构，增强版提供业务字典并提前澄清缺少年份的月份。6 道题未用来修改前面的提示词，4 道比对查询结果，2 道比对处理方式。

| 留出问题 | 基础版 | 增强版 |
| --- | --- | --- |
| E17 在 2026 年 12 月实际坏了几回 | 正确，1 次 | 正确，1 次 |
| E17 在 2026 年 12 月收到几条故障报修 | 错用故障发生时间，1 条 | 使用报修时间，3 条 |
| E17 在 2026 年 11 月 30 日当天发生几次故障 | 正确，1 次 | 正确，1 次 |
| 2026 年 11 月全厂抽检统计 | 正确，2/30，约 6.67% | 正确，2/30，约 6.67% |
| E18 在 12 月发生几次故障 | 自行补了 2026 年 | 先追问年份 |
| 2026 年 11 月 E17 的实际产量 | 查询计划 JSON 解析失败 | 明确说明库中没有实际产量字段 |

本次基础版 3/6，增强版首次 4 道通过、2 道遇到 Gemini HTTP 503/429。定向补测后增强版 6/6。可查询的四道题中，增强版的自然语言回答都保留了被检查的关键数值。样本小、只有一轮加定向补测，不能据此估计真实业务准确率。业务字典和年份规则作为一组比较，未单独测量两者的贡献。RAG 和 Text-to-SQL 已注册为 Gemini 可调用的两个业务工具。

## Agent 联合问答

在项目的 WSL Bash 中运行：

```bash
uv run --locked python ask_agent.py 'E17 在 2026 年 11 月坏了几次？如果出现异常振动，应该记录什么？'
```

Gemini 用 Function Calling 选择 `query_database` 或 `search_knowledge`。程序校验参数、执行工具、回传结果，再由 Gemini 用大白话合并答案。每个问题最多执行 4 次工具调用。加 `--inspect` 可以查看调用顺序、传参、实际 SQL、查询结果和引用片段。

三条真实用例通过，分别只查库、只查文档以及组合两种工具。混合问题查得 E17 故障 3 次，并依据维护文档解释异常时要记录出现时间和观察到的现象。离线验证还覆盖了未知工具、空参数、多轮回传及调用上限。同一问答入口已接入 FastAPI 的 `POST /chat`。

## FastAPI 接口

在项目的 WSL Bash 中启动本地服务：

```bash
uv run --locked uvicorn api:app --host 127.0.0.1 --port 8000
```

打开 `http://localhost:8000/docs` 可在 Swagger 中试用 `POST /chat`。请求体只需提供 `question` 字段：

```json
{"question":"E17 在 2026 年 11 月坏了几次？如果出现异常振动，应该记录什么？"}
```

成功响应包含 `answer` 和 `sources`，每条来源含引用编号、文件名和章节。终端入口的 `--inspect` 仍可用于查看内部工具调用和 SQL。`GET /health` 用于确认 HTTP 进程可达。空问题、缺少问题或超长问题返回 422；缺少密钥返回 503，上游超时返回 504。

已通过本机真实 HTTP 验证健康检查、Swagger、输入校验和混合问答。混合问题返回 HTTP 200，从 SQLite 取到 3 次故障并引用 E17 维护文档。缺密钥和上游超时用离线模拟验证。

## 回归测试

在项目的 WSL Bash 中运行离线测试：

```bash
uv run --locked python -m pytest -q
```

离线测试使用临时 SQLite 和 ChromaDB，以及模型替身，覆盖分片与索引更新、重排、固定 SQL 基准与只读约束、多工具调度和 HTTP 请求及响应。默认不会使用 Gemini 凭证或联网下载模型。

使用项目本地的 Gemini 凭证单独运行真实混合问答：

```bash
RUN_GEMINI_TESTS=1 uv run --locked python -m pytest -q tests/test_api.py -k live_gemini
```

本次离线运行通过 26 项，按设计跳过真实 Gemini 用例。真实混合问答另行运行并通过。其余 Text-to-SQL 留出问题仍用 `evaluate_text_sql.py` 评估。

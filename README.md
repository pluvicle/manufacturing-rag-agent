# 制造业设备运维智能问答系统

输入设备编号和问题，即可查询故障记录、检索维护规程，并查看规程出处。这个项目模拟制造现场的两项日常任务：运维主管核对设备故障次数，值班员查阅异常处理要求。台账和规程均为模拟数据。

## 功能

- 查询设备在指定时间内的故障次数，区分故障发生时间和报修时间。
- 查询设备维护规程，查看引用的文档名和章节。
- 缺少年份时提示补充查询条件。

## 技术栈

FastAPI 提供问答接口。Gemini 调用工具，通过只读 SQLite 查询故障台账，或通过 ChromaDB 检索并重排维护文档。

## 本地试用

项目在 **WSL Ubuntu** 下验证，使用 Python 3.12 和 uv。获取项目后，在 **WSL Ubuntu 终端**进入项目根目录运行：

```bash
uv sync --locked
uv run --locked python init_business_db.py
cp -n .env.example .env
```

在 `.env` 中填入 `GEMINI_API_KEY`。首次检索规程时可能需要下载检索模型。

```bash
uv run --locked --offline uvicorn api:app --host 127.0.0.1 --port 8001
```

服务启动后，打开[问答首页](http://127.0.0.1:8001/)并点击一个示例问题。开发调试可以使用 [API 联调页](http://127.0.0.1:8001/playground)或 [Swagger 接口文档](http://127.0.0.1:8001/docs)。

## 测试与项目资料

```bash
uv run --locked --offline python -m pytest -q
```

- [网页验收清单](docs/web-acceptance.md)
- [技术验证与 SQL 基准](docs/validation.md)
- [模拟业务字典](business_dictionary.md)

RAG 流程参考了 MarkTechStation 的教程。 [参考教程](https://github.com/MarkTechStation/VideoCode/tree/main/%E4%BD%BF%E7%94%A8Python%E6%9E%84%E5%BB%BARAG%E7%B3%BB%E7%BB%9F/rag)

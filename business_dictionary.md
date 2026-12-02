# 模拟制造业业务字典

所有记录均为虚构。时间统一采用 Asia/Shanghai 本地时间，存为 ISO 格式文本。日期范围采用左闭右开区间，例如 2026 年 11 月为 `2026-11-01 <= 时间 < 2026-12-01`。相对日期以应用传入的当前日期为准。只说月份且缺少年份时先澄清。

| 表 | 每行含义 | 字段与关系 |
| --- | --- | --- |
| `equipment` | 一台设备 | `equipment_id` 主键，`name` 设备名，`line` 所属产线 |
| `fault_records` | 一次故障事件 | `fault_id` 主键，`equipment_id` 关联设备，`occurred_at` 发生时间，`reported_at` 报修时间，`category` 故障类别，`status` 为 `open` 或 `closed` |
| `production_orders` | 一张生产订单 | `order_id` 主键，`equipment_id` 关联设备，`product` 产品名，`planned_units` 计划件数，`status` 为 `planned`、`in_progress` 或 `completed` |
| `quality_inspections` | 一次抽检，同一订单可有多次 | `inspection_id` 主键，`order_id` 关联生产订单，`inspected_at` 抽检时间，`sample_size` 抽检件数，`defective_units` 抽检不合格件数 |

- 故障次数按 `occurred_at` 计数，一条故障记录计一次。明确问报修量时使用 `reported_at`。展示包括无故障设备的统计时保留零条设备。
- 计划件数按生产订单汇总。同一订单的多次抽检不应重复累计该订单的计划件数。数据中没有实际产量字段。
- 抽检不合格率按 `inspected_at` 筛选，计算不合格件数之和除以抽检件数之和。无抽检时返回暂无数据，有抽检且无不合格时才返回 0%。
- 先区分设备不存在与设备存在但无匹配记录。查询失败也有独立状态。
- 最终答案用大白话说明查询结果和统计口径。数值、时间范围和单位来自已确认的查询意图及实际返回的数据。
- `sql_reference.py` 放的是已知答案的验收题。提示词示例另行编写，避免直接复用这些题目。

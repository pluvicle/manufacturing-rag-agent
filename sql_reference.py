"""Human-checked SQL and expected rows for the simulated fixture."""
NOVEMBER = ("2026-11-01", "2026-12-01")

REFERENCE_QUERIES = (
    (
        "2026 年 11 月 E17 实际发生多少次故障？",
        """SELECT COUNT(*) FROM fault_records WHERE equipment_id = ?
        AND occurred_at >= ? AND occurred_at < ?""",
        ("E17", *NOVEMBER),
        [(3,)],
    ),
    (
        "2026 年 11 月 E17 发生的故障分别在哪些月份报修？",
        """SELECT substr(reported_at, 1, 7), COUNT(*) FROM fault_records
        WHERE equipment_id = ? AND occurred_at >= ? AND occurred_at < ?
        GROUP BY substr(reported_at, 1, 7) ORDER BY 1""",
        ("E17", *NOVEMBER),
        [("2026-11", 1), ("2026-12", 2)],
    ),
    (
        "E17 在 2026 年 11 月发生的振动故障有几次？",
        """SELECT COUNT(*) FROM fault_records WHERE equipment_id = ?
        AND category = ? AND occurred_at >= ? AND occurred_at < ?""",
        ("E17", "振动", *NOVEMBER),
        [(2,)],
    ),
    (
        "2026 年 11 月各设备发生多少次故障？包括零故障设备。",
        """SELECT e.equipment_id, COUNT(f.fault_id) FROM equipment AS e
        LEFT JOIN fault_records AS f ON f.equipment_id = e.equipment_id
        AND f.occurred_at >= ? AND f.occurred_at < ?
        GROUP BY e.equipment_id ORDER BY e.equipment_id""",
        NOVEMBER,
        [("E17", 3), ("E18", 1), ("E21", 1), ("E30", 0)],
    ),
    (
        "E17 的已完工订单一共有多少计划件数？",
        "SELECT SUM(planned_units) FROM production_orders WHERE equipment_id = ? AND status = ?",
        ("E17", "completed"),
        [(200,)],
    ),
    (
        "2026 年 11 月 E17 的抽检不合格率是多少？",
        """SELECT SUM(q.defective_units), SUM(q.sample_size),
        100.0 * SUM(q.defective_units) / NULLIF(SUM(q.sample_size), 0)
        FROM quality_inspections AS q JOIN production_orders AS o ON q.order_id = o.order_id
        WHERE o.equipment_id = ? AND q.inspected_at >= ? AND q.inspected_at < ?""",
        ("E17", *NOVEMBER),
        [(2, 25, 8.0)],
    ),
    (
        "备用设备 E30 的 2026 年 11 月抽检不合格率是多少？",
        """SELECT 100.0 * SUM(q.defective_units) / NULLIF(SUM(q.sample_size), 0)
        FROM quality_inspections AS q JOIN production_orders AS o ON q.order_id = o.order_id
        WHERE o.equipment_id = ? AND q.inspected_at >= ? AND q.inspected_at < ?""",
        ("E30", *NOVEMBER),
        [(None,)],
    ),
    (
        "设备 E99 存在吗？",
        "SELECT EXISTS (SELECT 1 FROM equipment WHERE equipment_id = ?)",
        ("E99",),
        [(0,)],
    ),
)

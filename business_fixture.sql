CREATE TABLE equipment (
    equipment_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    line TEXT NOT NULL
);

CREATE TABLE fault_records (
    fault_id INTEGER PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(equipment_id),
    occurred_at TEXT NOT NULL,
    reported_at TEXT NOT NULL CHECK (reported_at >= occurred_at),
    category TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'closed'))
);

CREATE TABLE production_orders (
    order_id TEXT PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(equipment_id),
    product TEXT NOT NULL,
    planned_units INTEGER NOT NULL CHECK (planned_units > 0),
    status TEXT NOT NULL CHECK (status IN ('planned', 'in_progress', 'completed'))
);

CREATE TABLE quality_inspections (
    inspection_id INTEGER PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES production_orders(order_id),
    inspected_at TEXT NOT NULL,
    sample_size INTEGER NOT NULL CHECK (sample_size > 0),
    defective_units INTEGER NOT NULL CHECK (defective_units BETWEEN 0 AND sample_size)
);

INSERT INTO equipment VALUES
    ('E17', '装配机', '装配一线'),
    ('E18', '拧紧机', '装配一线'),
    ('E21', '尺寸检测台', '检验线'),
    ('E30', '备用装配机', '装配二线');

INSERT INTO fault_records VALUES
    (1, 'E17', '2026-10-31 23:50:00', '2026-11-01 00:10:00', '振动', 'closed'),
    (2, 'E17', '2026-11-01 00:00:00', '2026-11-01 00:20:00', '振动', 'closed'),
    (3, 'E17', '2026-11-12 10:00:00', '2026-12-02 10:15:00', '温度异常', 'closed'),
    (4, 'E17', '2026-11-30 23:50:00', '2026-12-01 00:10:00', '振动', 'open'),
    (5, 'E17', '2026-12-01 00:00:00', '2026-12-01 00:15:00', '振动', 'open'),
    (6, 'E18', '2026-11-12 10:00:00', '2026-11-12 11:00:00', '拧紧异常', 'closed'),
    (7, 'E21', '2026-11-19 09:30:00', '2026-11-19 09:45:00', '检测异常', 'open');

INSERT INTO production_orders VALUES
    ('MO-101', 'E17', '支架', 120, 'completed'),
    ('MO-102', 'E17', '支架', 80, 'completed'),
    ('MO-103', 'E18', '外壳', 90, 'in_progress'),
    ('MO-104', 'E30', '盖板', 60, 'planned');

INSERT INTO quality_inspections VALUES
    (1, 'MO-101', '2026-11-05 11:00:00', 5, 1),
    (2, 'MO-101', '2026-11-06 10:00:00', 15, 0),
    (3, 'MO-102', '2026-11-20 14:00:00', 5, 1),
    (4, 'MO-103', '2026-11-22 13:00:00', 5, 0),
    (5, 'MO-102', '2026-12-01 00:00:00', 5, 2);

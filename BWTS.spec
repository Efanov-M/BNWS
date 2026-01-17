# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['sobv/main_app.py'],
    pathex=[],
    binaries=[],
    datas=[
        ("data", "data"),
    ],
    hiddenimports=[
        "sobv.admin_delete_rows",
        "sobv.admin_tools",
        "sobv.calc_cycles",
        "sobv.deduplicate_work_sessions",
        "sobv.fill_bwts_ballast_intake",
        "sobv.fill_locations",
        "sobv.generate_bwts_operation_report",
        "sobv.generate_bwts_report",
        "sobv.gui_fill_bwts_template",
        "sobv.import_alarms",
        "sobv.import_cycle",
        "sobv.import_flow",
        "sobv.main_app",
        "sobv.parse_flow_d",
        "sobv.parse_flow_stats",
        "sobv.print_alarm_59",
        "sobv.print_bwts_report",
        "sobv.select_bwts_operation",
        "sobv.sync_raw_to_app",
        "sobv.view_ballast_db",
        # ВАЖНО: reportlab
        "reportlab",
        "reportlab.lib",
        "reportlab.pdfgen",
        "reportlab.lib.pagesizes",
    ],
    hookspath=[],
    runtime_hooks=['runtime_prepare_data.py'],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='BWTS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name='BWTS',
)

# Этот блок нужен ТОЛЬКО для macOS
app = BUNDLE(
    coll,
    name='BWTS.app',
)

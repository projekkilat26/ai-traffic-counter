import csv
import os
import tempfile
from collections import OrderedDict
from datetime import datetime
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.categories import CATEGORIES


def compute_density_intervals(log_events: List[dict], start_clock_sec: int, video_duration_sec: float):
    """Kelompokkan kepadatan kendaraan ke interval waktu (per jam jika >= 1 jam, atau per 5/10 menit)."""
    if video_duration_sec >= 3600:
        bucket_sec = 3600
        interval_label = "Per Jam"
    elif video_duration_sec >= 600:
        bucket_sec = 300
        interval_label = "Per 5 Menit"
    else:
        bucket_sec = 60
        interval_label = "Per Menit"

    buckets = OrderedDict()
    max_sec = max(int(video_duration_sec), max((int(ev.get("video_sec", 0)) for ev in log_events), default=0))
    num_buckets = max(1, (max_sec // bucket_sec) + 1)

    for b in range(num_buckets):
        c_start = (start_clock_sec + b * bucket_sec) % 86400
        c_end = (start_clock_sec + (b + 1) * bucket_sec) % 86400
        sh, sm = divmod(c_start // 60, 60)
        eh, em = divmod(c_end // 60, 60)
        label = f"{sh:02d}:{sm:02d} - {eh:02d}:{em:02d}"
        buckets[b] = {"label": label, "count": 0}

    for ev in log_events:
        b = int(ev.get("video_sec", 0)) // bucket_sec
        if b in buckets:
            buckets[b]["count"] += 1

    rows = [(v["label"], v["count"]) for v in buckets.values()]
    return interval_label, rows


def export_csv(path: str, zones: list, zone_counts: Dict[int, Dict[str, int]], log_events: List[dict]):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["RINGKASAN PER ZONA"])
        writer.writerow(["Zona", "Arah"] + CATEGORIES + ["Total"])
        for z in zones:
            cmap = (zone_counts.get(z.id) or zone_counts.get(str(z.id), {}))
            vals = [cmap.get(c, 0) for c in CATEGORIES]
            writer.writerow([z.name, z.direction] + vals + [sum(vals)])
        writer.writerow([])
        writer.writerow(["LOG DETAIL KENDARAAN"])
        writer.writerow(["Waktu Video", "Jam CCTV", "Zona", "Arah Zona", "Kategori", "ID Objek"])
        for ev in log_events:
            writer.writerow([
                ev["Waktu Video"],
                ev.get("Jam CCTV", "-"),
                ev["Zona"],
                ev["Arah Zona"],
                ev["Kategori"],
                ev["ID Objek"],
            ])


def export_excel(
    path: str,
    video_name: str,
    video_duration_str: str,
    process_duration_str: str,
    zones: list,
    zone_counts: Dict[int, Dict[str, int]],
    log_events: List[dict],
    start_clock_sec: int,
    video_duration_sec: float,
):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Ringkasan & Grafik"

    thin = Side(border_style="thin", color="CBD5E1")
    border_all = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor="1E293B")
    sub_fill = PatternFill("solid", fgColor="F1F5F9")
    tot_fill = PatternFill("solid", fgColor="E2E8F0")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=11, bold=True, color="0F172A")

    ws.merge_cells("A1:E1")
    ws["A1"] = "LAPORAN ANALISIS LALU LINTAS CCTV (AI TRAFFIC COUNTER)"
    ws["A1"].font = Font(name="Calibri", size=14, bold=True, color="0F172A")
    ws["A1"].alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 26

    meta_rows = [
        ("Nama File Video", video_name),
        ("Tanggal Laporan", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        ("Durasi Video Dihitung", video_duration_str),
        ("Durasi Proses AI", process_duration_str),
    ]
    for idx, (k, v) in enumerate(meta_rows, start=2):
        ws.cell(row=idx, column=1, value=k).font = bold_font
        ws.cell(row=idx, column=2, value=v)

    # Tabel Ringkasan Per Zona
    start_row = 7
    ws.cell(row=start_row, column=1, value="RINGKASAN JUMLAH KENDARAAN PER ZONA").font = bold_font
    hdr_row = start_row + 1
    headers = ["Kategori"] + [f"{z.name} ({z.direction})" for z in zones] + ["Total"]
    for c_idx, h_text in enumerate(headers, start=1):
        cell = ws.cell(row=hdr_row, column=c_idx, value=h_text)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center" if c_idx > 1 else "left", vertical="center")
        cell.border = border_all

    for r_off, cat in enumerate(CATEGORIES, start=1):
        r = hdr_row + r_off
        c0 = ws.cell(row=r, column=1, value=cat)
        c0.border = border_all
        if r_off % 2 == 0:
            c0.fill = sub_fill
        row_total = 0
        for z_idx, z in enumerate(zones, start=2):
            val = (zone_counts.get(z.id) or zone_counts.get(str(z.id), {})).get(cat, 0)
            row_total += val
            c = ws.cell(row=r, column=z_idx, value=val)
            c.alignment = Alignment(horizontal="right")
            c.border = border_all
            if r_off % 2 == 0:
                c.fill = sub_fill
        ct = ws.cell(row=r, column=len(headers), value=row_total)
        ct.alignment = Alignment(horizontal="right")
        ct.font = bold_font
        ct.border = border_all

    tot_r = hdr_row + len(CATEGORIES) + 1
    ws.cell(row=tot_r, column=1, value="TOTAL").font = bold_font
    ws.cell(row=tot_r, column=1).fill = tot_fill
    ws.cell(row=tot_r, column=1).border = border_all
    grand = 0
    for z_idx, z in enumerate(zones, start=2):
        ztot = sum((zone_counts.get(z.id) or zone_counts.get(str(z.id), {})).get(c, 0) for c in CATEGORIES)
        grand += ztot
        c = ws.cell(row=tot_r, column=z_idx, value=ztot)
        c.font = bold_font
        c.fill = tot_fill
        c.alignment = Alignment(horizontal="right")
        c.border = border_all
    cg = ws.cell(row=tot_r, column=len(headers), value=grand)
    cg.font = bold_font
    cg.fill = tot_fill
    cg.alignment = Alignment(horizontal="right")
    cg.border = border_all

    # Tabel & Bar Chart Kepadatan per Interval Waktu
    interval_label, density_rows = compute_density_intervals(log_events, start_clock_sec, video_duration_sec)
    d_start = tot_r + 3
    ws.cell(row=d_start, column=1, value=f"TREN KEPADATAN KENDARAAN ({interval_label.upper()})").font = bold_font
    d_hdr = d_start + 1
    for ci, title in enumerate(["Interval Waktu", "Jumlah Kendaraan"], start=1):
        cell = ws.cell(row=d_hdr, column=ci, value=title)
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.border = border_all

    for i, (lbl, cnt) in enumerate(density_rows, start=1):
        rr = d_hdr + i
        c1 = ws.cell(row=rr, column=1, value=lbl)
        c2 = ws.cell(row=rr, column=2, value=cnt)
        c1.border = border_all
        c2.border = border_all
        c2.alignment = Alignment(horizontal="right")

    chart = BarChart()
    chart.type = "col"
    chart.style = 10
    chart.title = f"Kepadatan Kendaraan ({interval_label})"
    chart.y_axis.title = "Jumlah Kendaraan"
    chart.x_axis.title = "Interval Waktu"
    data_ref = Reference(ws, min_col=2, min_row=d_hdr, max_row=d_hdr + len(density_rows))
    cats_ref = Reference(ws, min_col=1, min_row=d_hdr + 1, max_row=d_hdr + len(density_rows))
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)
    chart.legend = None
    chart.width = 16
    chart.height = 9
    ws.add_chart(chart, f"D{d_start}")

    for col in ws.columns:
        col_letter = openpyxl.utils.get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = 22

    # Sheet Log Kendaraan
    ws_log = wb.create_sheet("Log Kendaraan")
    log_headers = ["Waktu Video", "Jam CCTV", "Zona", "Arah Zona", "Kategori", "ID Objek"]
    for ci, lh in enumerate(log_headers, start=1):
        c = ws_log.cell(row=1, column=ci, value=lh)
        c.fill = hdr_fill
        c.font = hdr_font
        c.border = border_all
    for ri, ev in enumerate(log_events, start=2):
        vals = [
            ev["Waktu Video"],
            ev.get("Jam CCTV", "-"),
            ev["Zona"],
            ev["Arah Zona"],
            ev["Kategori"],
            ev["ID Objek"],
        ]
        for ci, val in enumerate(vals, start=1):
            c = ws_log.cell(row=ri, column=ci, value=val)
            c.border = border_all
    for col in ws_log.columns:
        ws_log.column_dimensions[openpyxl.utils.get_column_letter(col[0].column)].width = 18

    wb.save(path)


def export_pdf(
    path: str,
    video_name: str,
    video_duration_str: str,
    process_duration_str: str,
    zones: list,
    zone_counts: Dict[int, Dict[str, int]],
    log_events: List[dict],
    start_clock_sec: int,
    video_duration_sec: float,
):
    interval_label, density_rows = compute_density_intervals(log_events, start_clock_sec, video_duration_sec)

    # Render bar chart PNG menggunakan matplotlib
    tmp_chart = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp_chart.close()
    try:
        fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=160)
        labels = [r[0] for r in density_rows]
        values = [r[1] for r in density_rows]
        bars = ax.bar(labels, values, color="#2563EB", edgecolor="#1E40AF", width=0.55)
        ax.set_title(f"Grafik Kepadatan Kendaraan ({interval_label})", fontsize=11, fontweight="bold", pad=10)
        ax.set_ylabel("Jumlah Kendaraan", fontsize=9)
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        ax.set_axisbelow(True)
        plt.xticks(rotation=25, ha="right", fontsize=8)
        plt.yticks(fontsize=8)
        for bar in bars:
            h = bar.get_height()
            ax.annotate(
                f"{int(h)}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
                fontweight="bold",
            )
        plt.tight_layout()
        fig.savefig(tmp_chart.name, dpi=160)
        plt.close(fig)

        doc = SimpleDocTemplate(
            path,
            pagesize=A4,
            leftMargin=16 * mm,
            rightMargin=16 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontSize=15,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=4,
        )
        h2_style = ParagraphStyle(
            "SectionH2",
            parent=styles["Heading2"],
            fontSize=11,
            textColor=colors.HexColor("#1E293B"),
            spaceBefore=10,
            spaceAfter=6,
        )
        normal_style = styles["Normal"]

        elements = []
        elements.append(Paragraph("LAPORAN ANALISIS LALU LINTAS CCTV", title_style))
        elements.append(Paragraph("Dihasilkan oleh AI Traffic Counter Desktop", ParagraphStyle("Sub", parent=normal_style, textColor=colors.HexColor("#64748B"), fontSize=9)))
        elements.append(Spacer(1, 8))

        meta_data = [
            ["Nama File Video", video_name],
            ["Tanggal Laporan", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
            ["Durasi Video Dihitung", video_duration_str],
            ["Durasi Proses AI", process_duration_str],
        ]
        meta_tbl = Table(meta_data, colWidths=[48 * mm, 128 * mm])
        meta_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(meta_tbl)

        elements.append(Paragraph("1. Ringkasan Jumlah Kendaraan per Zona", h2_style))
        headers = ["Kategori"] + [f"{z.name}\n({z.direction})" for z in zones] + ["Total"]
        tbl_data = [headers]
        for cat in CATEGORIES:
            row = [cat]
            rsum = 0
            for z in zones:
                val = (zone_counts.get(z.id) or zone_counts.get(str(z.id), {})).get(cat, 0)
                rsum += val
                row.append(str(val))
            row.append(str(rsum))
            tbl_data.append(row)

        tot_row = ["TOTAL"]
        grand = 0
        for z in zones:
            ztot = sum((zone_counts.get(z.id) or zone_counts.get(str(z.id), {})).get(c, 0) for c in CATEGORIES)
            grand += ztot
            tot_row.append(str(ztot))
        tot_row.append(str(grand))
        tbl_data.append(tot_row)

        col_w = [34 * mm] + [max(22 * mm, (142 * mm - 22 * mm) / max(1, len(zones))) for _ in zones] + [22 * mm]
        sum_tbl = Table(tbl_data, colWidths=col_w, repeatRows=1)
        sum_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E2E8F0")),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(sum_tbl)

        elements.append(Paragraph("2. Tren Kepadatan Kendaraan Berdasarkan Waktu", h2_style))
        elements.append(Image(tmp_chart.name, width=174 * mm, height=73 * mm))

        doc.build(elements)
    finally:
        if os.path.exists(tmp_chart.name):
            os.remove(tmp_chart.name)

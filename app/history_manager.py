import json
import os
import sys
from datetime import datetime
from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QVBoxLayout,
    QListWidget,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QPushButton,
    QMessageBox,
)

from app.categories import CATEGORIES


def get_history_path() -> str:
    if getattr(sys, "frozen", False):
        base = os.path.join(
            os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
            "AITrafficCounter",
        )
    else:
        base = os.path.join(os.path.expanduser("~"), ".aitrafficcounter")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "history.json")


def load_history() -> List[dict]:
    path = get_history_path()
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def save_history_entry(entry: dict):
    items = load_history()
    items.insert(0, entry)
    path = get_history_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(items[:100], f, ensure_ascii=False, indent=2)


def delete_history_entry(index: int):
    items = load_history()
    if 0 <= index < len(items):
        items.pop(index)
        with open(get_history_path(), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)


def make_history_entry(
    video_name: str,
    video_duration_str: str,
    process_duration_str: str,
    zone_results: List[dict],
) -> dict:
    return {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "video_name": video_name,
        "video_duration": video_duration_str,
        "process_duration": process_duration_str,
        "zones": zone_results,
    }


class HistoryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Riwayat Penghitungan (History)")
        self.resize(900, 560)
        self.entries = load_history()
        self._build_ui()
        self._populate_list()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setSpacing(12)

        left = QVBoxLayout()
        left.addWidget(QLabel("Daftar Sesi Penghitungan:"))
        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self._on_select)
        left.addWidget(self.list_widget)

        self.btn_delete = QPushButton("Hapus Riwayat Terpilih")
        self.btn_delete.setObjectName("dangerBtn")
        self.btn_delete.clicked.connect(self._delete_selected)
        left.addWidget(self.btn_delete)
        layout.addLayout(left, stretch=1)

        right = QVBoxLayout()
        self.lbl_meta = QLabel("Pilih riwayat di sebelah kiri untuk melihat detail.")
        self.lbl_meta.setWordWrap(True)
        right.addWidget(self.lbl_meta)

        self.table = QTableWidget()
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        right.addWidget(self.table, stretch=1)

        btn_close = QPushButton("Tutup")
        btn_close.setObjectName("secondaryBtn")
        btn_close.clicked.connect(self.accept)
        right.addWidget(btn_close, alignment=Qt.AlignRight)
        layout.addLayout(right, stretch=2)

    def _populate_list(self):
        self.list_widget.clear()
        for item in self.entries:
            self.list_widget.addItem(f"{item.get('timestamp', '')}  |  {item.get('video_name', '')}")
        if self.entries:
            self.list_widget.setCurrentRow(0)

    def _on_select(self, row: int):
        if row < 0 or row >= len(self.entries):
            self.lbl_meta.setText("Tidak ada riwayat.")
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            return

        entry = self.entries[row]
        self.lbl_meta.setText(
            f"<b>File Video:</b> {entry.get('video_name', '-')}<br>"
            f"<b>Tanggal & Jam Hitung:</b> {entry.get('timestamp', '-')}<br>"
            f"<b>Durasi Video Dihitung:</b> {entry.get('video_duration', '-')}<br>"
            f"<b>Durasi Proses Penghitungan:</b> {entry.get('process_duration', '-')}"
        )

        zones = entry.get("zones", [])
        cols = ["Kategori"] + [f"{z['name']} ({z['direction']})" for z in zones] + ["Total"]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        self.table.setRowCount(len(CATEGORIES) + 1)

        for r_idx, cat in enumerate(CATEGORIES):
            self.table.setItem(r_idx, 0, QTableWidgetItem(cat))
            row_sum = 0
            for z_idx, z in enumerate(zones):
                val = int(z.get("counts", {}).get(cat, 0))
                row_sum += val
                it = QTableWidgetItem(str(val))
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r_idx, z_idx + 1, it)
            it_sum = QTableWidgetItem(str(row_sum))
            it_sum.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(r_idx, len(cols) - 1, it_sum)

        tot_row = len(CATEGORIES)
        self.table.setItem(tot_row, 0, QTableWidgetItem("TOTAL"))
        grand = 0
        for z_idx, z in enumerate(zones):
            z_tot = sum(int(z.get("counts", {}).get(c, 0)) for c in CATEGORIES)
            grand += z_tot
            it = QTableWidgetItem(str(z_tot))
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(tot_row, z_idx + 1, it)
        it_grand = QTableWidgetItem(str(grand))
        it_grand.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.table.setItem(tot_row, len(cols) - 1, it_grand)

        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, len(cols)):
            self.table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)

    def _delete_selected(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self.entries):
            return
        delete_history_entry(row)
        self.entries = load_history()
        self._populate_list()
        QMessageBox.information(self, "Terhapus", "Riwayat terpilih telah dihapus.")

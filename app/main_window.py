import csv
import os
import cv2
import openpyxl
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QComboBox,
    QSlider,
    QCheckBox,
    QListWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QProgressBar,
    QGroupBox,
    QMessageBox,
    QSpinBox,
)

from app.categories import CATEGORIES, DIRECTION_OPTIONS
from app.tracker_worker import TrafficWorker
from app.video_canvas import VideoCanvas


DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Segoe UI", sans-serif;
    font-size: 13px;
}
QGroupBox {
    border: 1px solid #334155;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 12px;
    font-weight: bold;
    color: #94a3b8;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}
QPushButton {
    background-color: #2563eb;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: bold;
}
QPushButton:hover {
    background-color: #1d4ed8;
}
QPushButton:disabled {
    background-color: #334155;
    color: #64748b;
}
QPushButton#secondaryBtn {
    background-color: #334155;
}
QPushButton#secondaryBtn:hover {
    background-color: #475569;
}
QPushButton#dangerBtn {
    background-color: #dc2626;
}
QPushButton#dangerBtn:hover {
    background-color: #b91c1c;
}
QComboBox, QSpinBox, QListWidget, QTableWidget {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px;
    color: #f8fafc;
}
QHeaderView::section {
    background-color: #1e293b;
    color: #94a3b8;
    border: none;
    padding: 6px;
    font-weight: bold;
}
QProgressBar {
    border: 1px solid #334155;
    border-radius: 5px;
    text-align: center;
    background-color: #1e293b;
}
QProgressBar::chunk {
    background-color: #22c55e;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Traffic Counter - Penghitung Kendaraan CCTV")
        self.resize(1280, 800)
        self.setStyleSheet(DARK_STYLESHEET)

        self.video_path = ""
        self.custom_model_path = ""
        self.worker = None
        self.current_counts = {cat: 0 for cat in CATEGORIES}
        self.log_events = []

        self._build_ui()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(12)

        left_panel = QVBoxLayout()
        self.canvas = VideoCanvas()
        self.canvas.zone_added.connect(self._on_zone_added)
        left_panel.addWidget(self.canvas, stretch=1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        left_panel.addWidget(self.progress_bar)

        ctrl_row = QHBoxLayout()
        self.btn_upload = QPushButton("Upload Video CCTV")
        self.btn_upload.clicked.connect(self._upload_video)
        ctrl_row.addWidget(self.btn_upload)

        self.btn_start = QPushButton("Mulai Hitung")
        self.btn_start.setEnabled(False)
        self.btn_start.clicked.connect(self._start_or_pause)
        ctrl_row.addWidget(self.btn_start)

        self.btn_stop = QPushButton("Stop / Reset")
        self.btn_stop.setObjectName("dangerBtn")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_analysis)
        ctrl_row.addWidget(self.btn_stop)

        self.lbl_status = QLabel("Siap.")
        self.lbl_status.setStyleSheet("color: #94a3b8; margin-left: 8px;")
        ctrl_row.addWidget(self.lbl_status, stretch=1)

        left_panel.addLayout(ctrl_row)
        main_layout.addLayout(left_panel, stretch=3)

        right_panel = QVBoxLayout()
        right_panel.setSpacing(10)

        zone_group = QGroupBox("1. Zona & Arah Kendaraan")
        zg_layout = QVBoxLayout(zone_group)

        self.combo_direction = QComboBox()
        for code, label in DIRECTION_OPTIONS:
            self.combo_direction.addItem(label, code)
        zg_layout.addWidget(QLabel("Arah Kendaraan untuk Zona Baru:"))
        zg_layout.addWidget(self.combo_direction)

        zone_btn_row = QHBoxLayout()
        self.btn_draw_zone = QPushButton("Gambar Kotak Zona")
        self.btn_draw_zone.setEnabled(False)
        self.btn_draw_zone.clicked.connect(self._enable_draw_zone)
        zone_btn_row.addWidget(self.btn_draw_zone)

        self.btn_edit_zone = QPushButton("Ubah Arah")
        self.btn_edit_zone.setObjectName("secondaryBtn")
        self.btn_edit_zone.clicked.connect(self._change_selected_zone_direction)
        zone_btn_row.addWidget(self.btn_edit_zone)

        self.btn_del_zone = QPushButton("Hapus Zona")
        self.btn_del_zone.setObjectName("dangerBtn")
        self.btn_del_zone.clicked.connect(self._delete_selected_zone)
        zone_btn_row.addWidget(self.btn_del_zone)
        zg_layout.addLayout(zone_btn_row)

        self.list_zones = QListWidget()
        self.list_zones.setMaximumHeight(110)
        self.list_zones.currentRowChanged.connect(self._on_zone_selected)
        zg_layout.addWidget(self.list_zones)
        right_panel.addWidget(zone_group)

        ai_group = QGroupBox("2. Pengaturan Deteksi AI")
        ai_layout = QVBoxLayout(ai_group)

        self.combo_model = QComboBox()
        self.combo_model.addItem("YOLOv8 Nano (Cepat - Bawaan)", "yolov8n.pt")
        self.combo_model.addItem("YOLOv8 Small (Seimbang)", "yolov8s.pt")
        self.combo_model.addItem("YOLOv8 Medium (Akurat)", "yolov8m.pt")
        self.combo_model.addItem("Model Custom (.pt)...", "custom")
        self.combo_model.currentIndexChanged.connect(self._on_model_changed)
        ai_layout.addWidget(QLabel("Model AI:"))
        ai_layout.addWidget(self.combo_model)

        conf_row = QHBoxLayout()
        self.lbl_conf = QLabel("Confidence: 0.35")
        self.slider_conf = QSlider(Qt.Horizontal)
        self.slider_conf.setRange(15, 85)
        self.slider_conf.setValue(35)
        self.slider_conf.valueChanged.connect(
            lambda v: self.lbl_conf.setText(f"Confidence: {v / 100:.2f}")
        )
        conf_row.addWidget(self.lbl_conf)
        conf_row.addWidget(self.slider_conf)
        ai_layout.addLayout(conf_row)

        skip_row = QHBoxLayout()
        skip_row.addWidget(QLabel("Lewati Frame (1 = Semua):"))
        self.spin_skip = QSpinBox()
        self.spin_skip.setRange(1, 10)
        self.spin_skip.setValue(1)
        skip_row.addWidget(self.spin_skip)
        ai_layout.addLayout(skip_row)

        self.chk_pickup = QCheckBox("Aktifkan heuristik Pickup (untuk model standar)")
        self.chk_pickup.setChecked(True)
        ai_layout.addWidget(self.chk_pickup)

        right_panel.addWidget(ai_group)

        res_group = QGroupBox("3. Jumlah Kendaraan Lewat")
        res_layout = QVBoxLayout(res_group)

        self.table_counts = QTableWidget(len(CATEGORIES) + 1, 2)
        self.table_counts.setHorizontalHeaderLabels(["Kategori", "Jumlah"])
        self.table_counts.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table_counts.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table_counts.verticalHeader().setVisible(False)
        self.table_counts.setEditTriggers(QTableWidget.NoEditTriggers)
        self._refresh_table()
        res_layout.addWidget(self.table_counts)

        export_row = QHBoxLayout()
        self.btn_export_xlsx = QPushButton("Ekspor Excel (.xlsx)")
        self.btn_export_xlsx.clicked.connect(self._export_excel)
        export_row.addWidget(self.btn_export_xlsx)

        self.btn_export_csv = QPushButton("Ekspor CSV")
        self.btn_export_csv.setObjectName("secondaryBtn")
        self.btn_export_csv.clicked.connect(self._export_csv)
        export_row.addWidget(self.btn_export_csv)
        res_layout.addLayout(export_row)

        right_panel.addWidget(res_group, stretch=1)
        main_layout.addLayout(right_panel, stretch=1)

    def _upload_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Video Rekaman CCTV",
            "",
            "Video Files (*.mp4 *.avi *.mov *.mkv);;All Files (*)",
        )
        if not path:
            return
        cap = cv2.VideoCapture(path)
        ret, frame = cap.read()
        cap.release()
        if not ret:
            QMessageBox.warning(self, "Error", "Gagal membaca frame pertama video.")
            return

        self.video_path = path
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        self.canvas.set_frame(rgb)
        self.btn_draw_zone.setEnabled(True)
        self.btn_start.setEnabled(True)
        self.lbl_status.setText(f"Video dimuat: {os.path.basename(path)}")

    def _enable_draw_zone(self):
        direction = self.combo_direction.currentData()
        self.canvas.set_drawing_enabled(True, direction)
        self.lbl_status.setText("Klik & geser di gambar CCTV untuk menggambar kotak zona.")

    def _on_zone_added(self, zone):
        dir_label = dict(DIRECTION_OPTIONS).get(zone.direction, zone.direction)
        self.list_zones.addItem(f"{zone.name} - {dir_label}")
        self.lbl_status.setText(f"{zone.name} ditambahkan.")

    def _on_zone_selected(self, row: int):
        if 0 <= row < len(self.canvas.zones):
            zone = self.canvas.zones[row]
            idx = self.combo_direction.findData(zone.direction)
            if idx >= 0:
                self.combo_direction.setCurrentIndex(idx)

    def _change_selected_zone_direction(self):
        row = self.list_zones.currentRow()
        if row < 0 or row >= len(self.canvas.zones):
            QMessageBox.information(
                self,
                "Pilih Zona",
                "Klik salah satu zona pada daftar di bawah terlebih dahulu, pilih arah baru di dropdown, lalu klik Ubah Arah.",
            )
            return
        new_dir = self.combo_direction.currentData()
        zone = self.canvas.zones[row]
        zone.direction = new_dir
        dir_label = dict(DIRECTION_OPTIONS).get(new_dir, new_dir)
        self.list_zones.item(row).setText(f"{zone.name} - {dir_label}")
        self.canvas.update()
        self.lbl_status.setText(f"Arah {zone.name} diubah ke {dir_label}.")

    def _delete_selected_zone(self):
        row = self.list_zones.currentRow()
        if 0 <= row < len(self.canvas.zones):
            self.canvas.zones.pop(row)
            self.list_zones.takeItem(row)
            self.canvas.update()

    def _on_model_changed(self):
        if self.combo_model.currentData() == "custom":
            path, _ = QFileDialog.getOpenFileName(
                self, "Pilih File Model YOLO (.pt)", "", "PyTorch Model (*.pt)"
            )
            if path:
                self.custom_model_path = path
            else:
                self.combo_model.setCurrentIndex(0)

    def _start_or_pause(self):
        if self.worker and self.worker.isRunning():
            if self.btn_start.text() == "Jeda":
                self.worker.set_paused(True)
                self.btn_start.setText("Lanjutkan")
                self.lbl_status.setText("Dijeda.")
            else:
                self.worker.set_paused(False)
                self.btn_start.setText("Jeda")
                self.lbl_status.setText("Menganalisis video CCTV...")
            return

        if not self.canvas.zones:
            QMessageBox.information(
                self,
                "Zona Kosong",
                "Silakan gambar minimal 1 kotak zona penghitungan pada gambar CCTV terlebih dahulu.",
            )
            return

        model_choice = self.combo_model.currentData()
        model_name = self.custom_model_path if model_choice == "custom" else model_choice

        self.current_counts = {cat: 0 for cat in CATEGORIES}
        self.log_events = []
        self._refresh_table()
        self.progress_bar.setValue(0)

        self.worker = TrafficWorker(
            video_path=self.video_path,
            zones=self.canvas.zones,
            model_name=model_name,
            conf_threshold=self.slider_conf.value() / 100.0,
            frame_skip=self.spin_skip.value(),
            use_pickup_heuristic=self.chk_pickup.isChecked(),
        )
        self.worker.frame_ready.connect(self._on_frame_ready)
        self.worker.counts_updated.connect(self._on_counts_updated)
        self.worker.status_changed.connect(self.lbl_status.setText)
        self.worker.finished_video.connect(self._on_finished)
        self.worker.error_occurred.connect(self._on_error)

        self.btn_start.setText("Jeda")
        self.btn_stop.setEnabled(True)
        self.btn_upload.setEnabled(False)
        self.worker.start()

    def _stop_analysis(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        self.btn_start.setText("Mulai Hitung")
        self.btn_stop.setEnabled(False)
        self.btn_upload.setEnabled(True)
        self.lbl_status.setText("Dihentikan.")

    def _on_frame_ready(self, rgb_frame, cur, total):
        self.canvas.set_frame(rgb_frame)
        if total > 0:
            self.progress_bar.setValue(int((cur / total) * 100))

    def _on_counts_updated(self, counts, logs):
        self.current_counts = counts
        self.log_events = logs
        self._refresh_table()

    def _on_finished(self):
        self.btn_start.setText("Mulai Hitung")
        self.btn_stop.setEnabled(False)
        self.btn_upload.setEnabled(True)
        self.progress_bar.setValue(100)

    def _on_error(self, msg):
        QMessageBox.critical(self, "Error", msg)
        self._stop_analysis()

    def _refresh_table(self):
        total = 0
        for idx, cat in enumerate(CATEGORIES):
            val = self.current_counts.get(cat, 0)
            total += val
            self.table_counts.setItem(idx, 0, QTableWidgetItem(cat))
            item_val = QTableWidgetItem(str(val))
            item_val.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table_counts.setItem(idx, 1, item_val)

        tot_row = len(CATEGORIES)
        self.table_counts.setItem(tot_row, 0, QTableWidgetItem("TOTAL"))
        item_tot = QTableWidgetItem(str(total))
        item_tot.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.table_counts.setItem(tot_row, 1, item_tot)

    def _export_excel(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Laporan Excel", "hasil_traffic_count.xlsx", "Excel Files (*.xlsx)"
        )
        if not path:
            return
        wb = openpyxl.Workbook()
        ws_sum = wb.active
        ws_sum.title = "Ringkasan"
        ws_sum.append(["Kategori", "Jumlah"])
        total = 0
        for cat in CATEGORIES:
            val = self.current_counts.get(cat, 0)
            total += val
            ws_sum.append([cat, val])
        ws_sum.append(["TOTAL", total])

        ws_log = wb.create_sheet("Log Kendaraan")
        ws_log.append(["Waktu Video", "Zona", "Arah Zona", "Kategori", "ID Objek"])
        for ev in self.log_events:
            ws_log.append([ev["Waktu Video"], ev["Zona"], ev["Arah Zona"], ev["Kategori"], ev["ID Objek"]])

        wb.save(path)
        QMessageBox.information(self, "Sukses", f"Laporan Excel tersimpan di:\n{path}")

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Laporan CSV", "hasil_traffic_count.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Waktu Video", "Zona", "Arah Zona", "Kategori", "ID Objek"])
            for ev in self.log_events:
                writer.writerow([ev["Waktu Video"], ev["Zona"], ev["Arah Zona"], ev["Kategori"], ev["ID Objek"]])
        QMessageBox.information(self, "Sukses", f"Laporan CSV tersimpan di:\n{path}")

    def closeEvent(self, event):
        self._stop_analysis()
        super().closeEvent(event)

import os
import cv2
from PySide6.QtCore import Qt, QTime
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QToolButton,
    QMenu,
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
    QInputDialog,
    QTimeEdit,
    QScrollArea,
)

from app.categories import CATEGORIES, DIRECTION_OPTIONS
from app.exporter import export_csv, export_excel, export_pdf
from app.history_manager import HistoryDialog, make_history_entry, save_history_entry
from app.themes import get_stylesheet
from app.tracker_worker import TrafficWorker, format_duration
from app.video_canvas import VideoCanvas


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Traffic Counter — Penghitung Kendaraan CCTV")
        self.resize(1340, 840)

        self.theme_mode = "dark"
        self.video_path = ""
        self.custom_model_path = ""
        self.worker = None
        self.zone_counts = {}
        self.log_events = []
        self.last_video_sec = 0.0
        self.last_process_sec = 0.0
        self._session_saved = False

        self._build_ui()
        self._apply_theme()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(10)

        # Top Bar
        top_bar = QWidget()
        top_bar.setObjectName("topBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(14, 10, 14, 10)

        title_lbl = QLabel("AI Traffic Counter")
        title_lbl.setObjectName("titleLabel")
        top_layout.addWidget(title_lbl)

        sub_lbl = QLabel("Pemantauan & Penghitungan Kendaraan CCTV")
        sub_lbl.setObjectName("mutedLabel")
        top_layout.addWidget(sub_lbl)
        top_layout.addStretch()

        self.btn_history = QPushButton("Riwayat (History)")
        self.btn_history.setObjectName("secondaryBtn")
        self.btn_history.clicked.connect(self._open_history)
        top_layout.addWidget(self.btn_history)

        self.btn_theme = QPushButton("Light Mode")
        self.btn_theme.setObjectName("secondaryBtn")
        self.btn_theme.setCheckable(True)
        self.btn_theme.clicked.connect(self._toggle_theme)
        top_layout.addWidget(self.btn_theme)

        root_layout.addWidget(top_bar)

        # Body Split: Left Video + Right Sidebar
        body_layout = QHBoxLayout()
        body_layout.setSpacing(12)

        left_panel = QVBoxLayout()
        left_panel.setSpacing(8)
        self.canvas = VideoCanvas()
        self.canvas.zone_added.connect(self._on_zone_added)
        left_panel.addWidget(self.canvas, stretch=1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        left_panel.addWidget(self.progress_bar)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(8)
        self.btn_upload = QPushButton("Upload Video CCTV")
        self.btn_upload.clicked.connect(self._upload_video)
        ctrl_row.addWidget(self.btn_upload)

        self.btn_start = QPushButton("Mulai Hitung")
        self.btn_start.setObjectName("successBtn")
        self.btn_start.setEnabled(False)
        self.btn_start.clicked.connect(self._start_or_pause)
        ctrl_row.addWidget(self.btn_start)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setObjectName("warningBtn")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._stop_keep_data)
        ctrl_row.addWidget(self.btn_stop)

        self.btn_reset = QPushButton("Reset")
        self.btn_reset.setObjectName("dangerBtn")
        self.btn_reset.setEnabled(False)
        self.btn_reset.clicked.connect(self._reset_data)
        ctrl_row.addWidget(self.btn_reset)

        self.lbl_status = QLabel("Siap.")
        self.lbl_status.setObjectName("mutedLabel")
        ctrl_row.addWidget(self.lbl_status, stretch=1)

        left_panel.addLayout(ctrl_row)
        body_layout.addLayout(left_panel, stretch=3)

        # Right Sidebar (Scrollable)
        sidebar_container = QWidget()
        sidebar_container.setObjectName("sidebarPanel")
        sidebar_layout = QVBoxLayout(sidebar_container)
        sidebar_layout.setContentsMargins(10, 10, 10, 10)
        sidebar_layout.setSpacing(8)

        # 1. Zona & Arah
        zone_group = QGroupBox("1. Zona & Arah Kendaraan")
        zg_layout = QVBoxLayout(zone_group)

        self.combo_direction = QComboBox()
        for code, label in DIRECTION_OPTIONS:
            self.combo_direction.addItem(label, code)
        zg_layout.addWidget(QLabel("Arah Kendaraan:"))
        zg_layout.addWidget(self.combo_direction)

        zone_btn_row1 = QHBoxLayout()
        self.btn_draw_zone = QPushButton("Gambar Kotak Zona")
        self.btn_draw_zone.setEnabled(False)
        self.btn_draw_zone.clicked.connect(self._enable_draw_zone)
        zone_btn_row1.addWidget(self.btn_draw_zone)

        self.btn_rename_zone = QPushButton("Rename")
        self.btn_rename_zone.setObjectName("secondaryBtn")
        self.btn_rename_zone.clicked.connect(self._rename_selected_zone)
        zone_btn_row1.addWidget(self.btn_rename_zone)
        zg_layout.addLayout(zone_btn_row1)

        zone_btn_row2 = QHBoxLayout()
        self.btn_edit_zone = QPushButton("Ubah Arah")
        self.btn_edit_zone.setObjectName("secondaryBtn")
        self.btn_edit_zone.clicked.connect(self._change_selected_zone_direction)
        zone_btn_row2.addWidget(self.btn_edit_zone)

        self.btn_del_zone = QPushButton("Hapus Zona")
        self.btn_del_zone.setObjectName("dangerBtn")
        self.btn_del_zone.clicked.connect(self._delete_selected_zone)
        zone_btn_row2.addWidget(self.btn_del_zone)
        zg_layout.addLayout(zone_btn_row2)

        self.list_zones = QListWidget()
        self.list_zones.setMaximumHeight(95)
        self.list_zones.currentRowChanged.connect(self._on_zone_selected)
        self.list_zones.itemDoubleClicked.connect(lambda _: self._rename_selected_zone())
        zg_layout.addWidget(self.list_zones)
        sidebar_layout.addWidget(zone_group)

        # 2. Pengaturan AI & Jam CCTV
        ai_group = QGroupBox("2. Pengaturan AI & Waktu CCTV")
        ai_layout = QVBoxLayout(ai_group)

        self.combo_model = QComboBox()
        self.combo_model.addItem("YOLOv8 Nano (Cepat - Bawaan)", "yolov8n.pt")
        self.combo_model.addItem("YOLOv8 Small (Seimbang)", "yolov8s.pt")
        self.combo_model.addItem("YOLOv8 Medium (Akurat)", "yolov8m.pt")
        self.combo_model.addItem("Model Custom (.pt)...", "custom")
        self.combo_model.currentIndexChanged.connect(self._on_model_changed)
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

        opts_row = QHBoxLayout()
        opts_row.addWidget(QLabel("Skip Frame:"))
        self.spin_skip = QSpinBox()
        self.spin_skip.setRange(1, 10)
        self.spin_skip.setValue(1)
        opts_row.addWidget(self.spin_skip)

        opts_row.addWidget(QLabel("Jam Mulai:"))
        self.time_start = QTimeEdit(QTime(7, 0))
        self.time_start.setDisplayFormat("HH:mm")
        opts_row.addWidget(self.time_start)
        ai_layout.addLayout(opts_row)

        self.chk_pickup = QCheckBox("Heuristik Pickup (untuk model standar)")
        self.chk_pickup.setChecked(True)
        ai_layout.addWidget(self.chk_pickup)
        sidebar_layout.addWidget(ai_group)

        # 3. Hasil Penghitungan Per Zona
        res_group = QGroupBox("3. Hasil Penghitungan per Zona")
        res_layout = QVBoxLayout(res_group)

        self.table_counts = QTableWidget()
        self.table_counts.setMinimumHeight(270)
        self.table_counts.verticalHeader().setVisible(False)
        self.table_counts.setEditTriggers(QTableWidget.NoEditTriggers)
        res_layout.addWidget(self.table_counts)

        # Tombol Ekspor Tunggal (Dropdown Menu: Excel, PDF, CSV)
        self.btn_export = QToolButton()
        self.btn_export.setText("Ekspor Laporan (Excel / PDF / CSV)")
        self.btn_export.setPopupMode(QToolButton.InstantPopup)
        self.btn_export.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.btn_export.setMinimumHeight(36)

        export_menu = QMenu(self.btn_export)
        act_xlsx = QAction("Ekspor Excel (.xlsx) + Grafik", self)
        act_xlsx.triggered.connect(self._export_excel)
        act_pdf = QAction("Ekspor PDF (.pdf) + Grafik", self)
        act_pdf.triggered.connect(self._export_pdf)
        act_csv = QAction("Ekspor CSV (.csv)", self)
        act_csv.triggered.connect(self._export_csv)
        export_menu.addAction(act_xlsx)
        export_menu.addAction(act_pdf)
        export_menu.addAction(act_csv)
        self.btn_export.setMenu(export_menu)
        res_layout.addWidget(self.btn_export)

        sidebar_layout.addWidget(res_group, stretch=1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(sidebar_container)
        body_layout.addWidget(scroll, stretch=2)

        root_layout.addLayout(body_layout, stretch=1)
        self._refresh_table()

    def _apply_theme(self):
        self.setStyleSheet(get_stylesheet(self.theme_mode))
        self.canvas.set_theme_colors(self.theme_mode)
        self.btn_theme.setText("Dark Mode" if self.theme_mode == "light" else "Light Mode")

    def _toggle_theme(self):
        self.theme_mode = "light" if self.btn_theme.isChecked() else "dark"
        self._apply_theme()

    def _open_history(self):
        dlg = HistoryDialog(self)
        dlg.setStyleSheet(get_stylesheet(self.theme_mode))
        dlg.exec()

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
        default_name = f"Zona {len(self.canvas.zones) + 1}"
        name, ok = QInputDialog.getText(
            self, "Nama Zona Baru", "Masukkan nama zona:", text=default_name
        )
        if not ok:
            return
        direction = self.combo_direction.currentData()
        self.canvas.set_drawing_enabled(True, direction, name.strip() or default_name)
        self.lbl_status.setText("Klik & geser di gambar CCTV untuk menggambar kotak zona.")

    def _on_zone_added(self, zone):
        dir_label = dict(DIRECTION_OPTIONS).get(zone.direction, zone.direction)
        self.list_zones.addItem(f"{zone.name} — {dir_label}")
        self.zone_counts[zone.id] = {cat: 0 for cat in CATEGORIES}
        self._refresh_table()
        self.lbl_status.setText(f"{zone.name} ditambahkan.")

    def _on_zone_selected(self, row: int):
        if 0 <= row < len(self.canvas.zones):
            zone = self.canvas.zones[row]
            idx = self.combo_direction.findData(zone.direction)
            if idx >= 0:
                self.combo_direction.setCurrentIndex(idx)

    def _rename_selected_zone(self):
        row = self.list_zones.currentRow()
        if row < 0 or row >= len(self.canvas.zones):
            QMessageBox.information(self, "Pilih Zona", "Pilih salah satu zona di daftar terlebih dahulu.")
            return
        zone = self.canvas.zones[row]
        new_name, ok = QInputDialog.getText(self, "Rename Zona", "Nama zona baru:", text=zone.name)
        if ok and new_name.strip():
            zone.name = new_name.strip()
            dir_label = dict(DIRECTION_OPTIONS).get(zone.direction, zone.direction)
            self.list_zones.item(row).setText(f"{zone.name} — {dir_label}")
            self.canvas.update()
            self._refresh_table()

    def _change_selected_zone_direction(self):
        row = self.list_zones.currentRow()
        if row < 0 or row >= len(self.canvas.zones):
            QMessageBox.information(
                self,
                "Pilih Zona",
                "Pilih salah satu zona di daftar, pilih arah baru di dropdown, lalu klik Ubah Arah.",
            )
            return
        new_dir = self.combo_direction.currentData()
        zone = self.canvas.zones[row]
        zone.direction = new_dir
        dir_label = dict(DIRECTION_OPTIONS).get(new_dir, new_dir)
        self.list_zones.item(row).setText(f"{zone.name} — {dir_label}")
        self.canvas.update()
        self._refresh_table()

    def _delete_selected_zone(self):
        row = self.list_zones.currentRow()
        if 0 <= row < len(self.canvas.zones):
            removed = self.canvas.zones.pop(row)
            self.zone_counts.pop(removed.id, None)
            self.list_zones.takeItem(row)
            self.canvas.update()
            self._refresh_table()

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

        self.zone_counts = {z.id: {cat: 0 for cat in CATEGORIES} for z in self.canvas.zones}
        self.log_events = []
        self.last_video_sec = 0.0
        self.last_process_sec = 0.0
        self._session_saved = False
        self._refresh_table()
        self.progress_bar.setValue(0)

        t = self.time_start.time()
        start_clock_sec = t.hour() * 3600 + t.minute() * 60

        self.worker = TrafficWorker(
            video_path=self.video_path,
            zones=self.canvas.zones,
            model_name=model_name,
            conf_threshold=self.slider_conf.value() / 100.0,
            frame_skip=self.spin_skip.value(),
            use_pickup_heuristic=self.chk_pickup.isChecked(),
            start_clock_sec=start_clock_sec,
        )
        self.worker.frame_ready.connect(self._on_frame_ready)
        self.worker.counts_updated.connect(self._on_counts_updated)
        self.worker.status_changed.connect(self.lbl_status.setText)
        self.worker.finished_video.connect(self._on_finished)
        self.worker.error_occurred.connect(self._on_error)

        self.btn_start.setText("Jeda")
        self.btn_stop.setEnabled(True)
        self.btn_reset.setEnabled(True)
        self.btn_upload.setEnabled(False)
        self.worker.start()

    def _stop_keep_data(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        self.btn_start.setText("Mulai Hitung")
        self.btn_stop.setEnabled(False)
        self.btn_upload.setEnabled(True)
        self.lbl_status.setText("Dihentikan. Data siap diekspor.")

    def _reset_data(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        self.zone_counts = {z.id: {cat: 0 for cat in CATEGORIES} for z in self.canvas.zones}
        self.log_events = []
        self.last_video_sec = 0.0
        self.last_process_sec = 0.0
        self._session_saved = False
        self.progress_bar.setValue(0)
        self.btn_start.setText("Mulai Hitung")
        self.btn_stop.setEnabled(False)
        self.btn_reset.setEnabled(False)
        self.btn_upload.setEnabled(True)
        self._refresh_table()
        self.lbl_status.setText("Data direset ke 0.")

    def _on_frame_ready(self, rgb_frame, cur, total):
        self.canvas.set_frame(rgb_frame)
        if total > 0:
            self.progress_bar.setValue(int((cur / total) * 100))

    def _on_counts_updated(self, zone_counts, logs):
        self.zone_counts = zone_counts
        self.log_events = logs
        self._refresh_table()

    def _on_finished(self, video_sec: float, process_sec: float):
        self.last_video_sec = video_sec
        self.last_process_sec = process_sec
        self.btn_start.setText("Mulai Hitung")
        self.btn_stop.setEnabled(False)
        self.btn_reset.setEnabled(True)
        self.btn_upload.setEnabled(True)
        if self.progress_bar.value() < 100 and self.worker and self.worker._running:
            self.progress_bar.setValue(100)
        if not self._session_saved and self.canvas.zones:
            zone_results = [
                {
                    "name": z.name,
                    "direction": z.direction,
                    "counts": dict(self.zone_counts.get(z.id, {c: 0 for c in CATEGORIES})),
                }
                for z in self.canvas.zones
            ]
            entry = make_history_entry(
                video_name=os.path.basename(self.video_path),
                video_duration_str=format_duration(video_sec),
                process_duration_str=format_duration(process_sec),
                zone_results=zone_results,
            )
            save_history_entry(entry)
            self._session_saved = True

    def _on_error(self, msg):
        QMessageBox.critical(self, "Error", msg)
        self._stop_keep_data()

    def _refresh_table(self):
        zones = self.canvas.zones
        cols = ["Kategori"] + [z.name for z in zones] + ["Total"]
        self.table_counts.setColumnCount(len(cols))
        self.table_counts.setHorizontalHeaderLabels(cols)
        self.table_counts.setRowCount(len(CATEGORIES) + 1)

        for r_idx, cat in enumerate(CATEGORIES):
            self.table_counts.setItem(r_idx, 0, QTableWidgetItem(cat))
            rsum = 0
            for z_idx, z in enumerate(zones, start=1):
                val = (self.zone_counts.get(z.id) or self.zone_counts.get(str(z.id), {})).get(cat, 0)
                rsum += val
                it = QTableWidgetItem(str(val))
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table_counts.setItem(r_idx, z_idx, it)
            it_sum = QTableWidgetItem(str(rsum))
            it_sum.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table_counts.setItem(r_idx, len(cols) - 1, it_sum)

        tot_row = len(CATEGORIES)
        self.table_counts.setItem(tot_row, 0, QTableWidgetItem("TOTAL"))
        grand = 0
        for z_idx, z in enumerate(zones, start=1):
            ztot = sum((self.zone_counts.get(z.id) or self.zone_counts.get(str(z.id), {})).get(c, 0) for c in CATEGORIES)
            grand += ztot
            it = QTableWidgetItem(str(ztot))
            it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table_counts.setItem(tot_row, z_idx, it)
        it_grand = QTableWidgetItem(str(grand))
        it_grand.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.table_counts.setItem(tot_row, len(cols) - 1, it_grand)

        self.table_counts.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, len(cols)):
            self.table_counts.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)

    def _get_export_meta(self):
        t = self.time_start.time()
        start_clock_sec = t.hour() * 3600 + t.minute() * 60
        v_sec = self.last_video_sec or (self.worker.last_video_sec if self.worker else 0.0)
        p_sec = self.last_process_sec or (self.worker.elapsed_real_sec if self.worker else 0.0)
        return (
            os.path.basename(self.video_path) if self.video_path else "-",
            format_duration(v_sec),
            format_duration(p_sec),
            start_clock_sec,
            v_sec,
        )

    def _export_excel(self):
        if not self.canvas.zones:
            QMessageBox.information(self, "Kosong", "Belum ada data zona untuk diekspor.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Laporan Excel", "laporan_traffic_count.xlsx", "Excel Files (*.xlsx)"
        )
        if not path:
            return
        vname, vdur, pdur, sclk, vsec = self._get_export_meta()
        export_excel(path, vname, vdur, pdur, self.canvas.zones, self.zone_counts, self.log_events, sclk, vsec)
        QMessageBox.information(self, "Sukses", f"Laporan Excel tersimpan di:\n{path}")

    def _export_pdf(self):
        if not self.canvas.zones:
            QMessageBox.information(self, "Kosong", "Belum ada data zona untuk diekspor.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Laporan PDF", "laporan_traffic_count.pdf", "PDF Files (*.pdf)"
        )
        if not path:
            return
        vname, vdur, pdur, sclk, vsec = self._get_export_meta()
        export_pdf(path, vname, vdur, pdur, self.canvas.zones, self.zone_counts, self.log_events, sclk, vsec)
        QMessageBox.information(self, "Sukses", f"Laporan PDF tersimpan di:\n{path}")

    def _export_csv(self):
        if not self.canvas.zones:
            QMessageBox.information(self, "Kosong", "Belum ada data zona untuk diekspor.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Laporan CSV", "laporan_traffic_count.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        export_csv(path, self.canvas.zones, self.zone_counts, self.log_events)
        QMessageBox.information(self, "Sukses", f"Laporan CSV tersimpan di:\n{path}")

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        super().closeEvent(event)

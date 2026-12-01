# -*- coding: utf-8 -*-
"""
Halo — Main Window
==================
The everyday face of Halo (Phase 1): drag & drop files, pick a target
format per file from the registry, convert through the shared job
queue, watch progress, cancel, and open results. Plus the settings
dialog (language/theme/activation key/output/Office status) and the
system tray icon. The radial Alt-widget (Phase 2) reuses the same
queue and dispatcher — no second conversion path exists.
"""

import os
import sys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import (QAction, QColor, QDesktopServices, QIcon,
                         QPainter, QPen, QPixmap)
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton,
    QScrollArea, QSizePolicy, QSystemTrayIcon, QVBoxLayout, QWidget,
)

from ..core import detector, registry
from ..core.jobs import DONE, FAILED, CANCELLED, RUNNING, JobQueue
from ..core.settings import Settings
from ..core.engines import office_engine
from . import i18n
from .i18n import t
from .radial import RadialController

DARK_QSS = """
QWidget { background:#0B0F14; color:#EAF4F8; font-size:14px; }
QLabel#title { font-size:26px; font-weight:700; color:#FFFFFF; }
QFrame#drop { border:2px dashed #2E4A5A; border-radius:16px;
              background:#0E1620; }
QFrame#drop:hover { border-color:#42D9F5; }
QPushButton { background:#15222E; border:1px solid #2E4A5A;
              border-radius:10px; padding:8px 16px; }
QPushButton:hover { border-color:#42D9F5; }
QPushButton#primary { background:#0E3A47; border-color:#42D9F5;
                      font-weight:700; }
QComboBox { background:#15222E; border:1px solid #2E4A5A;
            border-radius:8px; padding:5px 10px; }
QProgressBar { background:#15222E; border:1px solid #2E4A5A;
               border-radius:6px; height:12px; text-align:center; }
QProgressBar::chunk { background:#42D9F5; border-radius:6px; }
"""
LIGHT_QSS = """
QWidget { background:#F4F7F9; color:#12212B; font-size:14px; }
QLabel#title { font-size:26px; font-weight:700; color:#0B2A38; }
QFrame#drop { border:2px dashed #9DB8C4; border-radius:16px;
              background:#FFFFFF; }
QFrame#drop:hover { border-color:#0E7C99; }
QPushButton { background:#FFFFFF; border:1px solid #9DB8C4;
              border-radius:10px; padding:8px 16px; }
QPushButton:hover { border-color:#0E7C99; }
QPushButton#primary { background:#D8F2F9; border-color:#0E7C99;
                      font-weight:700; }
QComboBox { background:#FFFFFF; border:1px solid #9DB8C4;
            border-radius:8px; padding:5px 10px; }
QProgressBar { background:#FFFFFF; border:1px solid #9DB8C4;
               border-radius:6px; height:12px; text-align:center; }
QProgressBar::chunk { background:#0E7C99; border-radius:6px; }
"""


def _drawn_icon():
    """The decided Halo mark — six rounded segments in a circle, the
    top one lit cyan, on black — drawn in code so the window and tray
    always have the real icon even where the binary assets are not
    present (they cannot travel through every distribution channel;
    the packaged build embeds assets/halo.ico properly)."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        # black rounded-square ground
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#05080B"))
        margin = size * 0.03
        p.drawRoundedRect(QRectF(margin, margin, size - 2 * margin,
                                 size - 2 * margin),
                          size * 0.22, size * 0.22)
        # six arc segments with gaps; segment 0 sits at the top
        center = QPointF(size / 2, size / 2)
        radius = size * 0.32
        width = size * 0.125
        span = 34.0            # degrees of arc per segment (rest = gap)
        step = 60.0
        for i in range(6):
            color = QColor("#3FE3FF") if i == 0 else QColor("#F4F7F5")
            pen = QPen(color, width)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            start = 90.0 - span / 2 - i * step   # Qt: 0 deg = east, CCW
            p.drawArc(QRectF(center.x() - radius, center.y() - radius,
                             2 * radius, 2 * radius),
                      int(start * 16), int(span * 16))
        p.end()
        icon.addPixmap(pix)
    return icon


def app_icon():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                        "..", ".."))
    for rel in (os.path.join("assets", "halo.ico"),
                os.path.join("assets", "halo-icon-256.png")):
        path = os.path.join(root, rel)
        if os.path.isfile(path):
            return QIcon(path)
    return _drawn_icon()


class SettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle(t("settings"))
        form = QFormLayout(self)

        self.lang_box = QComboBox()
        self.lang_box.addItems(["العربية", "English"])
        self.lang_box.setCurrentIndex(0 if i18n.language() == "ar" else 1)
        form.addRow(t("language"), self.lang_box)

        self.theme_box = QComboBox()
        self.theme_box.addItems([t("theme_dark"), t("theme_light")])
        self.theme_box.setCurrentIndex(
            0 if settings.get("theme") == "dark" else 1)
        form.addRow(t("theme"), self.theme_box)

        self.key_box = QComboBox()
        self.key_box.addItems(["ALT", "CTRL+ALT", "SHIFT", "CTRL"])
        current = str(settings.get("activation_key")).replace("+", "+") \
            .upper().replace("ALT", "ALT")
        idx = self.key_box.findText(current.replace(" ", ""))
        self.key_box.setCurrentIndex(max(0, idx))
        form.addRow(t("activation_key"), self.key_box)

        self.autostart = QCheckBox()
        self.autostart.setChecked(bool(settings.get("autostart")))
        if sys.platform != "win32":
            self.autostart.setEnabled(False)
        form.addRow(t("autostart"), self.autostart)

        self.out_box = QComboBox()
        self.out_box.addItems([t("output_same"), t("output_fixed")])
        self.out_box.setCurrentIndex(
            1 if settings.get("output_mode") == "fixed" else 0)
        form.addRow(t("output_mode"), self.out_box)

        self.notify = QCheckBox()
        self.notify.setChecked(bool(settings.get("notify_on_done")))
        form.addRow(t("notify_done"), self.notify)

        self.svg_box = QComboBox()
        self.svg_box.addItems([t("q_fast"), t("q_balanced"), t("q_high")])
        self.svg_box.setCurrentIndex(
            {"fast": 0, "balanced": 1, "high": 2}.get(
                str(settings.get("svg_quality")), 1))
        form.addRow(t("svg_quality"), self.svg_box)
        hint = QLabel(t("svg_hint"))
        hint.setWordWrap(True)
        form.addRow(hint)

        report = office_engine.detection_report()
        if report["ms_office"]:
            office_text = t("office_ms")
        elif report["libreoffice"]:
            office_text = t("office_libre")
        else:
            office_text = t("office_none")
        office_row = QHBoxLayout()
        office_row.addWidget(QLabel(office_text))
        if not report["ms_office"] and not report["libreoffice"]:
            btn = QPushButton(t("download_libre"))
            btn.clicked.connect(lambda: QDesktopServices.openUrl(
                QUrl(office_engine.LIBREOFFICE_URL)))
            office_row.addWidget(btn)
        holder = QWidget()
        holder.setLayout(office_row)
        form.addRow(t("office_engine"), holder)

        save = QPushButton(t("settings"))
        save.setObjectName("primary")
        save.clicked.connect(self._save)
        form.addRow(save)

    def _save(self):
        s = self.settings
        s.set("language", "ar" if self.lang_box.currentIndex() == 0
              else "en")
        s.set("theme", "dark" if self.theme_box.currentIndex() == 0
              else "light")
        s.set("activation_key",
              self.key_box.currentText().lower())
        s.set("autostart", self.autostart.isChecked())
        s.set("output_mode",
              "fixed" if self.out_box.currentIndex() == 1 else "same")
        s.set("notify_on_done", self.notify.isChecked())
        s.set("svg_quality", ["fast", "balanced", "high"][
            self.svg_box.currentIndex()])
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.queue = JobQueue(on_change=lambda job: None)
        self.staged = []          # dicts: path, ext, combo
        self.job_rows = {}        # job id -> (bar, status label)
        self._tray_tip_shown = False

        i18n.set_language(settings.get("language"))
        self.setWindowTitle(t("app_name"))
        self.setWindowIcon(app_icon())
        self.resize(760, 620)
        self.setMinimumSize(560, 480)
        self.setAcceptDrops(True)
        self._apply_layout_direction()
        self._build_ui()
        self._apply_theme()
        self._build_tray()

        # The signature interaction: drag + activation key -> radial
        # circle -> drop on a format -> real jobs on the same queue.
        # Live on Windows; a no-op elsewhere (returns False).
        self.radial = RadialController(self, settings,
                                       self._radial_convert)
        self.radial.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh_jobs)
        self.timer.start(200)

    # -- construction --------------------------------------------------
    def _apply_layout_direction(self):
        self.setLayoutDirection(
            Qt.RightToLeft if i18n.language() == "ar" else Qt.LeftToRight)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        header = QHBoxLayout()
        title = QLabel("Halo")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch(1)
        settings_btn = QPushButton(t("settings"))
        settings_btn.clicked.connect(self._open_settings)
        header.addWidget(settings_btn)
        root.addLayout(header)

        from PySide6.QtWidgets import QFrame
        self.drop_frame = QFrame()
        self.drop_frame.setObjectName("drop")
        self.drop_frame.setMinimumHeight(96)
        drop_layout = QVBoxLayout(self.drop_frame)
        drop_label = QLabel(t("drop_here"))
        drop_label.setAlignment(Qt.AlignCenter)
        drop_label.setWordWrap(True)
        drop_layout.addWidget(drop_label)
        add_btn = QPushButton(t("add_files"))
        add_btn.clicked.connect(self._browse)
        drop_layout.addWidget(add_btn)
        root.addWidget(self.drop_frame)

        self.files_area = QScrollArea()
        self.files_area.setWidgetResizable(True)
        self.files_box = QVBoxLayout()
        holder = QWidget()
        files_layout = QVBoxLayout(holder)
        files_layout.addLayout(self.files_box)
        files_layout.addStretch(1)
        self.files_area.setWidget(holder)
        root.addWidget(self.files_area, 1)

        convert_btn = QPushButton(t("convert_all"))
        convert_btn.setObjectName("primary")
        convert_btn.clicked.connect(self._convert_all)
        root.addWidget(convert_btn)

        jobs_title = QLabel(t("jobs"))
        root.addWidget(jobs_title)
        self.jobs_box = QVBoxLayout()
        jobs_holder = QWidget()
        jobs_holder_layout = QVBoxLayout(jobs_holder)
        jobs_holder_layout.addLayout(self.jobs_box)
        jobs_holder_layout.addStretch(1)
        jobs_area = QScrollArea()
        jobs_area.setWidgetResizable(True)
        jobs_area.setWidget(jobs_holder)
        root.addWidget(jobs_area, 1)
        clear_btn = QPushButton(t("clear_done"))
        clear_btn.clicked.connect(self._clear_finished)
        root.addWidget(clear_btn)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(app_icon(), self)
        menu = QMenu()
        open_action = QAction(t("open"), self)
        open_action.triggered.connect(self._show_window)
        quit_action = QAction(t("quit"), self)
        quit_action.triggered.connect(self._quit)
        menu.addAction(open_action)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self._show_window()
            if reason == QSystemTrayIcon.DoubleClick else None)
        self.tray.show()

    def _apply_theme(self):
        self.setStyleSheet(
            DARK_QSS if self.settings.get("theme") == "dark"
            else LIGHT_QSS)

    # -- files ---------------------------------------------------------
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self._stage_file(url.toLocalFile())
        event.acceptProposedAction()

    def _browse(self):
        paths, _ = QFileDialog.getOpenFileNames(self, t("add_files"))
        for path in paths:
            self._stage_file(path)

    def _stage_file(self, path):
        ext = detector.detect(path)
        targets = registry.targets_for(ext) if ext else []
        # Vertical card per file: a single horizontal row (name + combo
        # + button) overflows and clips in RTL layouts — cards wrap.
        card = QVBoxLayout()
        top = QHBoxLayout()
        name = QLabel(os.path.basename(path))
        name.setWordWrap(True)
        name.setToolTip(path)
        top.addWidget(name, 1)
        remove = QPushButton(t("remove"))
        remove.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        top.addWidget(remove)
        card.addLayout(top)
        combo = QComboBox()
        if targets:
            for target_ext, _engine in targets:
                combo.addItem(target_ext.upper().lstrip("."), target_ext)
        else:
            combo.addItem(t("unsupported"), None)
            combo.setEnabled(False)
        card.addWidget(combo)
        entry = {"path": path, "combo": combo, "row": card}
        remove.clicked.connect(lambda _=False, e=entry: self._unstage(e))
        self.files_box.addLayout(card)
        self.staged.append(entry)

    @staticmethod
    def _delete_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                MainWindow._delete_layout(item.layout())

    def _unstage(self, entry):
        self.staged.remove(entry)
        self._delete_layout(entry["row"])

    def _output_dir(self):
        if self.settings.get("output_mode") == "fixed":
            return self.settings.get("output_dir") or None
        return None

    def _job_options(self):
        return {"svg_quality": self.settings.get("svg_quality")}

    def _warn_photo_svg(self, paths, target_ext):
        """Tracing a photograph to SVG only ever yields a flat-colour
        approximation — say so up front, once per batch, not after
        the user wonders where the stars went."""
        if target_ext != ".svg" or not hasattr(self, "tray"):
            return
        try:
            from ..core.engines import trace_engine
            for path in paths:
                if trace_engine.analyze_image(path)["photo"]:
                    self.tray.showMessage(
                        "Halo", t("svg_photo_warn"), app_icon(), 8000)
                    return
        except Exception:
            pass

    def _convert_all(self):
        out_dir = self._output_dir()
        entries = [e for e in list(self.staged)
                   if e["combo"].currentData()]
        for target in {e["combo"].currentData() for e in entries}:
            self._warn_photo_svg(
                [e["path"] for e in entries
                 if e["combo"].currentData() == target], target)
        for entry in entries:
            target = entry["combo"].currentData()
            job = self.queue.add(entry["path"], target,
                                 out_dir=out_dir,
                                 options=self._job_options())
            self._add_job_row(job)
            self._unstage(entry)

    def _radial_convert(self, files, target_ext):
        """A drop on the radial circle: one real job per file, on the
        same queue as window conversions. Results land next to the
        originals (or in the fixed output folder); the tray reports
        each finished job even while the window is hidden."""
        out_dir = self._output_dir()
        self._warn_photo_svg(files, target_ext)
        for path in files:
            job = self.queue.add(path, target_ext, out_dir=out_dir,
                                 options=self._job_options())
            self._add_job_row(job)

    # -- jobs ----------------------------------------------------------
    def _add_job_row(self, job):
        # Vertical card: label + cancel on top, progress bar below,
        # status as a WRAPPING label — long error text must never push
        # the row off-screen or clip (the RTL bug from the first
        # Windows test).
        card = QVBoxLayout()
        top = QHBoxLayout()
        label = QLabel(job.label())
        label.setWordWrap(True)
        top.addWidget(label, 1)
        cancel = QPushButton(t("cancel"))
        cancel.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        cancel.clicked.connect(lambda _=False, j=job: self.queue.cancel(j.id))
        top.addWidget(cancel)
        card.addLayout(top)
        bar = QProgressBar()
        bar.setRange(0, 100)
        card.addWidget(bar)
        status = QLabel(t("status_queued"))
        status.setWordWrap(True)
        status.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        card.addWidget(status)
        self.jobs_box.addLayout(card)
        self.job_rows[job.id] = (job, bar, status, cancel, card)

    def _refresh_jobs(self):
        status_text = {
            "queued": t("status_queued"), "running": t("status_running"),
            "done": t("status_done"), "failed": t("status_failed"),
            "cancelled": t("status_cancelled"),
        }
        for job_id, (job, bar, status, cancel, _row) in \
                list(self.job_rows.items()):
            bar.setValue(job.progress)
            text = status_text.get(job.status, job.status)
            if job.status == FAILED and job.error:
                text = "%s — %s" % (text, job.error)
            if status.text() != text:
                status.setText(text)
            cancel.setEnabled(job.status in ("queued", RUNNING))
            if job.status == DONE and not getattr(job, "_notified", False):
                job._notified = True
                if self.settings.get("notify_on_done") and self.tray:
                    self.tray.showMessage(
                        "Halo", "%s: %s" % (t("done_notify"), job.label()),
                        app_icon(), 4000)

    def _clear_finished(self):
        self.queue.clear_finished()
        for job_id, (job, _b, _s, _c, row) in list(self.job_rows.items()):
            if job.status in (DONE, FAILED, CANCELLED):
                self._delete_layout(row)
                del self.job_rows[job_id]

    # -- window/tray behaviour ------------------------------------------
    def _open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        if dialog.exec():
            i18n.set_language(self.settings.get("language"))
            self._apply_layout_direction()
            self._apply_theme()
            QMessageBox.information(
                self, "Halo",
                "Settings saved — restart Halo to fully apply the "
                "language change." if i18n.language() == "en" else
                "اتحفظت الإعدادات — أعد تشغيل Halo لتطبيق تغيير اللغة "
                "بالكامل.")

    def _show_window(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def _quit(self):
        self.radial.stop()
        self.tray.hide()
        from PySide6.QtWidgets import QApplication
        QApplication.quit()

    def closeEvent(self, event):
        # Closing the window keeps Halo alive in the tray.
        event.ignore()
        self.hide()
        if not self._tray_tip_shown:
            self._tray_tip_shown = True
            self.tray.showMessage("Halo", t("tray_tip"), app_icon(), 3000)

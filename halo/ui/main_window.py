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
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QSystemTrayIcon, QVBoxLayout,
    QWidget,
)

from ..core import detector, registry
from ..core.jobs import DONE, FAILED, CANCELLED, RUNNING, JobQueue
from ..core.settings import Settings
from ..core.engines import office_engine
from . import i18n
from .colors import color_for, text_on
from .i18n import t
from .radial import RadialController

# Approved design (two calm, flat themes — no neon, no glow):
#   light (default): warm off-white ground, white cards, coral accent
#   dark: graphite ground, lighter graphite cards, sky-blue accent
# Very rounded corners everywhere; format colours live in colors.py.
LIGHT_QSS = """
QWidget { background:#F3F0EA; color:#26241F; font-size:14px; }
QLabel { background:transparent; }
QPushButton:disabled { color:#B9B2A2; border-color:#E7E1D3; }
QLabel#title { font-size:27px; font-weight:800; color:#1D1B16; }
QLabel#section { font-size:15px; font-weight:700; color:#6E6858; }
QLabel#droptitle { font-size:17px; font-weight:700; color:#26241F; }
QLabel#dropmuted { font-size:13px; color:#8A8474; }
QFrame#drop { border:2px dashed #D8D0BF; border-radius:20px;
              background:#FFFFFF; }
QFrame#drop:hover { border-color:#FF6B4A; }
QFrame#card { background:#FFFFFF; border:1px solid #E4DED2;
              border-radius:18px; }
QPushButton { background:#FFFFFF; border:1px solid #DDD5C4;
              border-radius:14px; padding:9px 18px; }
QPushButton:hover { border-color:#FF6B4A; }
QPushButton#primary { background:#FF6B4A; border:1px solid #FF6B4A;
                      color:#FFFFFF; font-weight:700; font-size:15px;
                      border-radius:16px; padding:14px; }
QPushButton#primary:hover { background:#FF7D5F; }
QPushButton#accent { background:#FF6B4A; border:1px solid #FF6B4A;
                     color:#FFFFFF; font-weight:700;
                     border-radius:14px; padding:9px 22px; }
QPushButton#accent:hover { background:#FF7D5F; }
QPushButton#small { padding:5px 14px; border-radius:11px;
                    font-size:13px; }
QComboBox { background:#FFFFFF; border:1px solid #DDD5C4;
            border-radius:10px; padding:6px 10px; }
QProgressBar { background:#ECE7DB; border:none; border-radius:5px;
               height:10px; }
QScrollArea { border:none; background:transparent; }
"""
DARK_QSS = """
QWidget { background:#1B1C1F; color:#F2F3F5; font-size:14px; }
QLabel { background:transparent; }
QPushButton:disabled { color:#5A5E66; border-color:#2C2E33; }
QLabel#title { font-size:27px; font-weight:800; color:#FFFFFF; }
QLabel#section { font-size:15px; font-weight:700; color:#9BA0A8; }
QLabel#droptitle { font-size:17px; font-weight:700; color:#FFFFFF; }
QLabel#dropmuted { font-size:13px; color:#9BA0A8; }
QFrame#drop { border:2px dashed #3C3E45; border-radius:20px;
              background:#222328; }
QFrame#drop:hover { border-color:#4DB8FF; }
QFrame#card { background:#26282D; border:1px solid #33353B;
              border-radius:18px; }
QPushButton { background:#26282D; border:1px solid #3A3C43;
              border-radius:14px; padding:9px 18px; color:#F2F3F5; }
QPushButton:hover { border-color:#4DB8FF; }
QPushButton#primary { background:#4DB8FF; border:1px solid #4DB8FF;
                      color:#0B1520; font-weight:700; font-size:15px;
                      border-radius:16px; padding:14px; }
QPushButton#primary:hover { background:#6AC2FF; }
QPushButton#accent { background:#4DB8FF; border:1px solid #4DB8FF;
                     color:#0B1520; font-weight:700;
                     border-radius:14px; padding:9px 22px; }
QPushButton#accent:hover { background:#6AC2FF; }
QPushButton#small { padding:5px 14px; border-radius:11px;
                    font-size:13px; }
QComboBox { background:#26282D; border:1px solid #3A3C43;
            border-radius:10px; padding:6px 10px; color:#F2F3F5; }
QProgressBar { background:#33353B; border:none; border-radius:5px;
               height:10px; }
QScrollArea { border:none; background:transparent; }
"""

ACCENTS = {"light": "#FF6B4A", "dark": "#4DB8FF"}


def _drawn_icon(accent="#4DB8FF"):
    """The decided Halo mark — six rounded segments in a circle, the
    top one lit in the theme accent, on black — drawn in code so the
    window and tray always have the real icon even where the binary
    assets are not present (they cannot travel through every
    distribution channel; the packaged build embeds assets/halo.ico
    properly)."""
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
            color = QColor(accent) if i == 0 else QColor("#F4F7F5")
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


def app_icon(theme=None):
    root = os.path.abspath(os.path.join(os.path.dirname(__file__),
                                        "..", ".."))
    for rel in (os.path.join("assets", "halo.ico"),
                os.path.join("assets", "halo-icon-256.png")):
        path = os.path.join(root, rel)
        if os.path.isfile(path):
            return QIcon(path)
    return _drawn_icon(ACCENTS.get(theme or "dark", "#4DB8FF"))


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
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        header = QHBoxLayout()
        self.icon_label = QLabel()
        self.icon_label.setPixmap(
            app_icon(self.settings.get("theme")).pixmap(38, 38))
        header.addWidget(self.icon_label)
        title = QLabel("Halo")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch(1)
        settings_btn = QPushButton(t("settings"))
        settings_btn.clicked.connect(self._open_settings)
        header.addWidget(settings_btn)
        root.addLayout(header)

        self.drop_frame = QFrame()
        self.drop_frame.setObjectName("drop")
        self.drop_frame.setMinimumHeight(118)
        drop_layout = QVBoxLayout(self.drop_frame)
        drop_layout.setSpacing(4)
        lines = t("drop_here").split("\n")
        drop_title = QLabel(lines[0])
        drop_title.setObjectName("droptitle")
        drop_title.setAlignment(Qt.AlignCenter)
        drop_layout.addWidget(drop_title)
        if len(lines) > 1:
            drop_hint = QLabel(lines[1])
            drop_hint.setObjectName("dropmuted")
            drop_hint.setAlignment(Qt.AlignCenter)
            drop_layout.addWidget(drop_hint)
        add_row = QHBoxLayout()
        add_row.addStretch(1)
        add_btn = QPushButton(t("add_files"))
        add_btn.setObjectName("accent")
        add_btn.clicked.connect(self._browse)
        add_row.addWidget(add_btn)
        add_row.addStretch(1)
        drop_layout.addLayout(add_row)
        root.addWidget(self.drop_frame)

        jobs_title = QLabel(t("jobs"))
        jobs_title.setObjectName("section")
        root.addWidget(jobs_title)

        # One calm list of cards: staged files first, then job cards
        # (badge + name + thin progress bar + status + cancel).
        self.items_box = QVBoxLayout()
        self.items_box.setSpacing(10)
        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.addLayout(self.items_box)
        holder_layout.addStretch(1)
        items_area = QScrollArea()
        items_area.setWidgetResizable(True)
        items_area.setWidget(holder)
        root.addWidget(items_area, 1)

        bottom = QHBoxLayout()
        convert_btn = QPushButton(t("convert_all"))
        convert_btn.setObjectName("primary")
        convert_btn.clicked.connect(self._convert_all)
        bottom.addWidget(convert_btn, 1)
        clear_btn = QPushButton(t("clear_done"))
        clear_btn.clicked.connect(self._clear_finished)
        bottom.addWidget(clear_btn)
        root.addLayout(bottom)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(
            app_icon(self.settings.get("theme")), self)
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
        theme = self.settings.get("theme")
        self.setStyleSheet(DARK_QSS if theme == "dark" else LIGHT_QSS)
        icon = app_icon(theme)
        self.setWindowIcon(icon)
        if hasattr(self, "icon_label"):
            self.icon_label.setPixmap(icon.pixmap(38, 38))
        if hasattr(self, "tray"):
            self.tray.setIcon(icon)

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
        # Card per file (name + remove on top, format combo below):
        # a single horizontal row overflows and clips in RTL layouts.
        frame = QFrame()
        frame.setObjectName("card")
        card = QVBoxLayout(frame)
        top = QHBoxLayout()
        name = QLabel(os.path.basename(path))
        name.setWordWrap(True)
        name.setToolTip(path)
        top.addWidget(name, 1)
        remove = QPushButton(t("remove"))
        remove.setObjectName("small")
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
        entry = {"path": path, "combo": combo, "row": frame}
        remove.clicked.connect(lambda _=False, e=entry: self._unstage(e))
        self.items_box.addWidget(frame)
        self.staged.append(entry)

    def _remove_card(self, frame):
        self.items_box.removeWidget(frame)
        frame.deleteLater()

    def _unstage(self, entry):
        self.staged.remove(entry)
        self._remove_card(entry["row"])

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
        # Design card: coloured format badge, file name, a thin
        # rounded progress bar in the badge colour, a % / done label
        # and a small cancel button. A wrapping error line appears
        # under the row when a job fails — long error text must never
        # push the card off-screen or clip (the RTL bug from the
        # first Windows test).
        color = color_for(job.target_ext)
        frame = QFrame()
        frame.setObjectName("card")
        outer = QVBoxLayout(frame)
        outer.setSpacing(4)
        row = QHBoxLayout()
        badge = QLabel(job.target_ext.upper().lstrip("."))
        badge.setStyleSheet(
            "background:%s; color:%s; border-radius:8px; "
            "padding:3px 10px; font-weight:700; font-size:12px;"
            % (color.name(), text_on(color).name()))
        row.addWidget(badge)
        name = QLabel(os.path.basename(job.src))
        name.setWordWrap(True)
        name.setToolTip(job.src)
        row.addWidget(name)
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setTextVisible(False)
        bar.setStyleSheet(
            "QProgressBar::chunk { background:%s; border-radius:5px; }"
            % color.name())
        row.addWidget(bar, 1)
        pct = QLabel(t("status_queued"))
        pct.setMinimumWidth(52)
        pct.setAlignment(Qt.AlignCenter)
        row.addWidget(pct)
        cancel = QPushButton(t("cancel"))
        cancel.setObjectName("small")
        cancel.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        cancel.clicked.connect(lambda _=False, j=job: self.queue.cancel(j.id))
        row.addWidget(cancel)
        outer.addLayout(row)
        error = QLabel("")
        error.setWordWrap(True)
        error.hide()
        outer.addWidget(error)
        self.items_box.addWidget(frame)
        self.job_rows[job.id] = (job, bar, pct, cancel, frame, error)

    def _refresh_jobs(self):
        for job_id, (job, bar, pct, cancel, _frame, error) in \
                list(self.job_rows.items()):
            bar.setValue(job.progress)
            if job.status == DONE:
                text = t("status_done")
            elif job.status == FAILED:
                text = t("status_failed")
            elif job.status == CANCELLED:
                text = t("status_cancelled")
            elif job.status == RUNNING:
                text = "%d%%" % job.progress
            else:
                text = t("status_queued")
            if pct.text() != text:
                pct.setText(text)
            if job.status == FAILED and job.error:
                if error.text() != job.error:
                    error.setText(job.error)
                    error.show()
            cancel.setEnabled(job.status in ("queued", RUNNING))
            if job.status == DONE and not getattr(job, "_notified", False):
                job._notified = True
                if self.settings.get("notify_on_done") and self.tray:
                    self.tray.showMessage(
                        "Halo", "%s: %s" % (t("done_notify"), job.label()),
                        app_icon(), 4000)

    def _clear_finished(self):
        self.queue.clear_finished()
        for job_id, (job, _b, _p, _c, frame, _e) in \
                list(self.job_rows.items()):
            if job.status in (DONE, FAILED, CANCELLED):
                self._remove_card(frame)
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

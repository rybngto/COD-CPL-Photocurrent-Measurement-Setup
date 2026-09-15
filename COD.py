# -*- coding: utf-8 -*-
"""
COD (Chiro-Optical Device) measurement GUI.

Wavelength-resolved circularly polarized light (CPL) photocurrent
measurement with a SpectraPro-275 monochromator, a PEM-200
photoelastic modulator, an SR570 current preamplifier and an SR830
lock-in amplifier.

Author: Otgonbayar Erdene-Ochir, AK Meerholz, University of Cologne
License: see LICENSE in the repository root.

Plot layout (single canvas):
    Row 1 (small): X, Y, R, Theta
    Row 2 (large): I_DC, I_AC, I_L and I_R

Saved per wavelength: X, Y, R, Theta, I_AC, I_DC, I_L, I_R, g_ph.

Run:  python COD.py
"""

import os
import sys
import threading
import time

import numpy as np
import pandas as pd

from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
                             QLabel, QPushButton, QLineEdit, QGroupBox, QGridLayout,
                             QTextEdit, QCheckBox, QFileDialog)
from PyQt5.QtGui import QIcon, QPixmap
from PyQt5.QtCore import pyqtSignal, Qt, QTimer

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from matplotlib.gridspec import GridSpec

import _0_Core_Module as cm
import _0_Lockin_Module as lm
import _0_PEM_Module as pm
import _0_Mono_Module as mm
import config as cfg

ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


class CODInterface(QWidget):
    log_signal = pyqtSignal(str)
    plot_signal = pyqtSignal(object)  # payload dict for GUI-thread plotting

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"COD Measurement v{cfg.__version__}")
        self.resize(1400, 900)
        self.is_measuring = False
        self.dark_spectrum = {}
        self.dark_file_name = "None"

        icon_path = os.path.join(ASSET_DIR, "COD_icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.setupUI()
        self.log_signal.connect(self.log_status)
        self.plot_signal.connect(self.update_plots)

        QTimer.singleShot(100, self.load_lockin_settings)

    # -------------------------
    # Lock-in input shield grounding
    # -------------------------
    def _apply_shield_ground(self, lockin):
        """SR830 IGND: 0 = Float, 1 = Ground."""
        state = 1 if self.ground_check.isChecked() else 0
        lockin.SetGNDConfig(state)
        self.log_status(f"[Lock-in] Input shield: {'Ground' if state else 'Float'}")

    # -------------------------
    # CPL helpers
    # -------------------------
    def _extract_dc_voltage(self, row, wl_rounded, dc_col_name: str):
        """
        Return (v_dc_corr, source_name) or (None, None) if not available.
        Dark subtraction uses self.dark_spectrum entries: Aux_avg / Y_avg when relevant.
        """
        candidates = []
        if dc_col_name:
            candidates.append(dc_col_name)

        candidates += ["Aux1", "Aux", "AUX", "aux", "DC", "dc", "Vdc", "V_DC", "OAUX", "OAux", "AuxOut", "Aux_out"]

        dark = self.dark_spectrum.get(wl_rounded, {})

        for col in candidates:
            if col in row.index:
                try:
                    v = float(row[col])
                    if col.lower().startswith("aux"):
                        v_corr = v - float(dark.get("Aux_avg", 0.0))
                    elif col == "Y":
                        v_corr = v - float(dark.get("Y_avg", 0.0))
                    else:
                        v_corr = v - float(dark.get("Aux_avg", 0.0))
                    return v_corr, col
                except Exception:
                    pass

        return None, None

    @staticmethod
    def _safe_g(i_ac, i_dc, eps=1e-15):
        return (2.0 * i_ac) / i_dc if abs(i_dc) > eps else 0.0

    # -------------------------
    # GUI-thread methods
    # -------------------------
    def log_status(self, text):
        if hasattr(self, 'status_output') and self.status_output:
            self.status_output.append(text)

    def update_plots(self, payload: dict):
        """
        New layout:
        Row 1 (small): X, Y, R, Theta (4 plots)
        Row 2 (large): I_DC, I_AC, (I_L & I_R together) (3 plots)
        """
        try:
            self.figure.clear()

            # Grid: 2 rows, 12 cols -> easy control of relative sizes
            # Row1: 4 plots each span 3 cols (3+3+3+3 = 12)
            # Row2: 3 plots each span 4 cols (4+4+4 = 12)
            gs = GridSpec(nrows=2, ncols=12, figure=self.figure, height_ratios=[1, 2])

            ax_x     = self.figure.add_subplot(gs[0, 0:3])
            ax_y     = self.figure.add_subplot(gs[0, 3:6])
            ax_r     = self.figure.add_subplot(gs[0, 6:9])
            ax_theta = self.figure.add_subplot(gs[0, 9:12])

            ax_idc   = self.figure.add_subplot(gs[1, 0:4])
            ax_iac   = self.figure.add_subplot(gs[1, 4:8])
            ax_ilr   = self.figure.add_subplot(gs[1, 8:12])

            wl = payload["wavelengths"]

            # helper for errorbar-style per wavelength
            def plot_series(ax, raw_list, avg_list, label, color):
                ax.clear()
                for i, w in enumerate(wl):
                    y_mean = float(np.mean(raw_list[i])) if len(raw_list[i]) else 0.0
                    y_std  = float(np.std(raw_list[i])) if len(raw_list[i]) else 0.0
                    ax.errorbar(w, y_mean, yerr=y_std, fmt='o', color=color, markersize=3, alpha=0.5)
                ax.plot(wl, avg_list, color=color, linewidth=2, label=label)
                ax.set_ylabel(label)
                ax.legend(loc="upper right")

            # Row 1: X, Y, R, Theta (small)
            plot_series(ax_x,     payload["x_raw"],     payload["x_avg"],     "X",     "tab:blue")
            plot_series(ax_y,     payload["y_raw"],     payload["y_avg"],     "Y",     "tab:red")
            plot_series(ax_r,     payload["r_raw"],     payload["r_avg"],     "R",     "tab:orange")
            plot_series(ax_theta, payload["t_raw"],     payload["t_avg"],     "Theta", "tab:green")

            # Row 2: I_DC, I_AC (large)
            plot_series(ax_idc, payload["idc_raw"], payload["idc_avg"], "I_DC (A)", "tab:purple")
            plot_series(ax_iac, payload["iac_raw"], payload["iac_avg"], "I_AC (A)", "tab:blue")

            # Row 2: I_L and I_R together (large)
            ax_ilr.clear()
            # I_L
            for i, w in enumerate(wl):
                m = float(np.mean(payload["il_raw"][i])) if len(payload["il_raw"][i]) else 0.0
                s = float(np.std(payload["il_raw"][i])) if len(payload["il_raw"][i]) else 0.0
                ax_ilr.errorbar(w, m, yerr=s, fmt='o', color="tab:green", markersize=3, alpha=0.35)
            ax_ilr.plot(wl, payload["il_avg"], color="tab:green", linewidth=2, label="I_L (A)")

            # I_R
            for i, w in enumerate(wl):
                m = float(np.mean(payload["ir_raw"][i])) if len(payload["ir_raw"][i]) else 0.0
                s = float(np.std(payload["ir_raw"][i])) if len(payload["ir_raw"][i]) else 0.0
                ax_ilr.errorbar(w, m, yerr=s, fmt='o', color="tab:red", markersize=3, alpha=0.35)
            ax_ilr.plot(wl, payload["ir_avg"], color="tab:red", linewidth=2, label="I_R (A)")

            ax_ilr.set_ylabel("I_L / I_R (A)")
            ax_ilr.legend(loc="upper right")
            for ax in (ax_idc, ax_iac, ax_ilr):
                ax.set_xlabel("Wavelength (nm)")

            # Footer: show last g_ph + DC source
            if payload.get("g_last", None) is not None:
                self.footer_label.setText(
                    f"Status: Measuring | Dark File: {self.dark_file_name} | "
                    f"g_ph(last) = {payload['g_last']:.4g} | DC = {payload.get('dc_last', 'n/a')}"
                )

            self.canvas.draw_idle()
        except Exception as e:
            self.log_signal.emit(f"[Warn] Plot update failed: {e}")

    # -------------------------
    # UI Layout
    # -------------------------
    def setupUI(self):
        main_layout = QHBoxLayout()
        control_panel = QVBoxLayout()
        control_panel.addWidget(self.createMonoGroup())
        control_panel.addWidget(self.createLockinGroup())
        control_panel.addWidget(self.createPEMGroup())
        control_panel.addWidget(self.createControlButtons())
        control_panel.addStretch()

        plot_panel = QVBoxLayout()
        header_layout = QHBoxLayout()
        header_text = QLabel("AK Meerholz Group")
        header_text.setStyleSheet("font-weight: bold; font-size: 14pt;")
        self.logo_label = QLabel()
        self.logo_pixmap = QPixmap(os.path.join(ASSET_DIR, "AKM_logo.png"))
        if not self.logo_pixmap.isNull():
            self.logo_label.setPixmap(self.logo_pixmap.scaledToHeight(60, Qt.SmoothTransformation))
        version_label = QLabel(f"v{cfg.__version__}")
        version_label.setStyleSheet("color: gray;")

        header_layout.addWidget(header_text)
        header_layout.addStretch()
        header_layout.addWidget(self.logo_label)
        header_layout.addWidget(version_label, alignment=Qt.AlignBottom)

        self.figure = Figure(tight_layout=True)
        self.canvas = FigureCanvas(self.figure)

        self.footer_label = QLabel(f"Status: System Ready | Dark File: {self.dark_file_name}")
        self.footer_label.setStyleSheet("font-size: 10pt; color: gray;")

        plot_panel.addLayout(header_layout)
        plot_panel.addWidget(self.canvas, stretch=10)
        plot_panel.addWidget(self.footer_label)

        main_layout.addLayout(control_panel, 2)
        main_layout.addLayout(plot_panel, 8)
        self.setLayout(main_layout)

    def createMonoGroup(self):
        group = QGroupBox("Monochromator Settings")
        layout = QGridLayout()
        self.start_wl = QLineEdit(str(cfg.DEFAULT_START_WL_NM))
        self.end_wl = QLineEdit(str(cfg.DEFAULT_END_WL_NM))
        self.wl_interval = QLineEdit(str(cfg.DEFAULT_STEP_NM))
        layout.addWidget(QLabel("Start [nm]"), 0, 0); layout.addWidget(self.start_wl, 0, 1)
        layout.addWidget(QLabel("End [nm]"), 1, 0); layout.addWidget(self.end_wl, 1, 1)
        layout.addWidget(QLabel("Step [nm]"), 2, 0); layout.addWidget(self.wl_interval, 2, 1)
        group.setLayout(layout)
        return group

    def createLockinGroup(self):
        group = QGroupBox("Lock-In Settings")
        layout = QGridLayout()
        self.lockin_fields = {}
        labels = ["Dynamic Reserve", "Sensitivity", "Time Constant", "Reference Source",
                  "Low Pass Filter Scope", "Input Notch Filter", "Reference Frequency", "Harmonic", "Phase"]
        for i, label in enumerate(labels):
            field = QLineEdit("0")
            layout.addWidget(QLabel(label), i, 0)
            layout.addWidget(field, i, 1)
            self.lockin_fields[label] = field

        self.auto_gain_check = QCheckBox("Auto Gain"); self.auto_gain_check.setChecked(True)
        self.auto_reserve_check = QCheckBox("Auto Reserve"); self.auto_reserve_check.setChecked(True)
        self.auto_phase_check = QCheckBox("Auto Phase"); self.auto_phase_check.setChecked(True)
        self.ground_check = QCheckBox("Shield Ground"); self.ground_check.setChecked(True)

        layout.addWidget(self.auto_gain_check, 9, 0); layout.addWidget(self.auto_reserve_check, 9, 1)
        layout.addWidget(self.auto_phase_check, 10, 0); layout.addWidget(self.ground_check, 10, 1)
        group.setLayout(layout)
        return group

    def createPEMGroup(self):
        group = QGroupBox("PEM Settings")
        layout = QGridLayout()
        self.pem_retardance = QLineEdit(str(cfg.DEFAULT_RETARDANCE_WAVES))
        self.pem_delay = QLineEdit(str(cfg.DEFAULT_DELAY_S))

        self.pa_sens = QLineEdit(str(cfg.DEFAULT_SR570_SENS_A_PER_V))  # A/V
        self.dc_col = QLineEdit("Aux1")           # where DC is stored in data row

        layout.addWidget(QLabel("Retardance [waves]"), 0, 0); layout.addWidget(self.pem_retardance, 0, 1)
        layout.addWidget(QLabel("Delay Time [s]"), 1, 0); layout.addWidget(self.pem_delay, 1, 1)
        layout.addWidget(QLabel("SR570 Sens [A/V]"), 2, 0); layout.addWidget(self.pa_sens, 2, 1)
        layout.addWidget(QLabel("DC column name"), 3, 0); layout.addWidget(self.dc_col, 3, 1)

        group.setLayout(layout)
        return group

    def createControlButtons(self):
        group = QGroupBox("Control Panel")
        layout = QVBoxLayout()
        btn_grid = QGridLayout()
        self.start_btn = QPushButton("Start"); self.start_btn.clicked.connect(self.start_measurement)
        self.stop_btn = QPushButton("Stop"); self.stop_btn.clicked.connect(self.stop_measurement)
        self.save_btn = QPushButton("Save Data"); self.save_btn.clicked.connect(self.save_data)
        self.load_dark_btn = QPushButton("Load Dark File"); self.load_dark_btn.clicked.connect(self.load_dark_file)

        self.start_btn.setStyleSheet("background-color: #d4edda; font-weight: bold; height: 30px;")
        self.stop_btn.setStyleSheet("background-color: #f8d7da; height: 30px;")

        btn_grid.addWidget(self.start_btn, 0, 0); btn_grid.addWidget(self.stop_btn, 0, 1)
        btn_grid.addWidget(self.save_btn, 1, 0); btn_grid.addWidget(self.load_dark_btn, 1, 1)

        self.status_output = QTextEdit(); self.status_output.setReadOnly(True)
        layout.addLayout(btn_grid); layout.addWidget(self.status_output)
        group.setLayout(layout)
        return group

    # -------------------------
    # Startup / dark file
    # -------------------------
    def load_lockin_settings(self):
        try:
            lockin = lm.SR830(); mono = mm.SpectraPro275()
            lockin.SetInputConfig(0); lockin.SetRefSour(0); lockin.SetRefHarm(1); lockin.SetReserve(2)
            lockin.SetTimeConst(9); lockin.SetSlope(0); lockin.SetLineNotch(3)
            lockin.SetSyncFilter(1); lockin.SetSens(14); lockin.SetRefPhas(cm.CD_REFERENCE_PHASE_1F)

            try:
                self._apply_shield_ground(lockin)
            except Exception as e:
                self.log_status(f"[Warn] Ground cmd failed: {e}")

            self.lockin_fields["Reference Source"].setText("0")
            self.lockin_fields["Harmonic"].setText("1")
            self.lockin_fields["Dynamic Reserve"].setText("2")
            self.lockin_fields["Time Constant"].setText("9")
            self.lockin_fields["Low Pass Filter Scope"].setText("0")
            self.lockin_fields["Input Notch Filter"].setText("3")
            self.lockin_fields["Sensitivity"].setText("14")
            self.lockin_fields["Phase"].setText(str(lockin.GetRefPhas()))
            self.lockin_fields["Reference Frequency"].setText(str(lockin.GetRefFreq()))

            wl = mono.get_wl()
            self.log_status(f"[System] Monochromator at {wl} nm.")
            self.log_status("[System] Settings applied successfully.")
        except Exception as e:
            self.log_status(f"[Error] Initial Set failed: {e}")

    def load_dark_file(self):
        """Load a dark baseline CSV previously written by save_data()."""
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Dark Data", "", "CSV Files (*.csv)")
        if file_path:
            try:
                df = pd.read_csv(file_path)
                df.iloc[:, 0] = df.iloc[:, 0].round(1)
                self.dark_spectrum = df.set_index(df.columns[0]).to_dict('index')
                self.dark_file_name = os.path.basename(file_path)
                self.footer_label.setText(f"Status: Ready | Dark File: {self.dark_file_name}")
                self.log_status(f"Loaded dark baseline: {len(self.dark_spectrum)} points.")
            except Exception as e:
                self.log_status(f"Load Error: {e}")

    # -------------------------
    # Measurement control
    # -------------------------
    def start_measurement(self):
        if self.is_measuring:
            return
        # Read all GUI values here, in the GUI thread.
        try:
            params = {
                "start": float(self.start_wl.text()),
                "end": float(self.end_wl.text()),
                "interval": float(self.wl_interval.text()),
                "retardance": float(self.pem_retardance.text()),
                "delay": float(self.pem_delay.text()),
            }
        except ValueError as e:
            self.log_status(f"[Error] Invalid input: {e}")
            return
        try:
            params["pa_factor"] = float(self.pa_sens.text())
        except ValueError:
            params["pa_factor"] = cfg.DEFAULT_SR570_SENS_A_PER_V
            self.log_status(f"[Warn] Invalid SR570 Sens; using {params['pa_factor']} A/V")
        params["dc_col_name"] = self.dc_col.text().strip()
        params["auto_gain"] = self.auto_gain_check.isChecked()

        self.is_measuring = True
        threading.Thread(target=self.run_measurement, args=(params,), daemon=True).start()

    def stop_measurement(self):
        self.is_measuring = False
        self.log_status("[System] Stop command sent.")

    def run_measurement(self, params):
        start, end, interval = params["start"], params["end"], params["interval"]
        steps = int(round((end - start) / interval)) + 1
        pa_factor = params["pa_factor"]
        dc_col_name = params["dc_col_name"]

        try:
            lockin = lm.SR830()
            mono = mm.SpectraPro275()
            pem = pm.PEM200()
        except Exception as e:
            self.log_signal.emit(f"[Error] Instrument connection failed: {e}")
            self.is_measuring = False
            return
        instruments = (mono, pem, lockin)

        # original channels
        self.wavelengths, self.x_vals, self.y_vals, self.r_vals, self.theta_vals = [], [], [], [], []
        self.avg_x, self.avg_y, self.avg_r, self.avg_theta = [], [], [], []

        # CPL derived
        self.I_AC_vals, self.I_DC_vals, self.I_L_vals, self.I_R_vals = [], [], [], []
        self.avg_I_AC, self.avg_I_DC, self.avg_I_L, self.avg_I_R, self.avg_gph, self.dc_source_used = [], [], [], [], [], []
        self.avg_aux = []  # DC voltage (V), used as Aux_avg in dark files

        for i in range(steps):
            if not self.is_measuring: break
            wl = start + i * interval
            wl_r = round(wl, 1)
            self.log_signal.emit(f"Wavelength: {wl} nm")

            try:
                if params["auto_gain"]:
                    lockin.SetAutoGain()
                time.sleep(params["delay"])

                xs, ys, rs, ts = [], [], [], []
                I_ACs, I_DCs, I_Ls, I_Rs, gphs, v_dcs = [], [], [], [], [], []
                dc_used_local = None

                for _ in range(cfg.N_REPEATS_PER_WAVELENGTH):
                    time.sleep(0.1)
                    data = cm.sweep_measure(start_wl=wl, retardance=params["retardance"],
                                            increment=0, steps=1, delay=0.05,
                                            instruments=instruments, plot=False)
                    val = data.iloc[0]
                    dark = self.dark_spectrum.get(wl_r, {'X_avg': 0, 'R_avg': 0, 'Y_avg': 0, 'Aux_avg': 0})

                    # --- original channels (dark-corrected) ---
                    x_corr = float(val['X']) - float(dark.get('X_avg', 0))
                    y_val  = float(val['Y']) if 'Y' in val else 0.0
                    y_corr = y_val - float(dark.get('Y_avg', 0))
                    r_corr = float(val['R']) - float(dark.get('R_avg', 0))
                    t_val  = float(val['Theta']) if 'Theta' in val else 0.0

                    xs.append(x_corr); ys.append(y_corr); rs.append(r_corr); ts.append(t_val)

                    # --- CPL reconstruction ---
                    I_AC = x_corr * pa_factor * cfg.I_AC_SCALE  # (I_L - I_R)/2
                    v_dc_corr, src = self._extract_dc_voltage(val, wl_r, dc_col_name)
                    if v_dc_corr is None:
                        self.log_signal.emit(f"[Warn] DC missing at {wl} nm (repeat skipped)")
                        continue
                    if dc_used_local is None: dc_used_local = src
                    v_dcs.append(v_dc_corr)

                    I_DC = v_dc_corr * pa_factor  # (I_L + I_R)/2
                    I_L = I_DC + I_AC
                    I_R = I_DC - I_AC
                    gph = self._safe_g(I_AC, I_DC)

                    I_ACs.append(I_AC); I_DCs.append(I_DC); I_Ls.append(I_L); I_Rs.append(I_R); gphs.append(gph)

                if len(I_DCs) == 0:
                    self.log_signal.emit(f"[Warn] No valid DC at {wl} nm -> skipping wavelength")
                    continue

                self.wavelengths.append(wl)

                self.x_vals.append(xs); self.y_vals.append(ys); self.r_vals.append(rs); self.theta_vals.append(ts)
                self.avg_x.append(float(np.mean(xs)) if len(xs) else 0.0)
                self.avg_y.append(float(np.mean(ys)) if len(ys) else 0.0)
                self.avg_r.append(float(np.mean(rs)) if len(rs) else 0.0)
                self.avg_theta.append(float(np.mean(ts)) if len(ts) else 0.0)

                self.I_AC_vals.append(I_ACs); self.I_DC_vals.append(I_DCs)
                self.I_L_vals.append(I_Ls); self.I_R_vals.append(I_Rs)

                self.avg_I_AC.append(float(np.mean(I_ACs)) if len(I_ACs) else 0.0)
                self.avg_I_DC.append(float(np.mean(I_DCs)) if len(I_DCs) else 0.0)
                self.avg_I_L.append(float(np.mean(I_Ls)) if len(I_Ls) else 0.0)
                self.avg_I_R.append(float(np.mean(I_Rs)) if len(I_Rs) else 0.0)
                self.avg_gph.append(float(np.mean(gphs)) if len(gphs) else 0.0)
                self.dc_source_used.append(dc_used_local if dc_used_local else "None")
                self.avg_aux.append(float(np.mean(v_dcs)))

                payload = {
                    "wavelengths": list(self.wavelengths),

                    # Row1 raw/avg
                    "x_raw": self.x_vals, "x_avg": self.avg_x,
                    "y_raw": self.y_vals, "y_avg": self.avg_y,
                    "r_raw": self.r_vals, "r_avg": self.avg_r,
                    "t_raw": self.theta_vals, "t_avg": self.avg_theta,

                    # Row2 raw/avg
                    "idc_raw": self.I_DC_vals, "idc_avg": self.avg_I_DC,
                    "iac_raw": self.I_AC_vals, "iac_avg": self.avg_I_AC,
                    "il_raw":  self.I_L_vals,  "il_avg":  self.avg_I_L,
                    "ir_raw":  self.I_R_vals,  "ir_avg":  self.avg_I_R,

                    "g_last": self.avg_gph[-1] if len(self.avg_gph) else None,
                    "dc_last": self.dc_source_used[-1] if len(self.dc_source_used) else None
                }

                self.plot_signal.emit(payload)

            except Exception as e:
                self.log_signal.emit(f"Error: {e}")
                break

        self.is_measuring = False
        self.log_signal.emit("[System] Measurement finished.")

    # -------------------------
    # Save
    # -------------------------
    def save_data(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Data", "", "CSV Files (*.csv)")
        if file_path and getattr(self, "wavelengths", None):
            df = pd.DataFrame({
                'Wavelength': self.wavelengths,
                'X_avg': self.avg_x,
                'Y_avg': self.avg_y,
                'R_avg': self.avg_r,
                'Theta_avg': self.avg_theta,
                'Aux_avg': self.avg_aux,

                'I_AC_(IL-IR)/2_A': self.avg_I_AC,
                'I_DC_(IL+IR)/2_A': self.avg_I_DC,
                'I_L_A': self.avg_I_L,
                'I_R_A': self.avg_I_R,
                'g_ph': self.avg_gph,
                'DC_source': self.dc_source_used
            })
            df.to_csv(file_path, index=False)
            self.log_status(f"Saved: {file_path}")

    def apply_lockin_settings(self):
        try:
            lockin = lm.SR830()
            lockin.SetReserve(int(self.lockin_fields["Dynamic Reserve"].text()))
            lockin.SetSens(int(self.lockin_fields["Sensitivity"].text()))
            lockin.SetTimeConst(int(self.lockin_fields["Time Constant"].text()))
            lockin.SetRefPhas(float(self.lockin_fields["Phase"].text()))
            self._apply_shield_ground(lockin)
        except Exception as e:
            self.log_status(f"[Warn] Applying lock-in settings failed: {e}")


# Backwards-compatible name used in earlier versions
EQEInterface = CODInterface


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = CODInterface()
    window.show()
    sys.exit(app.exec_())

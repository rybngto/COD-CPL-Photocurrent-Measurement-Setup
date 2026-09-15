# -*- coding: utf-8 -*-
"""
Core routines for the COD (Chiro-Optical Device) setup: instrument
synchronisation, single-point acquisition, file helpers and plots.

Author: Otgonbayar Erdene-Ochir, AK Meerholz, University of Cologne
Created: 2023-01-11
License: see LICENSE in the repository root.
"""

import datetime
import os
import time
from time import sleep

import matplotlib.pyplot as plt
import pandas as pd

import _0_Lockin_Module as lm
import _0_Mono_Module as mm
import _0_PEM_Module as pm
from config import CD_REFERENCE_PHASE_1F  # re-exported for COD.py

# Column order returned by sweep_measure. SR830.SNAP_dir() returns
# X, Y, R, Theta, Aux In 1 (DC photocurrent from SR570), reference frequency.
SWEEP_COLUMNS = ['Wavelength', 'Amplitude', 'X', 'Y', 'R', 'Theta', 'Aux1', 'Frequency']


# ---------------------------------------------------------------------------
# Instrument synchronisation
# ---------------------------------------------------------------------------
def status_machines():
    """Print the current state of all instruments."""
    mono = mm.SpectraPro275()
    lockin = lm.SR830()
    pem = pm.PEM200()
    print("----Monochromator----")
    mono.get_wl()
    mono.get_scan_speed()
    mono.get_grating()
    print("-------Lock-in-------")
    lockin.GetInterface()
    lockin.GetRefFreq()
    lockin.GetRefSour()
    lockin.GetRefHarm()
    lockin.GetRefPhas()
    lockin.GetReserve()
    lockin.GetTimeConst()
    lockin.GetSlope()
    lockin.GetSyncFilter()
    lockin.GetSens()
    print("---------PEM---------")
    pem.get_freq()
    pem.get_amplit()
    sleep(0.05)
    print("------------Command Done!--------------")


def reset_machines():
    """Set all instruments to the measurement start configuration."""
    mono = mm.SpectraPro275()
    mono.set_wl(400.0)
    mono.set_scan_speed(100.0)
    mono.set_grating(2)
    sleep(0.05)

    lockin = lm.SR830()
    lockin.SetRefSour(0)       # external reference (PEM)
    lockin.SetInputConfig(0)   # voltage input A
    lockin.SetRefHarm(1)       # 1f detection
    lockin.SetReserve(2)       # low noise
    lockin.SetTimeConst(9)     # 300 ms
    lockin.SetSlope(0)         # 6 dB/oct
    lockin.SetLineNotch(3)     # both notch filters
    lockin.SetSens(14)         # 100 uV
    lockin.SetRefPhas(CD_REFERENCE_PHASE_1F)
    lockin.SetSyncFilter(1)
    sleep(0.05)

    pem = pm.PEM200()
    pem.set_amplit(amplitude=400.0)
    print("All machines are set to initial position")
    print("------------Command Done!--------------")


def idle_machines(bottom=True):
    """bottom=True: park monochromator and set PEM idle.
    bottom=False: report monochromator state and take PEM out of idle."""
    mono = mm.SpectraPro275()
    pem = pm.PEM200()
    if bottom:
        mono.set_wl(0.0)
        mono.set_scan_speed(100.0)
        mono.set_grating(2)
        pem.set_idle(True)
        print("All machines are set to idle position")
    else:
        mono.get_wl()
        mono.get_scan_speed()
        mono.get_grating()
        pem.set_idle(False)
        pem.get_amplit()
        sleep(0.05)
    print("------------Command Done!--------------")


# ---------------------------------------------------------------------------
# Acquisition
# ---------------------------------------------------------------------------
def sweep_measure(start_wl, retardance, increment, steps, delay,
                  instruments=None, plot=True):
    """Step wavelength and PEM amplitude together and record SR830 SNAP data.

    Parameters
    ----------
    start_wl, increment : float
        Wavelength start and step in nm.
    retardance : float
        PEM retardance in waves (0.25 = quarter-wave).
    steps : int
        Number of points.
    delay : float
        Settling time in s after each move.
    instruments : tuple (mono, pem, lockin), optional
        Reuse open instrument sessions. If None, new sessions are opened.
    plot : bool
        Show a live matplotlib plot. Use False inside a GUI worker thread.
    """
    if instruments is None:
        mono, pem, lockin = mm.SpectraPro275(), pm.PEM200(), lm.SR830()
    else:
        mono, pem, lockin = instruments

    rows = []
    for i in range(steps):
        wl = start_wl + i * increment
        mono.goto_wl_steps(wl)
        time.sleep(delay)

        amplitude = wl * retardance
        pem.set_amplit(amplitude)
        time.sleep(delay)

        values = lockin.SNAP_dir()
        print(values)
        print("-" * 56)
        rows.append([wl, amplitude] + [float(v) for v in values])
        data = pd.DataFrame(rows, columns=SWEEP_COLUMNS)

        if plot:
            sweep_plot(data, Wavelength='Wavelength', X='X', Y='Y', R='R', Theta='Theta')

    print(data.to_string(index=False, header=True, justify='center', col_space=12))
    print("------------Command Done!--------------")
    return data


# ---------------------------------------------------------------------------
# File helpers
# ---------------------------------------------------------------------------
def makeDir(path, add_timestamp=True):
    if add_timestamp:
        path = path + datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S') + '/'
    os.makedirs(path)
    return path


def saveData_csv(save_path, data_name, data):
    pd.DataFrame(data).to_csv(os.path.join(save_path, data_name),
                              index=False, header=True, sep=';')


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------
def _four_panel(data, Wavelength, X, Y, R, Theta):
    data[[X, Y, R, Theta]] = data[[X, Y, R, Theta]].apply(pd.to_numeric)
    fig, axs = plt.subplots(2, 2, figsize=(10, 8))
    colors = ['blue', 'red', 'green', 'purple']
    labels = ['X (V)', 'Y (V)', 'R (V)', 'Theta (deg)']
    for i, col in enumerate([X, Y, R, Theta]):
        ax = axs[i // 2, i % 2]
        ax.plot(data[Wavelength], data[col], marker='o', linestyle='-', color=colors[i])
        ax.set_xlabel('Wavelength (nm)', fontsize=14)
        ax.set_ylabel(labels[i], color=colors[i], fontsize=14)
        ax.tick_params(axis='both', which='major', labelsize=12)
    plt.subplots_adjust(left=0.1, right=0.9, bottom=0.1, top=0.9, wspace=0.4, hspace=0.4)
    return fig


def sweep_plot(data, Wavelength, X, Y, R, Theta):
    _four_panel(data, Wavelength, X, Y, R, Theta)
    plt.show()
    plt.close()


def end_plot(data, Wavelength, X, Y, R, Theta, save_path=None, devName=None):
    fig = _four_panel(data, Wavelength, X, Y, R, Theta)
    if devName:
        fig.suptitle(devName, fontsize=16)
    if save_path and devName:
        plt.savefig(os.path.join(save_path, devName + ".png"), transparent=False, dpi=500)
    plt.show()
    plt.close()


# ---------------------------------------------------------------------------
# Example usage
# ---------------------------------------------------------------------------
# status_machines()
# reset_machines()
# idle_machines(bottom=True)

# -*- coding: utf-8 -*-
"""
Central configuration for the COD (Chiro-Optical Device) control software.

Edit this file to match your own instruments before the first run.
All setup-specific values live here, so the driver modules stay generic.
"""

__version__ = "1.1.0"

# ---------------------------------------------------------------------------
# Instrument VISA addresses
# Check the addresses with NI MAX or `pyvisa.ResourceManager().list_resources()`.
# ---------------------------------------------------------------------------
INSTRUMENT_ADDRESSES = {
    "SR830": "GPIB0::8::INSTR",          # Stanford Research Systems SR830 lock-in
    "PEM200": "ASRL3::INSTR",            # Hinds Instruments PEM-200 controller
    "SpectraPro275": "ASRL13::INSTR",    # Acton Research SpectraPro-275 monochromator
}

# VISA timeouts in milliseconds (values used on the original setup)
VISA_TIMEOUT_MS = {
    "SR830": 1_000_000,
    "PEM200": 10_000,
    "SpectraPro275": 10_000_000,
}

# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------
# Lock-in reference phase for the 1f (CPL) channel, in degrees.
# Calibrated 2026-05-15 at 700 nm, quarter-wave retardance, (R,R)-ProSQ-C5.
# Recalibrate for every new optical alignment.
CD_REFERENCE_PHASE_1F = -90.14

# Scale factor applied to the dark-corrected lock-in X signal before it is
# stored as I_AC = (I_L - I_R)/2. The default of 1.0 reproduces the behaviour
# of the original script. See README ("Photocurrent reconstruction") for the
# Bessel-function correction that relates X (rms) to (I_L - I_R)/2.
I_AC_SCALE = 1.0

# ---------------------------------------------------------------------------
# Default GUI values
# ---------------------------------------------------------------------------
DEFAULT_START_WL_NM = 450.0
DEFAULT_END_WL_NM = 860.0
DEFAULT_STEP_NM = 10.0
DEFAULT_RETARDANCE_WAVES = 0.25
DEFAULT_DELAY_S = 1.0
DEFAULT_SR570_SENS_A_PER_V = 1e-6
N_REPEATS_PER_WAVELENGTH = 3

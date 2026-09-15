# -*- coding: utf-8 -*-
"""
COD PEM control check: CPL control experiments at a fixed wavelength.

Part of COD (Chiro-Optical Device) control software.
Author: Otgonbayar Erdene-Ochir, AK Meerholz, University of Cologne
License: see LICENSE in the repository root.

SR830.SNAP_dir() returns [X, Y, R, Theta(deg), Aux In 1 (V), f(Hz)].

The script records the lock-in output for three conditions:
  (1) PEM off.
  (2) PEM on, retardance at the first zero of J1 (rho = 0.6098 waves).
      The PEM is running, but the 1f CPL signal vanishes.
  (3) PEM on, quarter-wave retardance (rho = 0.25). CPL-sensitive condition.

Background:
  For a peak retardation A0 = 2*pi*rho, the 1f signal scales with J1(A0).
  J1(pi/2) = 0.567 (rho = 0.25), J1(pi) = 0.285 (rho = 0.50),
  J1(3.832) = 0 (rho = 0.6098).
  Note that rho = 0.50 is NOT a null: it gives about half of the
  quarter-wave signal.

Notes:
  - rho = 0 destabilises the PEM crystal oscillator. Do not use.
  - rho = 1.00 exceeds the amplitude limit (about 652 nm for this crystal).
  - The PEM serial buffer is flushed after every command that produces
    a response. This prevents an off-by-one readback error.

PEM state is set automatically. No manual intervention is required.
"""

import time
import numpy as np
import matplotlib.pyplot as plt
import pyvisa

import _0_Lockin_Module as lm
import _0_Mono_Module as mm
import _0_PEM_Module as pm

# -------------------------
# Settings
# -------------------------
WL_NM          = 779.0   # nm  - measurement wavelength
N_REPEATS      = 50      # number of lock-in reads per condition
SETTLE_S       = 10.0    # seconds to wait after changing PEM state
SAMPLE_DELAY_S = 0.15    # seconds between individual reads
EXPECTED_F_HZ  = 50_000  # expected PEM modulation frequency (Hz)
RHO_NULL       = 0.6098  # first zero of J1 (waves); 475 nm at 779 nm
RHO_CPL        = 0.25    # quarter-wave (waves)
F_TOLERANCE_HZ = 2_000   # warn if measured f deviates more than this


# -------------------------
# PEM buffer helpers
# -------------------------
def flush_pem(pem_obj):
    """Drain all pending responses from the PEM serial buffer."""
    try:
        while True:
            pem_obj.pem.read()
    except pyvisa.errors.VisaIOError:
        pass  # buffer empty


def pem_set_amp(pem_obj, amplitude_nm):
    """Write amplitude, then verify with a clean readback."""
    pem_obj.pem.write(f":MOD:AMP {amplitude_nm:.4f}")
    time.sleep(0.5)
    amp_rb  = pem_obj.pem.query(":MOD:AMP?").strip()
    freq_rb = pem_obj.pem.query(":MOD:FREQ?").strip()
    print(f"[PEM] AMP  readback: {amp_rb}")
    print(f"[PEM] FREQ readback: {freq_rb}")
    return amp_rb, freq_rb


# -------------------------
# Lock-in helpers
# -------------------------
def stats(arr):
    arr = np.array(arr, dtype=float)
    return float(np.mean(arr)), float(np.std(arr))


def read_snap(lockin):
    """Return X, Y, R, Phi_deg, f_Hz from a single SNAP_dir call.

    SNAP_dir order: X, Y, R, Theta, Aux In 1, f. Aux In 1 (index 4) is skipped.
    """
    s = lockin.SNAP_dir()
    X   = float(str(s[0]).strip())
    Y   = float(str(s[1]).strip())
    R   = float(str(s[2]).strip())
    Phi = float(str(s[3]).strip())
    f   = float(str(s[5]).strip())
    return X, Y, R, Phi, f


def measure_condition(lockin, label):
    """Acquire N_REPEATS reads, print statistics, and plot results."""
    print(f"\n[Acquire] Settling {SETTLE_S:.1f} s after PEM change ...")
    time.sleep(SETTLE_S)

    Xs, Ys, Rs, Phis, fs = [], [], [], [], []

    for i in range(N_REPEATS):
        X, Y, R, Phi, f = read_snap(lockin)
        Xs.append(X); Ys.append(Y); Rs.append(R)
        Phis.append(Phi); fs.append(f)
        time.sleep(SAMPLE_DELAY_S)
        print(f"  read {i+1:>3}/{N_REPEATS}  X={X:.5g}  Y={Y:.5g}  R={R:.5g}", end="\r")

    print()

    Xm, Xsd = stats(Xs)
    Ym, Ysd = stats(Ys)
    Rm, Rsd = stats(Rs)
    Pm, Psd = stats(Phis)
    fm, fsd = stats(fs)

    # --- Reference frequency sanity check ---
    if abs(fm - EXPECTED_F_HZ) > F_TOLERANCE_HZ:
        print(f"\n[WARN] Lock-in frequency {fm:.1f} Hz is far from expected "
              f"{EXPECTED_F_HZ:.0f} Hz -- PEM may not be locked! Data below is unreliable.")

    print("\n" + "="*95)
    print(label)
    print("="*95)
    print(f"X (1f):   {Xm:.6g} +/- {Xsd:.3g}   <-- CPL channel")
    print(f"Y:        {Ym:.6g} +/- {Ysd:.3g}   (diagnostic)")
    print(f"R:        {Rm:.6g} +/- {Rsd:.3g}")
    print(f"Phi (deg):{Pm:.6g} +/- {Psd:.3g}")
    print(f"f (Hz):   {fm:.6g} +/- {fsd:.3g}")

    idx = np.arange(len(Xs))

    fig, ax = plt.subplots()
    ax.plot(idx, Xs, marker='o', linestyle='-', label='X')
    ax.plot(idx, Ys, marker='o', linestyle='-', label='Y')
    ax.plot(idx, Rs, marker='o', linestyle='-', label='R')
    ax.set_title(label + "  (SNAP_dir)")
    ax.set_xlabel("read index")
    ax.set_ylabel("lock-in output (V or internal units)")
    ax.legend()
    fig.tight_layout()
    plt.show()

    fig2, ax2 = plt.subplots()
    ax2.plot(idx, Phis, marker='o', linestyle='-')
    ax2.set_title(label + "  Phase (Phi)")
    ax2.set_xlabel("read index")
    ax2.set_ylabel("Phi (deg)")
    fig2.tight_layout()
    plt.show()

    return {
        "label": label,
        "X": (Xm, Xsd),
        "Y": (Ym, Ysd),
        "R": (Rm, Rsd),
        "Phi": (Pm, Psd),
        "f":  (fm, fsd),
    }


# -------------------------
# Main routine
# -------------------------
def main():
    print("\nCPL control experiments @ 779 nm  -- automatic PEM control")

    # --- Instruments ---
    lockin = lm.SR830()
    pem    = pm.PEM200()
    flush_pem(pem)   # clear IDN response left in buffer after __init__

    try:
        mono = mm.SpectraPro275()
        mono.set_wl(WL_NM)
        print(f"[Mono] set_wl({WL_NM} nm)")
    except Exception as e:
        print(f"[Warn] Mono not set: {e}")

    print("[Debug] SNAP_dir example:", lockin.SNAP_dir())
    print("Mapping: val[0]=X  val[1]=Y  val[2]=R  val[3]=Phi(deg)  val[4]=Aux1(V)  val[5]=f(Hz)\n")

    results = []

    # ------------------------------------------------------------------
    # Condition 1 -- PEM OFF
    # ------------------------------------------------------------------
    print("\n[PEM] Turning modulator OFF ...")
    pem.set_on_off(bottom=False)
    flush_pem(pem)   # discard [PEMOUT] response

    r1 = measure_condition(lockin, "(1) PEM OFF")
    results.append(r1)

    # ------------------------------------------------------------------
    # Condition 2 -- PEM ON, retardance at the J1 zero (null reference)
    # J1(2*pi*RHO_NULL) = 0 -> no 1f CPL signal while the PEM is running
    # ------------------------------------------------------------------
    print("\n[PEM] Turning modulator ON ...")
    pem.set_on_off(bottom=True)
    flush_pem(pem)
    time.sleep(2.0)          # wait for PEM to fully power on

    pem.set_idle(bottom=False)
    flush_pem(pem)
    time.sleep(2.0)          # wait for PEM to exit idle

    print(f"[PEM] Setting retardance = {RHO_NULL} (J1 zero, {RHO_NULL * WL_NM:.1f} nm) ...")
    pem_set_amp(pem, RHO_NULL * WL_NM)

    r2 = measure_condition(lockin, f"(2) PEM ON, retardance = {RHO_NULL}")
    results.append(r2)

    # ------------------------------------------------------------------
    # Condition 3 -- PEM ON, retardance = 0.25 (quarter-wave, CPL-sensitive)
    # ------------------------------------------------------------------
    print(f"\n[PEM] Setting retardance = {RHO_CPL} (quarter-wave, {RHO_CPL * WL_NM:.2f} nm) ...")
    pem_set_amp(pem, RHO_CPL * WL_NM)

    r3 = measure_condition(lockin, f"(3) PEM ON, retardance = {RHO_CPL}")
    results.append(r3)

    # ------------------------------------------------------------------
    # Restore PEM to safe idle state
    # ------------------------------------------------------------------
    print("\n[PEM] Returning to idle state ...")
    pem.set_idle(bottom=True)
    flush_pem(pem)

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    print("\n" + "="*95)
    print("SUMMARY (means +/- std)")
    print("="*95)
    for r in results:
        Xm, Xsd = r["X"]
        fm, _   = r["f"]
        print(f"{r['label']}:  X = {Xm:.6g} +/- {Xsd:.3g}   |  f = {fm:.6g} Hz")

    print("\nExpected for X:")
    print("  PEM OFF:           X ~ 0  (no modulation)")
    print(f"  PEM ON, rho = {RHO_NULL}: X ~ 0  (J1 zero)")
    print(f"  PEM ON, rho = {RHO_CPL}:   X nonzero  (if sample is CPL-selective)")


if __name__ == "__main__":
    main()
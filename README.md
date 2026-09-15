<p align="center">
  <img src="assets/COD_logo.png" alt="COD logo" width="160">
</p>

# COD: Chiro-Optical Device control software

COD is a Python/PyQt5 program that controls a home-built setup for
wavelength-resolved detection of circularly polarized light (CPL).
It steps a monochromator, keeps a photoelastic modulator (PEM) at constant
retardance, records the lock-in and DC signals of a photodetector, and
reconstructs the photocurrents under left- and right-handed CPL together with
the photocurrent dissymmetry factor $g_\mathrm{ph}$.

The software was developed in the group of Prof. Klaus Meerholz,
Department of Chemistry, University of Cologne.

<p align="center">
  <img src="docs/COD_interface.png" alt="COD user interface" width="720">
</p>

## Hardware

| Component | Model | Interface |
|---|---|---|
| Light source | Xenon lamp | |
| Monochromator | Acton Research SpectraPro-275 | RS-232 |
| Photoelastic modulator | Hinds Instruments PEM-200 | RS-232 |
| Current preamplifier | Stanford Research Systems SR570 | manual |
| Lock-in amplifier | Stanford Research Systems SR830 | GPIB |

The SR570 output is connected to the SR830 signal input (1f channel) and to
Aux In 1 (DC channel). The PEM controller provides the external reference.

## Installation

Python 3.8 or newer is required.

```bash
git clone https://github.com/USERNAME/COD.git
cd COD
pip install -r requirements.txt
```

A VISA backend is also needed. NI-VISA is recommended for GPIB.

## Configuration

All setup-specific values are in `config.py`:

- `INSTRUMENT_ADDRESSES`: VISA resource names of the three instruments.
- `CD_REFERENCE_PHASE_1F`: lock-in reference phase of the CPL channel. Recalibrate after every change of the optical alignment.
- `I_AC_SCALE`: scale factor from lock-in X to $I_\mathrm{AC}$ (see below).
- GUI defaults (wavelength range, retardance, delay, SR570 sensitivity).

List the available VISA resources with

```python
import pyvisa
print(pyvisa.ResourceManager().list_resources())
```

## Usage

### Measurement GUI

```bash
python COD.py
```

1. Switch on the lamp, the monochromator, the PEM and the lock-in. Wait until the monochromator has initialised.
2. Start the GUI. The lock-in is set to its measurement configuration automatically.
3. Enter the wavelength range, the PEM retardance (in waves) and the SR570 sensitivity (in A/V).
4. Record a dark run with the beam blocked and save it with **Save Data**.
5. Load the dark run with **Load Dark File**. It is subtracted from all following measurements.
6. Press **Start**. Save the result with **Save Data**.

At each wavelength the program takes `N_REPEATS_PER_WAVELENGTH` readings and
plots mean and standard deviation.

### Output file

| Column | Meaning |
|---|---|
| `Wavelength` | nm |
| `X_avg`, `Y_avg`, `R_avg` | lock-in outputs (V), dark-corrected |
| `Theta_avg` | lock-in phase (deg) |
| `Aux_avg` | DC voltage at Aux In 1 (V), dark-corrected |
| `I_AC_(IL-IR)/2_A` | $I_\mathrm{AC}$ (A) |
| `I_DC_(IL+IR)/2_A` | $I_\mathrm{DC}$ (A) |
| `I_L_A`, `I_R_A` | photocurrent under left- and right-handed CPL (A) |
| `g_ph` | photocurrent dissymmetry factor |
| `DC_source` | column used for the DC signal |

"Dark-corrected" applies when a dark file was loaded.

### Photocurrent reconstruction

With the SR570 sensitivity $S$ (A/V), the program computes

$$I_\mathrm{DC} = S\,V_\mathrm{Aux}, \qquad I_\mathrm{AC} = k\,S\,X,$$

$$I_\mathrm{L} = I_\mathrm{DC} + I_\mathrm{AC}, \qquad I_\mathrm{R} = I_\mathrm{DC} - I_\mathrm{AC}, \qquad g_\mathrm{ph} = \frac{2\,(I_\mathrm{L} - I_\mathrm{R})}{I_\mathrm{L} + I_\mathrm{R}} = \frac{2\,I_\mathrm{AC}}{I_\mathrm{DC}},$$

where $k$ is `I_AC_SCALE` in `config.py`.

For a PEM with peak retardation $A_0 = 2\pi\rho$ ($\rho$ in waves), the
first-harmonic amplitude is proportional to $J_1(A_0)$, and the SR830 reports
rms values. The relation between X and the current difference is therefore

$$\frac{I_\mathrm{L} - I_\mathrm{R}}{2} = \frac{S\,X}{\sqrt{2}\,J_1(A_0)}.$$

At quarter-wave retardance ($\rho = 0.25$), $J_1(\pi/2) = 0.567$ and
$k = 1/(\sqrt{2}\,J_1(\pi/2)) = 1.247$. The sign of $I_\mathrm{AC}$ depends on
the reference phase `CD_REFERENCE_PHASE_1F`. Calibrate it with a sample of
known handedness.

### PEM control check

```bash
python COD_PEM_check.py
```

Records the lock-in output at a fixed wavelength for three conditions:
PEM off, PEM on at the first zero of $J_1$ ($\rho = 0.6098$), and PEM on at
quarter-wave retardance. Use it to verify that the 1f signal originates from
CPL modulation.

### Command-line helpers

`_0_Core_Module.py` provides `status_machines()`, `reset_machines()`,
`idle_machines()` and `sweep_measure()` for use from a Python console.

## Repository structure

```
COD.py                 Measurement GUI
COD_PEM_check.py       PEM control experiment
config.py              Addresses, calibration, defaults, version
_0_Core_Module.py      Synchronisation, acquisition, plots
_0_Lockin_Module.py    SR830 driver
_0_Mono_Module.py      SpectraPro-275 driver
_0_PEM_Module.py       PEM-200 driver
assets/                Logos and window icon
docs/                  Screenshot
```

## Citation

If you use this software, please cite it. Citation metadata are in
`CITATION.cff`. A DOI is provided through Zenodo for each release.

## License

The source code is released under the MIT License (see `LICENSE`).
The logos in `assets/` are not covered by this license.

## Contact

Otgonbayar Erdene-Ochir, Department of Chemistry, University of Cologne.
Please use the GitHub issue tracker for questions and bug reports.

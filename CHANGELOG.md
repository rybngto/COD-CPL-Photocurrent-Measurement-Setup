# Changelog

## 1.1.0

Prepared for public release.

### Changed
- Instrument addresses, timeouts, calibration constants and GUI defaults moved to `config.py`.
- Logo and icon paths are now relative to the repository (`assets/`).
- Software version is shown in the window title and header.
- The GUI reads all input fields in the GUI thread before the measurement starts.
- Instrument sessions are opened once per measurement and reused.
- `sweep_measure()` accepts open instrument sessions and a `plot` flag.
- The retardance entered in the GUI is now used. It was previously fixed at 0.25.
- `status_machines()` and `reset_machines()` no longer take a `bottom` argument.
- Main GUI class renamed to `CODInterface`. `EQEInterface` remains as an alias.
- Headers, docstrings and console messages cleaned up.

### Fixed
- `CD_REFERENCE_PHASE_1F` was local to `reset_machines()`, so the GUI start-up routine failed with an `AttributeError`.
- The shield ground checkbox never reached the lock-in, and the command it tried to send (`IGND 0`) selects Float, not Ground. It now uses `SR830.SetGNDConfig()` with 1 = Ground and 0 = Float.
- SR830 getters (`GetRefPhas`, `GetRefFreq`, `GetRefSour`, `GetRefHarm`, `GetSens`, `GetReserve`, `GetTimeConst`, `GetSlope`, `GetSyncFilter`) now return their values.
- `SR830.getSens()` raised a `ValueError`.
- `SR830.GetSens()` reported index 24 as 100 mV/nA instead of 200 mV/nA.
- Saved data now include `Aux_avg`, so a saved dark run can be loaded as a dark baseline for the DC channel.
- `COD_PEM_check.py` read Aux In 1 as the reference frequency. The frequency is index 5 of `SNAP_dir()`.
- `COD_PEM_check.py` used rho = 0.50 as a 1f null reference. J1(pi) = 0.285, so this is not a null. The null condition now uses the first zero of J1 (rho = 0.6098).
- `reset_machines()` referenced undefined instruments in its `else` branch.
- Unreachable `sleep()` calls after `return` in the monochromator driver.

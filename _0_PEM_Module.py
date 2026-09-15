# -*- coding: utf-8 -*-
"""
PEM-200 photoelastic modulator controller driver (Hinds Instruments).

Part of COD (Chiro-Optical Device) control software.
Author: Otgonbayar Erdene-Ochir, AK Meerholz, University of Cologne
Created: 2023-01-11
License: see LICENSE in the repository root.

The VISA address is set in config.py (INSTRUMENT_ADDRESSES["PEM200"]).

The controller answers most write commands with a short status string
(e.g. [PEMOUT], [PIDLE]). These responses are discarded with _flush()
so that the next query does not read a stale reply.

Amplitude values are peak retardation in nm. For a retardance rho in
waves at wavelength lambda: amplitude = rho * lambda.
"""

import time
from time import sleep

import pyvisa as visa

from config import INSTRUMENT_ADDRESSES, VISA_TIMEOUT_MS


def get_machine_address(machine_name):
    rm = visa.ResourceManager()
    my_machine = rm.open_resource(INSTRUMENT_ADDRESSES[machine_name],
                                  timeout=VISA_TIMEOUT_MS[machine_name])
    print(f"{machine_name}: {my_machine.query('*IDN?')}")
    return my_machine


class PEM200:
    def __init__(self):
        self.pem = get_machine_address('PEM200')
        self._flush()  # discard [IDN] response left in buffer

    def _flush(self):
        """Read and discard all pending responses in the serial buffer."""
        try:
            while True:
                self.pem.read()
        except visa.errors.VisaIOError:
            pass  # buffer empty

    # ------------------------------------------------------------------
    # State commands
    # The command arguments below match the behaviour verified on the
    # original setup. `bottom=True` switches the modulator on / idle.
    # ------------------------------------------------------------------
    def set_on_off(self, bottom=True):
        """bottom=True: modulator on. bottom=False: modulator off."""
        if bottom:
            print("PEM-200 is turned on")
            self.pem.write(":SYS:PEMO 0")
        else:
            print("PEM-200 is turned off")
            self.pem.write(":SYS:PEMO 1")
        sleep(0.5)
        self._flush()  # discard [PEMOUT] response

    def set_idle(self, bottom=True):
        """bottom=True: idle. bottom=False: not idle (modulating)."""
        if bottom:
            print("Status of PEM-200: idle")
            self.pem.write(":SYS:IDLE 0")
        else:
            print("Status of PEM-200: not idle")
            self.pem.write(":SYS:IDLE 1")
        sleep(0.5)
        self._flush()  # discard [PIDLE] response

    # ------------------------------------------------------------------
    # Sense commands
    # ------------------------------------------------------------------
    def get_freq(self):
        """Return the modulation frequency."""
        curr_freq = self.pem.query(":MOD:FREQ?")
        print(curr_freq)
        sleep(0.05)
        return curr_freq

    def get_amplit(self):
        """Return the current amplitude (nm)."""
        curr_amplit = self.pem.query(":MOD:AMP?")
        print(curr_amplit)
        sleep(0.05)
        return curr_amplit

    def get_amplit_range(self):
        """Return the allowed amplitude range (nm)."""
        curr_range = self.pem.query(":MOD:AMPR?")
        print(curr_range)
        sleep(0.05)
        return curr_range

    # ------------------------------------------------------------------
    # Source commands
    # ------------------------------------------------------------------
    def set_amplit(self, amplitude):
        """Set the peak retardation amplitude in nm."""
        self.pem.write(f":MOD:AMP {amplitude}")
        sleep(0.05)

    def goto_amplit(self, amplitude):
        """Alias of set_amplit."""
        self.set_amplit(amplitude)

    def set_freq(self, frequency):
        """Send :MOD:FREQ. The PEM runs at its crystal resonance; this is
        normally not needed and was not used in measurements."""
        self.pem.write(f":MOD:FREQ {frequency}")
        sleep(0.05)

    # ------------------------------------------------------------------
    # Sweep commands
    # ------------------------------------------------------------------
    def sweep_amp_steps(self, start_wl, retardance, increment, steps, delay):
        """Step the amplitude to track wavelength at constant retardance.

        start_wl, increment in nm; retardance in waves.
        """
        try:
            sweep_ampr = None
            for i in range(steps):
                amplitude = (start_wl + i * increment) * retardance
                self.pem.query(f":MOD:AMP {amplitude}")
                sweep_ampr = self.pem.query(":MOD:AMP?")
                if sweep_ampr:
                    print(sweep_ampr)
                time.sleep(delay)
            sleep(0.05)
            return sweep_ampr
        except visa.VisaIOError as e:
            print("Error:", e)


# ---------------------------------------------------------------------------
# Example usage
# ---------------------------------------------------------------------------
# pem = PEM200()
# pem.set_on_off(True)
# pem.set_idle(False)
# pem.set_amplit(0.25 * 700.0)   # quarter-wave at 700 nm
# pem.get_freq()
# pem.get_amplit()
# pem.get_amplit_range()
# pem.sweep_amp_steps(start_wl=770.0, retardance=0.25, increment=1.0, steps=60, delay=1.0)
# pem.set_idle(True)

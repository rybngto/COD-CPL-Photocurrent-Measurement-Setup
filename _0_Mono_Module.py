# -*- coding: utf-8 -*-
"""
SpectraPro-275 monochromator driver (Acton Research Corporation).

Part of COD (Chiro-Optical Device) control software.
Author: Otgonbayar Erdene-Ochir, AK Meerholz, University of Cologne
Created: 2023-01-11
License: see LICENSE in the repository root.

Before use:
  - Switch on the xenon lamp.
  - Switch on the monochromator and wait until initialisation has finished.
  - Set the VISA address in config.py (INSTRUMENT_ADDRESSES["SpectraPro275"]).
  - Serial termination is carriage return ("\\r").
"""

import time
from time import sleep

import pyvisa as visa

from config import INSTRUMENT_ADDRESSES, VISA_TIMEOUT_MS


def get_machine_address(machine_name):
    rm = visa.ResourceManager()
    my_machine = rm.open_resource(INSTRUMENT_ADDRESSES[machine_name],
                                  read_termination='\r',
                                  write_termination='\r',
                                  timeout=VISA_TIMEOUT_MS[machine_name])
    print(f"{machine_name}: Acton Research Corporation SpectraPro-275")
    return my_machine


class SpectraPro275:
    def __init__(self):
        self.mono = get_machine_address('SpectraPro275')

    # ------------------------------------------------------------------
    # Sense commands
    # ------------------------------------------------------------------
    def get_wl(self):
        """Return the current wavelength in nm (as string)."""
        curr_wl = self.mono.query('?NM').split()[1]
        print("Wavelength at:", curr_wl, "nm")
        sleep(0.05)
        return curr_wl

    def get_scan_speed(self):
        """Return the current scan speed in nm/min (as string)."""
        speed = self.mono.query('?NM/MIN').split()[1]
        print("Scan speed at: %s nm/min" % speed)
        sleep(0.05)
        return speed

    def get_grating(self):
        """Return the active grating position (as string)."""
        grating = self.mono.query('?GRATING').split()[1]
        print("Grating at: Position %s " % grating)
        sleep(0.05)
        return grating

    def get_gratings(self):
        """Return the list of installed gratings."""
        resp = self.mono.query('?GRATINGS')
        sleep(0.05)
        return resp

    # ------------------------------------------------------------------
    # Source commands
    # ------------------------------------------------------------------
    def set_grating(self, num):
        """Select grating 1, 2 or 3."""
        if num in (1, 2, 3):
            self.mono.query(str(int(num)) + 'GRATING')
            sleep(5)  # grating turret needs time to settle
        else:
            print("There is no grating with this input")
            sleep(0.05)

    def set_wl(self, goes_wl):
        """Move to a wavelength (nm) at maximum speed."""
        self.mono.write('%0.1f GOTO' % goes_wl)
        curr_wl = self.mono.query('?NM').split()[1]
        if curr_wl:
            print("Wavelength set to:", curr_wl, "nm")
        sleep(0.05)
        return curr_wl

    def goto_wl(self, goes_wl):
        """Same as set_wl, with shorter console output."""
        self.mono.write('%0.1f GOTO' % goes_wl)
        curr_wl = self.mono.query('?NM').split()[1]
        if curr_wl:
            print(curr_wl, "nm")
        sleep(0.05)
        return curr_wl

    def set_scan_speed(self, set_scan_speed):
        """Set the scan speed in nm/min."""
        self.mono.query('%0.1f NM/MIN' % set_scan_speed)
        speed = self.mono.query('?NM/MIN').split()[1]
        if speed:
            print("Scan speed set to:", speed, "nm/min")
        sleep(0.05)
        return speed

    # ------------------------------------------------------------------
    # Sweep commands
    # ------------------------------------------------------------------
    def sweep_wl_speed(self, nm, nm_per_min):
        """Scan to `nm` at the given speed."""
        try:
            self.mono.query('%0.1f NM/MIN' % nm_per_min)
            self.mono.query('%0.1f NM' % nm)
            sweep_wl = self.mono.query('?NM').split()[1]
            if sweep_wl:
                print("Current wavelength:", nm, "nm")
            return sweep_wl
        except visa.VisaIOError as e:
            print("Error:", e)

    def sweep_wl_steps(self, start_wl, increment, steps, delay):
        """Step through wavelengths with a fixed delay at each step."""
        try:
            sweep_wl = None
            for i in range(steps):
                self.mono.query('%0.1f GOTO' % (start_wl + i * increment))
                sweep_wl = self.mono.query('?NM').split()[1]
                if sweep_wl:
                    print("Step", i + 1, start_wl + i * increment, "nm")
                time.sleep(delay)
            sleep(0.05)
            return sweep_wl
        except visa.VisaIOError as e:
            print("Error:", e)

    def goto_wl_steps(self, start_wl):
        """Move to a single wavelength (used inside sweeps)."""
        self.mono.query('%0.1f GOTO' % start_wl)
        sweep_wl = self.mono.query('?NM').split()[1]
        if sweep_wl:
            print(start_wl, "nm")
            sleep(0.05)
        return sweep_wl


# ---------------------------------------------------------------------------
# Example usage
# ---------------------------------------------------------------------------
# mono = SpectraPro275()
# mono.get_wl()
# mono.get_scan_speed()
# mono.get_grating()
# mono.get_gratings()
# mono.set_wl(440.0)
# mono.set_scan_speed(300.0)   # 100 nm/min = 1.66 nm/s, 300 nm/min = 5 nm/s
# mono.set_grating(2)          # 1, 2 or 3
# mono.sweep_wl_speed(nm=600.0, nm_per_min=300.0)
# mono.sweep_wl_steps(start_wl=400.0, increment=10, steps=41, delay=3.0)

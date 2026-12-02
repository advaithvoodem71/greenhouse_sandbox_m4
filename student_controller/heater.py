"""Heater control for the GHU-2 greenhouse (percent power, 0 to 100).

Owner: Dhruv Mahajan
"""

from .helpers import _clamp

DAY_SETPOINT_C = 23.0
NIGHT_SETPOINT_C = 18.0
HEATER_KP = 10.0   # changed from 25 
HEATER_KI = 0.004 

def update_temperature_setpoint(setpoints):
    """Return 23 degC during the day and 18 degC at night."""
    if setpoints.is_daytime:
        return DAY_SETPOINT_C
    return NIGHT_SETPOINT_C

def control_heater(readings, setpoints, dt, state) -> float:
    """Return the heater power for this tick, a number in [0, 100].

    Parameters
    ----------
    readings : SensorReadings
        temperature_c, rh_pct, co2_ppm_primary (K30), co2_ppm_backup (SCD41),
        soil_vwc, par_umol_m2_s.
    setpoints : Setpoints
        temperature_c (day and night aware), co2_ppm, rh_pct, soil_vwc,
        is_daytime.
    dt : float
        The length of this tick in seconds (60 by default).
    state : dict
        A plain dictionary you may use to remember values between ticks. To
        keep a running total, read and write it like this:
        state["heater_total"] = state.get("heater_total", 0.0) + value.
        All four actuator files share this one dictionary, so start every key
        you use with this file's name, as "heater_total" does. Two files that
        both write state["total"] overwrite each other.

    Returns
    -------
    float
        Heater power percent, from 0 to 100.
    """
    temperature = readings.temperature_c
    heater_usage = state.get("heater_output", 0.0)

    integral = state.get("heater_integral", 0.0)

    setpoint = update_temperature_setpoint(setpoints)
    kp = state.get("heater_kp", HEATER_KP)
    state["heater_kp"] = kp
    ki = state.get("heater_ki", HEATER_KI)
    state["heater_ki"] = ki

    error = setpoint - temperature

    saturated = heater_usage >= 100.0 or heater_usage <= 0.0
    if not saturated:
        integral = integral + error * dt

    state["heater_integral"] = integral

    output = _clamp(kp * error + ki * integral, 0.0, 100.0)
    state["heater_output"] = output
    return output

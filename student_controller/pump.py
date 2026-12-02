"""Pump control for the GHU-2 greenhouse (percent speed, 0 to 100).

Owner: John Weng
"""

from .helpers import _clamp

PUMP_SETPOINT_VWC = 0.20  # changed from .3
PUMP_ON_SPEED = 10.0 

def control_pump(readings, setpoints, dt, state) -> float:
    """Return the pump speed for this tick, a number in [0, 100].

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
        A plain dictionary you may use to remember values between ticks.
        All four actuator files share this one dictionary, so start every
        key you use with this file's name (for example, state["pump_total"]).
        Two files that both write state["total"] overwrite each other.

    Returns
    -------
    float
        Pump speed percent, from 0 to 100.
    """
    soil_moisture = readings.soil_vwc

    soil_setpoint = state.get("pump_setpoint", PUMP_SETPOINT_VWC)
    state["pump_setpoint"] = soil_setpoint
    on_speed = state.get("pump_speed", PUMP_ON_SPEED)
    state["pump_speed"] = on_speed

    if soil_moisture < soil_setpoint:
        output = on_speed
    else:
        output = 0.0
    return _clamp(output, 0.0, 100.0)
"""LED control for the GHU-2 greenhouse (percent intensity, 0 to 100).

Owner: Elisa Enroth
"""

from .helpers import _clamp

LEDS_PAR_SETPOINT = 300.0 
LEDS_KP = 1.0  

def control_leds(readings, setpoints, dt, state) -> float:
    """Return the LED intensity for this tick, a number in [0, 100].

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
        key you use with this file's name (for example, state["leds_total"]).
        Two files that both write state["total"] overwrite each other.

    Returns
    -------
    float
        LED intensity percent, from 0 to 100.
    """
    light = readings.par_umol_m2_s

    # new if block
    if not setpoints.is_daytime:
        return 0.0

    light_setpoint = state.get("leds_setpoint", LEDS_PAR_SETPOINT)
    state["leds_setpoint"] = light_setpoint
    kp = state.get("leds_kp", LEDS_KP)
    state["leds_kp"] = kp

    error = light_setpoint - light
    return _clamp(kp * error, 0.0, 100.0)

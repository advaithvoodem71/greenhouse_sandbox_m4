"""CO2 valve control for the GHU-2 greenhouse (percent open, 0 to 100).

Owner: Advaith Voodem
"""

from .helpers import _clamp

CO2_KP = 0.3 
CO2_MAX_PPM = 1000.0 
CO2_DISAGREE_PPM = 100.0  

def choose_co2_measurement(k30, scd41):
    """Return the CO2 reading to act on."""
    sensor_diff = abs(scd41 - k30)
    if sensor_diff > CO2_DISAGREE_PPM:
        if scd41 > k30:
            return scd41
        return k30
    return scd41

def control_co2(readings, setpoints, dt, state) -> float:
    """Return the CO2 valve opening for this tick, a number in [0, 100].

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
        key you use with this file's name (for example, state["co2_total"]).
        Two files that both write state["total"] overwrite each other.

    Returns
    -------
    float
        CO2 valve opening percent, from 0 to 100.
    """
    k30 = readings.co2_ppm_primary
    scd41 = readings.co2_ppm_backup

    co2_setpoint = state.get("co2_setpoint", setpoints.co2_ppm)
    state["co2_setpoint"] = co2_setpoint
    kp = state.get("co2_kp", CO2_KP)
    state["co2_kp"] = kp

    if k30 > CO2_MAX_PPM or scd41 > CO2_MAX_PPM:
        return 0.0

    co2_measurement = choose_co2_measurement(k30, scd41)

    error = co2_setpoint - co2_measurement
    return _clamp(kp * error, 0.0, 100.0)
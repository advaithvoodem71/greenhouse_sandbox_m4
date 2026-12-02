"""CO2 valve control for the GHU-2 greenhouse (percent open, 0 to 100).

Owner: Advaith Voodem
"""

from .helpers import _clamp

# constants changed
CO2_KP = 0.3
CO2_MAX_PPM = 1500.0
CO2_JUMP_PPM = 200.0
CO2_FROZEN_MAX_PCT = 5.0

# helper function replaced
def k30_looks_frozen(k30, state):
    """Return True if the K30 reading looks frozen this tick."""
    k30_prev = state.get("co2_k30_prev", None)
    state["co2_k30_prev"] = k30

    if k30_prev is None:
        return False
    if k30 == k30_prev:
        return True
    if abs(k30 - k30_prev) > CO2_JUMP_PPM:
        return True
    return False


def control_co2(readings, setpoints, dt, state) -> float:
    """Return the CO2 valve opening for this tick, a number in [0, 100].

    Parameters
    ----------
    readings : SensorReadings
        Uses co2_ppm_primary (K30) and co2_ppm_backup (SCD41).
    setpoints : Setpoints
        Uses co2_ppm (900 ppm).
    dt : float
        The length of this tick in seconds (unused).
    state : dict
        Stores co2_setpoint, co2_kp, co2_k30_prev, and co2_k30_frozen
        between ticks.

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

    # new lines
    frozen = k30_looks_frozen(k30, state)
    state["co2_k30_frozen"] = frozen

    if k30 > CO2_MAX_PPM or scd41 > CO2_MAX_PPM:
        return 0.0

    # if block is new
    if frozen:
        co2_measurement = scd41
    else:
        co2_measurement = k30

    error = co2_setpoint - co2_measurement

    # return is an if now
    if frozen:
        return _clamp(kp * error, 0.0, CO2_FROZEN_MAX_PCT)
    return _clamp(kp * error, 0.0, 100.0)

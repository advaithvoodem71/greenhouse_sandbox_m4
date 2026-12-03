"""Analyze the GHU-2 controller for ENGR 13100 Team Project M4.

Team ID   : Section 224, Team 06
Author(s) : Advaith Voodem, Dhruv Mahajan, John Weng, Elisa Enroth

Per-sol numbers come from the mission logs. Scoreboard numbers come from result.
"""

import math
import pandas as pd
import matplotlib.pyplot as plt

from martian_greenhouse_sim.constants import M4_SENSOR_FAULTS, SOL_SECONDS
from martian_greenhouse_sim.simulation import (
    load_student_controller,
    load_student_hardware,
    run_simulation,
)

SEEDS = [42, 6, 18]


def setpoint_c(time_s):
    """Return the temperature setpoint: 23 degC in the day, 18 degC at night."""
    if math.sin(2 * math.pi * time_s / SOL_SECONDS - math.pi / 2) > 0:
        return 23.0
    return 18.0


def find_windows(flags, times):
    """Return a list of (start, end) times for each run of True flags."""
    windows = []
    start = None
    for i in range(len(flags)):
        if flags[i] and start is None:
            start = times[i]
        if not flags[i] and start is not None:
            windows.append((start, times[i - 1]))
            start = None
    if start is not None:
        windows.append((start, times[-1]))
    return windows


def summarize_sol(rows):
    """Return a list of metrics for one sol of a mission log."""
    setpoints = [setpoint_c(t) for t in rows["time_s"]]
    error = (rows["t_in_c"] - setpoints).abs()

    mean_temp_error = error.mean()
    pct_temp = 100 * (error <= 2).mean()
    co2_ok = (rows["co2_ppm"] >= 800) & (rows["co2_ppm"] <= 1000)
    pct_co2 = 100 * co2_ok.mean()

    seconds = rows["interval_end_s"] - rows["interval_start_s"]
    energy_kwh = (rows["electrical_w"] * seconds).sum() / 3600000
    storm = rows["dust_storm_active"].max() == 1
    frozen_min = (seconds * rows["co2_freeze_active"]).sum() / 60
    drift_min = (seconds * rows["scd41_drift_active"]).sum() / 60

    return [mean_temp_error, pct_temp, pct_co2, energy_kwh, storm,
            frozen_min, drift_min]


def shade(windows, color, label):
    """Shade each (start, end) window on the current plot."""
    for i in range(len(windows)):
        start, end = windows[i]
        if i == 0:
            plt.axvspan(start, end, color=color, alpha=0.3, label=label)
        else:
            plt.axvspan(start, end, color=color, alpha=0.3)


def main():
    controller = load_student_controller(search_dirs=["."])
    hardware = load_student_hardware(search_dirs=["."])

    # Fly the missions and save each log
    results = []
    for seed in SEEDS:
        result = run_simulation(days=30, seed=seed, controller_cls=controller,
                                hardware=hardware, log_records=True,
                                sensor_overrides=M4_SENSOR_FAULTS)
        with open(f"mission_log_{seed}.csv", "w") as f:
            f.write(result.to_csv())
        results.append(result)

    # Per-sol metrics from the logs
    table = []
    for seed in SEEDS:
        log = pd.read_csv(f"mission_log_{seed}.csv")
        num_sols = round(log["sol"].max())
        for sol in range(num_sols):
            rows = log[(log["sol"] >= sol) & (log["sol"] < sol + 1)]
            table.append([seed, sol] + summarize_sol(rows))

    table = pd.DataFrame(table, columns=[
        "seed", "sol", "mean_temp_error_c", "pct_temp_in_band",
        "pct_co2_in_band", "energy_kwh", "storm", "k30_frozen_min",
        "scd41_drift_min"])
    table.round(3).to_csv("per_sol_metrics.csv", index=False)

    # Plots use seed 42
    log = pd.read_csv("mission_log_42.csv")
    sol = list(log["sol"])
    setpoints = [setpoint_c(t) for t in log["time_s"]]
    low = [s - 2 for s in setpoints]
    high = [s + 2 for s in setpoints]

    # Plot 1: temperature tracking
    plt.figure(figsize=(10, 4))
    plt.fill_between(sol, low, high, color="gray", alpha=0.3,
                     label="Setpoint ±2 °C")
    plt.plot(sol, setpoints, "k--", label="Setpoint")
    plt.plot(sol, log["t_in_c"], label="Air temperature")
    shade(find_windows(list(log["dust_storm_active"] == 1), sol),
          "orange", "Dust storm")
    plt.xlabel("Sol")
    plt.ylabel("Temperature (°C)")
    plt.title("Air Temperature vs. Setpoint (Seed 42)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig("plot_temperature.png", dpi=200)

    # Plot 2: CO2 and both sensors
    plt.figure(figsize=(10, 4))
    plt.plot(sol, log["co2_k30_reading"], label="K30 reading")
    plt.plot(sol, log["co2_scd41_reading"], label="SCD41 reading")
    plt.plot(sol, log["co2_ppm"], "k", label="Actual CO2")
    shade(find_windows(list(log["co2_freeze_active"] == 1), sol),
          "red", "K30 frozen")
    shade(find_windows(list(log["scd41_drift_active"] == 1), sol),
          "purple", "SCD41 drifting")
    plt.xlabel("Sol")
    plt.ylabel("CO2 (ppm)")
    plt.title("CO2 and Sensor Readings Through the Faults (Seed 42)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig("plot_co2.png", dpi=200)

    # Plot 3: heater effort
    plt.figure(figsize=(10, 4))
    plt.plot(sol, log["heater_pct"], label="Heater")
    plt.xlabel("Sol")
    plt.ylabel("Heater command (%)")
    plt.title("Heater Effort (Seed 42)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig("plot_effort.png", dpi=200)

    # Plot 4: energy per sol, one line per mission
    plt.figure(figsize=(10, 4))
    for seed in SEEDS:
        rows = table[table["seed"] == seed]
        plt.plot(rows["sol"], rows["energy_kwh"], marker="o",
                 label=f"Seed {seed}")
    plt.xlabel("Sol")
    plt.ylabel("Energy (kWh)")
    plt.title("Heater and LED Energy per Sol")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.savefig("plot_energy_per_sol.png", dpi=200)

    # Scoreboard from result
    print("Scoreboard (from result)")
    print("seed  temp error (C)  CO2 in band (%)  sols  mass (kg)")
    for i in range(len(SEEDS)):
        r = results[i]
        print(f"{SEEDS[i]:4}  {r.mean_temp_error_c:14.2f}  "
              f"{100 * r.co2_in_range_fraction:15.1f}  "
              f"{r.sols_survived:4.0f}  {r.launch_mass_kg:9.1f}")
    worst_temp = max([r.mean_temp_error_c for r in results])
    worst_co2 = min([100 * r.co2_in_range_fraction for r in results])
    worst_sols = min([r.sols_survived for r in results])
    worst_mass = max([r.launch_mass_kg for r in results])
    print(f"worst {worst_temp:13.2f}  {worst_co2:15.1f}  "
          f"{worst_sols:4.0f}  {worst_mass:9.1f}")


main()
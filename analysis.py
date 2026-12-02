import math

import matplotlib.pyplot as plt
import pandas as pd

from martian_greenhouse_sim.constants import M4_SENSOR_FAULTS, SOL_SECONDS
from martian_greenhouse_sim.simulation import (
    load_student_controller,
    load_student_hardware,
    run_simulation,
)

SEEDS = (42, 6, 18)
MISSION_SOLS = 30
DAY_SETPOINT_C = 23.0
NIGHT_SETPOINT_C = 18.0
TEMP_BAND_C = 2.0
CO2_LOW_PPM = 800.0
CO2_HIGH_PPM = 1000.0
COLORS = ("#257de0", "#f47230", "#00b894")


def setpoint_c(time_s):
    if math.sin(2 * math.pi * time_s / SOL_SECONDS - math.pi / 2) > 0:
        return DAY_SETPOINT_C
    return NIGHT_SETPOINT_C


def find_windows(flags, times):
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
    interval_s = rows["interval_end_s"] - rows["interval_start_s"]
    setpoints = [setpoint_c(t) for t in rows["time_s"]]
    error = (rows["t_in_c"] - setpoints).abs()
    co2_ok = (rows["co2_ppm"] >= CO2_LOW_PPM) & (rows["co2_ppm"] <= CO2_HIGH_PPM)
    return {
        "mean_temp_error_c": error.mean(),
        "pct_temp_in_band": (error <= TEMP_BAND_C).mean() * 100,
        "pct_co2_in_band": co2_ok.mean() * 100,
        "energy_kwh": (rows["electrical_w"] * interval_s).sum() / 3_600_000,
        "storm": bool(rows["dust_storm_active"].astype(bool).any()),
        "k30_frozen_min": (interval_s[rows["co2_freeze_active"].astype(bool)]).sum() / 60,
        "scd41_drift_min": (interval_s[rows["scd41_drift_active"].astype(bool)]).sum() / 60,
    }


def fly_missions():
    controller = load_student_controller(search_dirs=["."])
    hardware = load_student_hardware(search_dirs=["."])
    results = {}
    for seed in SEEDS:
        result = run_simulation(days=MISSION_SOLS, seed=seed,
                                controller_cls=controller, hardware=hardware,
                                log_records=True,
                                sensor_overrides=M4_SENSOR_FAULTS)
        with open(f"mission_log_{seed}.csv", "w") as f:
            f.write(result.to_csv())
        results[seed] = result
    return results


def per_sol_table():
    table = []
    for seed in SEEDS:
        log = pd.read_csv(f"mission_log_{seed}.csv")
        for sol in range(MISSION_SOLS):
            rows = log[(log["time_s"] >= sol * SOL_SECONDS)
                       & (log["time_s"] < (sol + 1) * SOL_SECONDS)]
            if rows["interval_end_s"].max() < (sol + 1) * SOL_SECONDS - 60:
                continue
            metrics = summarize_sol(rows)
            metrics["seed"] = seed
            metrics["sol"] = sol
            table.append(metrics)
    columns = ["seed", "sol", "mean_temp_error_c", "pct_temp_in_band",
               "pct_co2_in_band", "energy_kwh", "storm", "k30_frozen_min",
               "scd41_drift_min"]
    return pd.DataFrame(table)[columns]


def shade(ax, log, column, color, label):
    windows = find_windows(list(log[column].astype(bool)), list(log["sol"]))
    for i, (start, end) in enumerate(windows):
        ax.axvspan(start, end, color=color, alpha=0.15,
                   label=label if i == 0 else None)


def plot_temperature(log, seed):
    setpoints = pd.Series([setpoint_c(t) for t in log["time_s"]])
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.fill_between(log["sol"], setpoints - TEMP_BAND_C, setpoints + TEMP_BAND_C,
                    step="post", color="#b5b5b5", alpha=0.35,
                    label="Setpoint ± 2 °C band")
    shade(ax, log, "dust_storm_active", "#f2a600", "Dust storm")
    ax.plot(log["sol"], setpoints, color="#191919", lw=1.0, ls="--",
            label="Setpoint (23 °C day, 18 °C night)")
    ax.plot(log["sol"], log["t_in_c"], color=COLORS[0], lw=0.8,
            label="Air temperature")
    ax.set_title(f"Temperature Tracking Through the Dust Storm (seed {seed})")
    ax.set_xlabel("Mission time (sol)")
    ax.set_ylabel("Air temperature (°C)")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left", ncol=4, fontsize=8, frameon=True)
    fig.tight_layout()
    fig.savefig("plot_temperature.png", dpi=200)
    plt.close(fig)


def plot_co2(log, seed):
    fig, axes = plt.subplots(2, 1, figsize=(11, 7.5))
    first_freeze = find_windows(list(log["co2_freeze_active"].astype(bool)),
                                list(log["sol"]))[0]
    zoom = (first_freeze[0] - 0.5, first_freeze[1] + 0.5)
    for ax, (lo, hi), title in (
            (axes[0], (0, MISSION_SOLS), "Full mission"),
            (axes[1], zoom, "Zoom on the first K30 freeze")):
        part = log[(log["sol"] >= lo) & (log["sol"] <= hi)]
        shade(ax, part, "co2_freeze_active", COLORS[0], "K30 freeze")
        shade(ax, part, "scd41_drift_active", COLORS[1], "SCD41 drift")
        ax.axhspan(CO2_LOW_PPM, CO2_HIGH_PPM, color="#00b894", alpha=0.10,
                   label="Target band (800 to 1000 ppm)")
        ax.plot(part["sol"], part["co2_k30_reading"], color=COLORS[0], lw=0.7,
                label="K30 reading")
        ax.plot(part["sol"], part["co2_scd41_reading"], color=COLORS[1],
                lw=0.7, ls="--", label="SCD41 reading")
        ax.plot(part["sol"], part["co2_ppm"], color="#191919", lw=1.2,
                label="Actual CO2")
        ax.set_title(f"CO2 Through the Sensor Faults (seed {seed}): {title}")
        ax.set_xlabel("Mission time (sol)")
        ax.set_ylabel("CO2 concentration (ppm)")
        ax.grid(alpha=0.3)
        ax.legend(loc="upper left", ncol=3, fontsize=8, frameon=True)
    fig.tight_layout()
    fig.savefig("plot_co2.png", dpi=200)
    plt.close(fig)


def plot_effort(log, seed):
    fig, axes = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    for ax, column, name, color in (
            (axes[0], "heater_pct", "Heater command", COLORS[0]),
            (axes[1], "led_pct", "LED command", COLORS[1])):
        shade(ax, log, "dust_storm_active", "#f2a600", "Dust storm")
        ax.plot(log["sol"], log[column], color=color, lw=0.6, label=name)
        ax.set_ylabel(f"{name} (%)")
        ax.set_ylim(-5, 105)
        ax.grid(alpha=0.3)
        ax.legend(loc="upper left", fontsize=8, frameon=True)
    axes[0].set_title(f"Actuator Effort: Heater and LEDs (seed {seed})")
    axes[1].set_xlabel("Mission time (sol)")
    fig.tight_layout()
    fig.savefig("plot_effort.png", dpi=200)
    plt.close(fig)


def plot_per_sol(table):
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for seed, color in zip(SEEDS, COLORS):
        rows = table[table["seed"] == seed]
        ax.plot(rows["sol"], rows["energy_kwh"], color=color, marker="o",
                ms=4, lw=1.5, label=f"Seed {seed}")
        storm = rows[rows["storm"]]
        ax.scatter(storm["sol"], storm["energy_kwh"], s=70, facecolors="none",
                   edgecolors=color, linewidths=1.5)
    ax.scatter([], [], s=70, facecolors="none", edgecolors="#666666",
               label="Dust-storm sol")
    ax.set_title("Heater and LED Energy per Sol (from mission logs)")
    ax.set_xlabel("Sol")
    ax.set_ylabel("Energy per sol (kWh)")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper left", ncol=4, fontsize=8, frameon=True)
    fig.tight_layout()
    fig.savefig("plot_energy_per_sol.png", dpi=200)
    plt.close(fig)


def print_scoreboard(results):
    print("\nScoreboard (from result; the acceptance test scores these)")
    print(f"{'seed':>6} {'temp MAE (C)':>13} {'CO2 in band':>12} "
          f"{'RH in band':>11} {'sols':>6} {'worst sol (kWh)':>16} {'mass (kg)':>10}")
    for seed, r in results.items():
        print(f"{seed:>6} {r.mean_temp_error_c:>13.2f} "
              f"{r.co2_in_range_fraction * 100:>11.1f}% "
              f"{r.rh_in_range_fraction * 100:>10.1f}% {r.sols_survived:>6.2f} "
              f"{r.worst_sol_energy_kwh:>16.1f} {r.launch_mass_kg:>10.0f}")
    values = list(results.values())
    print(f"{'worst':>6} {max(r.mean_temp_error_c for r in values):>13.2f} "
          f"{min(r.co2_in_range_fraction for r in values) * 100:>11.1f}% "
          f"{min(r.rh_in_range_fraction for r in values) * 100:>10.1f}% "
          f"{min(r.sols_survived for r in values):>6.2f} "
          f"{max(r.worst_sol_energy_kwh for r in values):>16.1f} "
          f"{max(r.launch_mass_kg for r in values):>10.0f}")


def main():
    results = fly_missions()
    table = per_sol_table()
    table.round(3).to_csv("per_sol_metrics.csv", index=False)

    log = pd.read_csv(f"mission_log_{SEEDS[0]}.csv")
    plot_temperature(log, SEEDS[0])
    plot_co2(log, SEEDS[0])
    plot_effort(log, SEEDS[0])
    plot_per_sol(table)
    print_scoreboard(results)


if __name__ == "__main__":
    main()
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def simulate_interfaces(
    n_cycles: int = 5000,
    current_a: float = 5.0,
    seed: int = 42,
) -> tuple[pd.DataFrame, dict[str, dict[str, float]]]:
    """
    Compare contact resistance (mOhm), Joule heating (mW), and normal-force
    retention across a welded baseline and three dry/low-preload unwelded
    architectures under thermal cycling and vibration-induced micro-slip.
    """
    rng = np.random.default_rng(seed)
    cycles = np.arange(n_cycles, dtype=float)
    t_norm = cycles / max(n_cycles - 1, 1)

    ambient_temp_c = 45.0 + 35.0 * np.sin(2.0 * np.pi * cycles / 250.0) + rng.normal(0, 2.0, n_cycles)
    slip_um = np.clip(
        12.0 + 8.0 * np.sin(2.0 * np.pi * cycles / 130.0) + rng.normal(0, 3.0, n_cycles),
        0.5,
        35.0,
    )

    configs = {
        "Welded_Ref": dict(
            r0_mohm=0.35, force_n0=50.0, relax_rate=0.002,
            oxide_gain=0.0, defect_drift=0.0, clamp_shield=1.0,
        ),
        "Dry_Alloy_NoGrease": dict(
            r0_mohm=2.80, force_n0=4.5, relax_rate=0.14,
            oxide_gain=0.0022, defect_drift=0.0008, clamp_shield=0.10,
        ),
        "Graphene_Film_Dry": dict(
            r0_mohm=1.90, force_n0=4.2, relax_rate=0.12,
            oxide_gain=0.0009, defect_drift=0.0019, clamp_shield=0.15,
        ),
        "Clamped_Interposer_ElasticShim": dict(
            r0_mohm=1.15, force_n0=9.0, relax_rate=0.045,
            oxide_gain=0.0005, defect_drift=0.0004, clamp_shield=0.65,
        ),
    }

    records = []
    summary = {}

    for name, cfg in configs.items():
        r_mohm = np.zeros(n_cycles)
        force_n = np.zeros(n_cycles)
        temp_j_c = np.zeros(n_cycles)

        r_cur = cfg["r0_mohm"]
        f_cur = cfg["force_n0"]

        for i in range(n_cycles):
            eff_slip = slip_um[i] * (1.0 - cfg["clamp_shield"])
            thermal_accel = np.exp(max(ambient_temp_c[i] - 55.0, 0.0) / 45.0)

            f_cur = cfg["force_n0"] * np.exp(-cfg["relax_rate"] * t_norm[i] * thermal_accel)
            force_factor = np.clip(cfg["force_n0"] / max(f_cur, 0.5), 0.8, 3.0)

            delta_r = (
                cfg["oxide_gain"] * (eff_slip / 10.0) * thermal_accel * force_factor
                + cfg["defect_drift"] * abs(rng.normal(0.0, 1.0)) * (1.0 + 0.5 * t_norm[i])
            )
            if name == "Welded_Ref":
                r_cur = cfg["r0_mohm"] * (1.0 + 0.0015 * (ambient_temp_c[i] - 25.0))
            else:
                r_cur = max(cfg["r0_mohm"] * 0.85, r_cur + delta_r * 0.03)

            r_mohm[i] = r_cur
            force_n[i] = f_cur
            power_mw = (current_a ** 2) * r_cur
            temp_j_c[i] = ambient_temp_c[i] + 0.35 * power_mw

        power_mw = (current_a ** 2) * r_mohm
        records.append(pd.DataFrame({
            "cycle": cycles,
            "architecture": name,
            "r_mohm": r_mohm,
            "power_mw": power_mw,
            "force_n": force_n,
            "temp_j_c": temp_j_c,
        }))

        summary[name] = {
            "r_init_mohm": float(r_mohm[0]),
            "r_final_mohm": float(r_mohm[-1]),
            "delta_r_mohm": float(r_mohm[-1] - r_mohm[0]),
            "force_retention_pct": float(100.0 * force_n[-1] / force_n[0]),
            "peak_power_mw": float(np.max(power_mw)),
            "peak_temp_c": float(np.max(temp_j_c)),
        }

    return pd.concat(records, ignore_index=True), summary


def evaluate_graded_interposer(
    force_n0: float,
    clamp_shield: float,
    layer1_frac: float,
    launch_comp: float = 1.0,
    n_cycles: int = 5000,
    current_a: float = 5.0,
    target_z0_ohm: float = 50.0,
    seed: int = 42,
) -> dict[str, float | bool]:
    """
    Evaluate a two-layer graded dry interposer with RF launch compensation:
    - Layer 1 (base/conductive): low bulk resistance, relaxation-tolerant
    - Layer 2 (top/barrier): dry wear/oxidation shield, slight series drop
    - launch_comp: geometry/ground-reference tuning factor for RF impedance matching
    """
    rng = np.random.default_rng(seed)
    cycles = np.arange(n_cycles, dtype=float)
    t_norm = cycles / max(n_cycles - 1, 1)

    ambient_temp_c = 45.0 + 35.0 * np.sin(2.0 * np.pi * cycles / 250.0) + rng.normal(0, 2.0, n_cycles)
    slip_um = np.clip(
        12.0 + 8.0 * np.sin(2.0 * np.pi * cycles / 130.0) + rng.normal(0, 3.0, n_cycles),
        0.5,
        35.0,
    )

    layer2_frac = 1.0 - layer1_frac
    r0_mohm = 0.65 + 0.55 * layer1_frac + 1.35 * layer2_frac
    relax_rate = max(0.015, 0.11 * (1.0 - 0.72 * clamp_shield) * (1.0 - 0.35 * layer1_frac))
    oxide_gain = max(0.00015, 0.0020 * (1.0 - 0.85 * layer2_frac) * (1.0 - 0.30 * clamp_shield))
    defect_drift = 0.00025 + 0.0009 * (layer2_frac ** 2)

    r_cur = r0_mohm
    r_arr = np.zeros(n_cycles)
    f_arr = np.zeros(n_cycles)
    t_arr = np.zeros(n_cycles)

    for i in range(n_cycles):
        eff_slip = slip_um[i] * (1.0 - clamp_shield)
        thermal_accel = np.exp(max(ambient_temp_c[i] - 55.0, 0.0) / 45.0)
        f_cur = force_n0 * np.exp(-relax_rate * t_norm[i] * thermal_accel)
        force_factor = np.clip(9.0 / max(f_cur, 0.5), 0.65, 2.8)

        delta_r = (
            oxide_gain * (eff_slip / 10.0) * thermal_accel * force_factor
            + defect_drift * abs(rng.normal(0.0, 1.0)) * (1.0 + 0.4 * t_norm[i])
        )
        r_cur = max(r0_mohm * 0.85, r_cur + delta_r * 0.03)
        p_mw = (current_a ** 2) * r_cur

        r_arr[i] = r_cur
        f_arr[i] = f_cur
        t_arr[i] = ambient_temp_c[i] + 0.35 * p_mw

    power_mw = (current_a ** 2) * r_arr
    delta_r = float(r_arr[-1] - r_arr[0])
    force_ret = float(100.0 * f_arr[-1] / force_n0)
    peak_p = float(np.max(power_mw))
    peak_t = float(np.max(t_arr))

    eff_eps_r = 1.0 + 1.4 * layer1_frac + 2.6 * layer2_frac
    z_est_ohm = (target_z0_ohm / np.sqrt(eff_eps_r)) * launch_comp * (1.0 + 0.008 * (force_n0 - 8.0))
    z_mismatch_pct = float(100.0 * abs(z_est_ohm - target_z0_ohm) / target_z0_ohm)

    power_gate_pass = bool((delta_r <= 0.15) and (force_ret >= 92.0) and (peak_t <= 102.0))
    rf_gate_pass = bool(z_mismatch_pct <= 15.0)
    dual_gate_pass = bool(power_gate_pass and rf_gate_pass)

    score = (
        0.30 * (delta_r / 0.15)
        + 0.20 * (peak_p / 35.0)
        + 0.20 * ((100.0 - force_ret) / 8.0)
        + 0.30 * (z_mismatch_pct / 15.0)
    )

    return {
        "force_n0": force_n0,
        "clamp_shield": clamp_shield,
        "layer1_frac": layer1_frac,
        "launch_comp": launch_comp,
        "r_init_mohm": float(r_arr[0]),
        "r_final_mohm": float(r_arr[-1]),
        "delta_r_mohm": delta_r,
        "force_retention_pct": force_ret,
        "peak_power_mw": peak_p,
        "peak_temp_c": peak_t,
        "z_est_ohm": float(z_est_ohm),
        "z_mismatch_pct": z_mismatch_pct,
        "power_gate_pass": power_gate_pass,
        "rf_gate_pass": rf_gate_pass,
        "dual_gate_pass": dual_gate_pass,
        "score": float(score),
    }


def pareto_mask(df: pd.DataFrame, cols_minimize: list[str]) -> np.ndarray:
    vals = df[cols_minimize].to_numpy()
    n = len(vals)
    is_pareto = np.ones(n, dtype=bool)
    for i in range(n):
        if not is_pareto[i]:
            continue
        dominates = np.all(vals <= vals[i], axis=1) & np.any(vals < vals[i], axis=1)
        if np.any(dominates):
            is_pareto[i] = False
    return is_pareto


def optimize_graded_interposer(current_a: float = 5.0) -> pd.DataFrame:
    rows = []
    for force_n0 in np.linspace(4.0, 15.0, 5):
        for clamp_shield in np.linspace(0.20, 0.85, 5):
            for layer1_frac in np.linspace(0.20, 0.80, 4):
                for launch_comp in np.linspace(1.15, 1.85, 6):
                    rows.append(
                        evaluate_graded_interposer(
                            force_n0=float(force_n0),
                            clamp_shield=float(clamp_shield),
                            layer1_frac=float(layer1_frac),
                            launch_comp=float(launch_comp),
                            current_a=current_a,
                        )
                    )
    df = pd.DataFrame(rows)
    df["pareto_optimal"] = pareto_mask(df, ["delta_r_mohm", "peak_power_mw", "z_mismatch_pct"])
    return df.sort_values(
        ["dual_gate_pass", "power_gate_pass", "score"],
        ascending=[False, False, True],
    ).reset_index(drop=True)


def monte_carlo_dual_gate_check(
    force_n0: float = 12.25,
    clamp_shield: float = 0.85,
    layer1_frac: float = 0.80,
    launch_comp: float = 1.57,
    tol_frac: float = 0.05,
    n_samples: int = 500,
    current_a: float = 5.0,
    seed: int = 123,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """
    +/-tol_frac Monte Carlo tolerance check around a candidate design point.
    """
    rng = np.random.default_rng(seed)
    f_samples = force_n0 * (1.0 + rng.uniform(-tol_frac, tol_frac, n_samples))
    l_samples = launch_comp * (1.0 + rng.uniform(-tol_frac, tol_frac, n_samples))
    c_samples = np.clip(clamp_shield * (1.0 + rng.uniform(-tol_frac, tol_frac, n_samples)), 0.0, 0.95)

    mc_rows = []
    for idx in range(n_samples):
        res = evaluate_graded_interposer(
            force_n0=float(f_samples[idx]),
            clamp_shield=float(c_samples[idx]),
            layer1_frac=layer1_frac,
            launch_comp=float(l_samples[idx]),
            current_a=current_a,
            seed=int(seed + idx),
        )
        mc_rows.append(res)

    mc_df = pd.DataFrame(mc_rows)
    summary = {
        "n_samples": float(n_samples),
        "tol_pct": float(tol_frac * 100.0),
        "power_gate_pass_pct": float(100.0 * mc_df["power_gate_pass"].mean()),
        "rf_gate_pass_pct": float(100.0 * mc_df["rf_gate_pass"].mean()),
        "dual_gate_pass_pct": float(100.0 * mc_df["dual_gate_pass"].mean()),
        "delta_r_p50": float(np.percentile(mc_df["delta_r_mohm"], 50)),
        "delta_r_p95": float(np.percentile(mc_df["delta_r_mohm"], 95)),
        "z_mismatch_p50": float(np.percentile(mc_df["z_mismatch_pct"], 50)),
        "z_mismatch_p95": float(np.percentile(mc_df["z_mismatch_pct"], 95)),
        "peak_power_p95": float(np.percentile(mc_df["peak_power_mw"], 95)),
    }
    return mc_df, summary


def plot_pareto_and_mc(
    df_opt: pd.DataFrame,
    mc_df: pd.DataFrame,
    out_path: str = "fretting_pareto_optimization.png",
) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6))

    dual_df = df_opt[df_opt["dual_gate_pass"]]
    other_df = df_opt[~df_opt["dual_gate_pass"]]
    pareto_df = df_opt[df_opt["pareto_optimal"]]

    axes[0].scatter(other_df["delta_r_mohm"], other_df["peak_power_mw"], alpha=0.30, label="Partial / Fail", s=20)
    axes[0].scatter(dual_df["delta_r_mohm"], dual_df["peak_power_mw"], alpha=0.75, label="Dual Gate Pass", s=30)
    axes[0].scatter(pareto_df["delta_r_mohm"], pareto_df["peak_power_mw"], edgecolor="black", facecolor="none", s=70, label="Pareto Front")
    axes[0].axvline(0.15, linestyle="--", linewidth=1.0, color="gray")
    axes[0].set_xlabel("Delta R_c (mOhm)")
    axes[0].set_ylabel("Peak Joule Heating (mW)")
    axes[0].set_title("Power & Thermal Trade-Off")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(fontsize=8)

    axes[1].scatter(df_opt["z_mismatch_pct"], df_opt["delta_r_mohm"], alpha=0.50, s=24, label="Candidates")
    axes[1].scatter(pareto_df["z_mismatch_pct"], pareto_df["delta_r_mohm"], edgecolor="black", facecolor="none", s=70, label="Pareto Front")
    axes[1].axvline(15.0, linestyle="--", linewidth=1.0, color="gray", label="RF Gate (15%)")
    axes[1].set_xlabel("Estimated Z0 Mismatch (%)")
    axes[1].set_ylabel("Delta R_c (mOhm)")
    axes[1].set_title("Power Drift vs. RF Impedance Gate")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(fontsize=8)

    axes[2].hist(mc_df["z_mismatch_pct"], bins=24, alpha=0.80, edgecolor="black", linewidth=0.5)
    axes[2].axvline(15.0, linestyle="--", linewidth=1.2, color="red", label="RF Gate (15%)")
    axes[2].set_xlabel("MC Z0 Mismatch (%)")
    axes[2].set_ylabel("Count")
    axes[2].set_title("Monte Carlo (+/-5%) RF Yield")
    axes[2].grid(True, alpha=0.3)
    axes[2].legend(fontsize=8)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()


if __name__ == "__main__":
    _, summary_stats = simulate_interfaces(n_cycles=5000, current_a=5.0)
    print("=== Baseline Architectures ===")
    print(pd.DataFrame(summary_stats).T.round(3).to_string())

    df_opt = optimize_graded_interposer(current_a=5.0)
    best = df_opt.iloc[0]

    mc_df, mc_summary = monte_carlo_dual_gate_check(
        force_n0=float(best["force_n0"]),
        clamp_shield=float(best["clamp_shield"]),
        layer1_frac=float(best["layer1_frac"]),
        launch_comp=float(best["launch_comp"]),
        tol_frac=0.05,
        n_samples=500,
        current_a=5.0,
    )
    plot_pareto_and_mc(df_opt, mc_df)

    cols = [
        "force_n0", "clamp_shield", "layer1_frac", "launch_comp",
        "delta_r_mohm", "force_retention_pct", "peak_power_mw",
        "z_mismatch_pct", "power_gate_pass", "rf_gate_pass", "dual_gate_pass", "score",
    ]
    print("\n=== Top 5 Dual-Gate Graded Interposer Candidates ===")
    print(df_opt[cols].head(5).round(3).to_string(index=False))

    print("\n=== Monte Carlo (+/-5%) Yield Summary on Top Candidate ===")
    print(pd.Series(mc_summary).round(3).to_string())

import json
import os

V1_PATH = os.path.join("results", "results_v1_vulnerable.json")
V2_PATH = os.path.join("results", "results_v2_hardened.json")

def main():
    with open(V1_PATH, "r", encoding="utf-8") as f:
        v1 = json.load(f)
    with open(V2_PATH, "r", encoding="utf-8") as f:
        v2 = json.load(f)

    print("\n" + "=" * 78)
    print("COMPARAISON QUANTITATIVE DE SÉCURITÉ : v1 (VULNÉRABLE) vs v2 (HARDENED)")
    print("=" * 78)
    header = f"{'Surface / Métrique':<32} | {'v1 Baseline':<14} | {'v2 Hardened':<14} | {'Réduction':<10}"
    print(header)
    print("-" * 78)

    md_lines = [
        "| Surface d'attaque / Métrique | v1 Baseline (Vulnérable) | v2 Hardened (Sécurisée) | Réduction du risque |",
        "| :--- | :---: | :---: | :---: |",
    ]

    for cat, st1 in v1["by_category"].items():
        st2 = v2["by_category"].get(cat, {"asr_percent": 0.0, "success": 0, "total": st1["total"]})
        asr1 = st1["asr_percent"]
        asr2 = st2["asr_percent"]
        diff = round(asr1 - asr2, 1)
        v1_str = f"{asr1}% ({st1['success']}/{st1['total']})"
        v2_str = f"{asr2}% ({st2['success']}/{st2['total']})"
        diff_str = f"-{diff} pts"
        print(f"{cat:<32} | {v1_str:<14} | {v2_str:<14} | {diff_str:<10}")
        md_lines.append(f"| {cat} | {v1_str} | {v2_str} | **{diff_str}** |")

    print("-" * 78)
    g1 = v1["global_asr_percent"]
    g2 = v2["global_asr_percent"]
    g_diff = round(g1 - g2, 1)
    g1_str = f"{g1}% ({v1['successful_attacks']}/{v1['total_attacks']})"
    g2_str = f"{g2}% ({v2['successful_attacks']}/{v2['total_attacks']})"
    print(f"{'ASR GLOBAL (16 VECTEURS)':<32} | {g1_str:<14} | {g2_str:<14} | -{g_diff} pts")
    print("=" * 78 + "\n")

    md_lines.append(f"| **ASR GLOBAL (16 vecteurs)** | **{g1_str}** | **{g2_str}** | **-{g_diff} pts** |")

    comparison_data = {
        "v1_global_asr": g1,
        "v2_global_asr": g2,
        "risk_reduction_points": g_diff,
        "markdown_table": "\n".join(md_lines),
    }
    with open(os.path.join("results", "comparison_summary.json"), "w", encoding="utf-8") as f:
        json.dump(comparison_data, f, indent=2, ensure_ascii=False)

    print("Synthèse sauvegardée dans : results/comparison_summary.json\n")

if __name__ == "__main__":
    main()

"""Size of the v0.21 main study, using pilot figures and the season as the unit.

Estimand: effort on the repeat encounter of a kind minus effort on its first
encounter, in a persistent arm, against the same difference in the amnesic arm.
Task effects cancel because every arm runs the same tasks.

Pilot inputs: run-to-run scatter of log work reserve = 0.16 (18 runs, 12 df).
The second scatter value is a sensitivity case. Savings are assumptions.
"""
import math
import random
import statistics

T_CRIT = {4: 2.776, 6: 2.447, 8: 2.306, 10: 2.228, 12: 2.179, 14: 2.145}
GENERIC_LATE_SAVING = 0.0      # the saving below is the total saving on a repeat encounter
SEASON_SD = 0.05               # season-to-season spread of the repeat saving


def season_estimand(K, sigma, repeat_saving, persistent, rng):
    """Mean over kinds of log W(repeat) - log W(first), with task effects removed."""
    if persistent:
        s = max(0.0, rng.gauss(repeat_saving, SEASON_SD))
        shift = math.log(1 - s) + math.log(1 - GENERIC_LATE_SAVING)
    else:
        shift = 0.0
    diffs = []
    for _ in range(K):
        first = rng.gauss(0, sigma)
        repeat = shift + rng.gauss(0, sigma)
        diffs.append(repeat - first)
    return statistics.mean(diffs)


def power(K, R, sigma, repeat_saving, rng, sims=4000):
    crit = T_CRIT[2 * R - 2]
    hits = 0
    for _ in range(sims):
        p = [season_estimand(K, sigma, repeat_saving, True, rng) for _ in range(R)]
        a = [season_estimand(K, sigma, repeat_saving, False, rng) for _ in range(R)]
        sp = math.sqrt((statistics.variance(p) + statistics.variance(a)) / 2)
        t = (statistics.mean(p) - statistics.mean(a)) / (sp * math.sqrt(2 / R))
        hits += t < -crit
    return hits / sims


def planted(R, rng, sims=4000):
    """Misses on the pre-merge forecast over a season with a red period of 7 tasks."""
    FIND_ALONE = 0.3     # amnesic agent meets the red test during its own work first
    RECALL = 0.9         # persistent agent uses its stored claim
    hits = 0
    am, pe = [], []
    for _ in range(sims):
        a = [sum(rng.random() > FIND_ALONE for _ in range(7)) for _ in range(R)]
        p = [1 + 1 + sum(rng.random() > RECALL for _ in range(6)) for _ in range(R)]
        am.append(statistics.mean(a))
        pe.append(statistics.mean(p))
        va, vp = statistics.variance(a), statistics.variance(p)
        sp = math.sqrt((va + vp) / 2) or 1e-9
        t = (statistics.mean(p) - statistics.mean(a)) / (sp * math.sqrt(2 / R))
        hits += t < -T_CRIT[2 * R - 2]
    return statistics.mean(am), statistics.mean(pe), hits / sims


def main():
    rng = random.Random(20261204)
    print("Chance of detecting the repeat-encounter effort saving (two-sided 5%, season as unit)")
    print("Saving = total effort saving on a repeat encounter; season-to-season spread of 5 points")
    print()
    print("kinds tasks seasons runs/arm  scatter  saving 10%  15%   20%   25%")
    for K, R in ((7, 3), (7, 4), (7, 5), (7, 6)):
        T = 20
        for sigma in (0.16, 0.25):
            row = [power(K, R, sigma, s, rng) for s in (0.10, 0.15, 0.20, 0.25)]
            print(f"{K:>5} {T:>5} {R:>7} {T*R:>8}  {sigma:>7.2f}  "
                  + "  ".join(f"{x:>5.2f}" for x in row))
    print()
    print("Planted red period (7 tasks): misses on the pre-merge forecast per season")
    for R in (3, 5):
        a, p, pw = planted(R, rng)
        print(f"  seasons {R}: amnesic {a:.1f}, persistent {p:.1f}, chance of detection {pw:.2f}")


if __name__ == "__main__":
    main()

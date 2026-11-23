"""Bias-corrected Recipe D selection (docs/deviations.md entry 10).

Choosing the nearest window for each promoter leaves a shared bias when the genome has fewer windows on one side of a value
(for example fewer CpG than promoters at the same G and C). Here the promoters' targets are moved, within each GC group, by the
opposite of the bias the last selection left, and the selection is repeated. The caliper box on the 12 matched values never
changes, so no partner is further away than before on those values; only the choice among the windows inside the box does.
"""
import numpy as np

from recipes.recipe_d import FORWARD, NO_PARTNER, REVERSE, select_partners


def chosen_vectors(candidate_vectors, rows, strands):
    """Vectors of the chosen windows, each read on the strand it was chosen on."""
    vectors = None
    for strand in (FORWARD, REVERSE):
        pick = strands == strand
        if not pick.any():
            continue
        part = candidate_vectors(rows[pick], strand)
        if vectors is None:
            vectors = np.zeros((len(rows), part.shape[1]))
        vectors[pick] = part
    return vectors


def group_bias(chosen, targets, groups, n_groups):
    """Mean of (chosen - target) inside each group, shape (n_groups, n_values). Empty groups give zero."""
    bias = np.zeros((n_groups, targets.shape[1]))
    for group in range(n_groups):
        inside = groups == group
        if inside.any():
            bias[group] = (chosen[inside] - targets[inside]).mean(axis=0)
    return bias


def select_partners_balanced(index, targets, caliper, candidate_vectors, target_vectors, groups, iterations, damping=0.8,
                             tolerance=0.0, initial_taken=None):
    """Greedy matching repeated up to `iterations` times with targets moved against the bias left by the previous round.

    The selection answers a target shift only partly, so `damping` above 1 is normal. Rounds stop early once the largest
    bias is at most `tolerance`, and the round with the smallest largest bias is the one returned. Neither rule looks at how
    the result grades against the acceptance limits.

    targets: (n, 12) standardized matched values (caliper box centre). target_vectors: (n, k) standardized values the distance
    is measured on, whose first 12 columns equal targets. candidate_vectors(rows, strand) gives the same k values for pool
    windows. groups: integer group of each target (bias is balanced inside each group). initial_taken, when given, blocks windows
    chosen earlier (recipes.recipe_d.mark_taken). Every round starts from a copy of it, so it is left unchanged.

    Returns (partner_row, partner_strand, distance, n_candidates, history), where history lists, per round, the largest
    absolute mean bias over all groups and values among the matched promoters. The arrays are those of the best round.
    """
    n_groups = int(groups.max()) + 1
    shift = np.zeros((n_groups, target_vectors.shape[1]))
    history = []
    best = None
    for round_number in range(iterations + 1):
        shifted = target_vectors + shift[groups]

        def squared_distance(target_index, rows, strand):
            full = ((candidate_vectors(rows, strand) - shifted[target_index]) ** 2).sum(axis=1)
            matched_values_only = ((index.points[strand][rows] - targets[target_index]) ** 2).sum(axis=1)
            return full - matched_values_only

        taken = None if initial_taken is None else initial_taken.copy()
        row, strand, distance, n_candidates = select_partners(index, targets, caliper, extra_squared=squared_distance, taken_slot=taken)
        matched = row != NO_PARTNER
        chosen = chosen_vectors(candidate_vectors, row[matched], strand[matched])
        bias = group_bias(chosen, target_vectors[matched], groups[matched], n_groups)
        history.append(float(np.abs(bias).max()))
        if best is None or history[-1] < min(history[:-1]):
            best = (row, strand, distance, n_candidates)
        if round_number == iterations or history[-1] <= tolerance:
            break
        shift -= damping * bias
    return (*best, history)

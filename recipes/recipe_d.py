"""Recipe D partner selection (proposal Ch. V C, Construction).

Each promoter gets one genomic window: the nearest one, by Euclidean distance on the 12 standardized
values, among windows that are within the caliper on every value. Promoters with the fewest candidate
windows choose first, no window is used twice, and no two chosen windows overlap. A window can be taken
on either strand.
"""
import numpy as np
from scipy.spatial import cKDTree

from recipes.candidate_pool import counts_to_zone_values, reverse_strand_counts
from recipes.features import WINDOW_LENGTH
from recipes.windows import COMP

FORWARD, REVERSE = 1, -1
NO_PARTNER = -1


class PoolIndex:
    """The candidate pool as two KD-trees (one per strand) plus a slot map used to block overlaps."""

    def __init__(self, chrom_index, start, counts, scale, stride):
        self.stride = stride
        self.overlap_slots = (WINDOW_LENGTH - 1) // stride
        self.points = {
            FORWARD: counts_to_zone_values(counts) / scale,
            REVERSE: counts_to_zone_values(reverse_strand_counts(counts)) / scale,
        }
        self.trees = {strand: cKDTree(points) for strand, points in self.points.items()}
        self.flat_slot = self._flat_slots(chrom_index, start)
        self.n_slots = int(self.flat_slot.max()) + self.overlap_slots + 1

    def _flat_slots(self, chrom_index, start):
        """One slot per stride step, with a gap between chromosomes so blocking never spills across them."""
        gap = 2 * self.overlap_slots + 2
        chrom_index = chrom_index.astype(np.int64)
        longest_slot = np.zeros(chrom_index.max() + 1, dtype=np.int64)
        np.maximum.at(longest_slot, chrom_index, start // self.stride)
        offsets = np.concatenate([[0], np.cumsum(longest_slot + 1 + gap)[:-1]]) + self.overlap_slots
        return offsets[chrom_index] + start // self.stride


def count_candidates(index, targets, caliper):
    """Per target, how many pool windows (both strands) are within the caliper on every value."""
    box = caliper * (1 + 1e-9)
    counts = np.zeros(len(targets), dtype=np.int64)
    for tree in index.trees.values():
        counts += tree.query_ball_point(targets, r=box, p=np.inf, return_length=True, workers=4)
    return counts


def _nearest_free_candidate(index, target, box, taken_slot, extra_squared=None):
    """(pool row, strand, Euclidean distance) of the nearest in-caliper window that is not blocked, or None.

    extra_squared(rows, strand) adds a squared distance on further values to each candidate's squared distance
    on the 12 matched values. The caliper box still applies to the 12 matched values only.
    """
    best = None
    for strand, tree in index.trees.items():
        rows = np.asarray(tree.query_ball_point(target, r=box, p=np.inf), dtype=np.int64)
        if len(rows) == 0:
            continue
        rows = rows[~taken_slot[index.flat_slot[rows]]]
        if len(rows) == 0:
            continue
        squared = ((index.points[strand][rows] - target) ** 2).sum(axis=1)
        if extra_squared is not None:
            squared = squared + extra_squared(rows, strand)
        distances = np.sqrt(squared)
        nearest = int(np.argmin(distances))
        if best is None or distances[nearest] < best[2]:
            best = (int(rows[nearest]), strand, float(distances[nearest]))
    return best


def mark_taken(index, taken_slot, rows):
    """Block the slots of the pool windows `rows` and of every window that would overlap them."""
    for slot in index.flat_slot[np.asarray(rows, dtype=np.int64)]:
        taken_slot[slot - index.overlap_slots:slot + index.overlap_slots + 1] = True


def select_partners(index, targets, caliper, extra_squared=None, taken_slot=None):
    """Greedy one-to-one matching of targets (n, 12, standardized) to pool windows.

    extra_squared(target_index, rows, strand), when given, returns the squared distance between that target and the
    candidate windows `rows` on further values; it is added to the squared distance on the 12 matched values when
    the nearest window is chosen. It does not change which windows are within the caliper.

    taken_slot, when given, is a boolean array over index.n_slots that already blocks windows (see mark_taken). It is updated in
    place with every window chosen here, so a later call with the same array cannot reuse or overlap them.

    Returns arrays of length n: pool row (NO_PARTNER if unmatched), strand, Euclidean distance,
    and the number of candidate windows each target had before any window was taken.
    """
    box = caliper * (1 + 1e-9)
    n_candidates = count_candidates(index, targets, caliper)
    order = np.argsort(n_candidates, kind="stable")
    if taken_slot is None:
        taken_slot = np.zeros(index.n_slots, dtype=bool)
    partner_row = np.full(len(targets), NO_PARTNER, dtype=np.int64)
    partner_strand = np.zeros(len(targets), dtype=np.int8)
    distance = np.full(len(targets), np.nan)
    for i in order:
        if n_candidates[i] == 0:
            continue
        extra_for_target = None if extra_squared is None else (lambda rows, strand, i=i: extra_squared(i, rows, strand))
        choice = _nearest_free_candidate(index, targets[i], box, taken_slot, extra_for_target)
        if choice is None:
            continue
        row, strand, euclidean = choice
        partner_row[i], partner_strand[i], distance[i] = row, strand, euclidean
        slot = index.flat_slot[row]
        taken_slot[slot - index.overlap_slots:slot + index.overlap_slots + 1] = True
    return partner_row, partner_strand, distance, n_candidates


def fetch_partner_sequences(genome, chrom_names, pool_chrom_index, pool_start, rows, strands):
    """Case-preserving 601-letter sequences of the chosen windows, reverse-complemented for strand -1."""
    sequences = []
    for row, strand in zip(rows, strands):
        start = int(pool_start[row])
        chrom = chrom_names[pool_chrom_index[row]]
        window = genome[chrom][start:start + WINDOW_LENGTH].seq
        sequences.append(window.translate(COMP)[::-1] if strand == REVERSE else window)
    return sequences

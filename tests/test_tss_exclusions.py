from recipes.tss_exclusions import epd_tss0, exclusion_intervals, gencode_tss0


def test_epd_tss0_matches_the_validated_bed_rows():
    # chr1 960583 960643 KLHL17_1 + and chr1 959245 959305 NOC2L_1 -, both from the real BED
    assert epd_tss0(960583, 960643, "+") == 960632
    assert epd_tss0(959245, 959305, "-") == 959255


def test_gencode_tss0_converts_one_based_inclusive_to_zero_based():
    assert gencode_tss0(11121, 14413, "+") == 11120
    assert gencode_tss0(11121, 14413, "-") == 14412


def test_interval_blocks_exactly_radius_either_side_of_one_tss():
    assert exclusion_intervals([5000], radius=1300, chrom_length=10**6) == [(3700, 6301)]


def test_intervals_that_overlap_or_touch_are_merged():
    assert exclusion_intervals([5000, 6000], radius=1300, chrom_length=10**6) == [(3700, 7301)]
    assert exclusion_intervals([5000, 7601], radius=1300, chrom_length=10**6) == [(3700, 8902)]


def test_intervals_with_a_gap_stay_separate():
    assert exclusion_intervals([5000, 7602], radius=1300, chrom_length=10**6) == [(3700, 6301), (6302, 8903)]


def test_intervals_are_clipped_to_the_chromosome():
    assert exclusion_intervals([100, 9950], radius=1300, chrom_length=10_000) == [(0, 1401), (8650, 10_000)]


def test_input_order_and_duplicates_do_not_change_the_result():
    forward = exclusion_intervals([5000, 9000, 9000, 100], radius=1300, chrom_length=10**6)
    shuffled = exclusion_intervals([9000, 100, 5000, 9000], radius=1300, chrom_length=10**6)
    assert forward == shuffled

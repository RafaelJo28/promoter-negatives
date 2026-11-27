"""5-fold cross-validation of the frozen shallow region-pooling CNN on all Recipe D pairs (docs/autonomous_decisions.md A58 and A59).

Usage (Phase 2 venv): python scripts/cv_position_cnn.py --arrays data/processed/v2/train_arrays_D.npz --name D [--variant wide_12] [--seeds 3] [--shift-average]
Reads:  an arrays npz from scripts/dump_training_arrays.py and splits/human_split_v1.csv (for group_id)
Writes: data/processed/v2/cv_position_cnn_<name>.json, or cv_position_cnn_<name>_shift_averaged.json with --shift-average (rewritten after every fold),
        and prints one line per run and a summary

Whole group_id groups (identical or overlapping promoter windows, see scripts/build_split.py) stay in one fold, and TATA groups are
spread evenly over the folds. Inside each fold, a share of the training groups is held out as validation for early stopping, and the
held-out fold is the test. The original test pairs sit inside the folds, so the estimate is not fully clean.
"""
import argparse
import copy
import json
import sys
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from analysis_position_cnn import LEARNING_RATE, MAX_EPOCHS, PATIENCE, VARIANTS, WEIGHT_DECAY, build_model  # noqa: E402
from explain.tiny_cnn import auroc, predict_logits, predict_probabilities_shift_averaged, train_epoch  # noqa: E402

TORCH_THREADS = 5


@dataclass
class Pairs:
    positives: np.ndarray
    negatives: np.ndarray
    group_ids: np.ndarray
    is_tata: np.ndarray


def load_pairs(arrays_path, split_csv_path):
    archive = np.load(arrays_path, allow_pickle=True)
    group_ids = look_up_group_ids(archive["positive_name"], split_csv_path)
    return Pairs(archive["positives"], archive["negatives"], group_ids, archive["positive_is_tata"].astype(bool))


def look_up_group_ids(pair_names, split_csv_path):
    split_table = pd.read_csv(split_csv_path)
    assert split_table["epd_name"].is_unique, "split file lists a promoter twice"
    group_by_name = split_table.set_index("epd_name")["group_id"]
    missing = [name for name in pair_names if name not in group_by_name.index]
    if missing:
        raise ValueError(f"{len(missing)} promoters are missing from {split_csv_path}, first: {missing[0]}")
    return group_by_name.loc[list(pair_names)].to_numpy()


def assign_folds(group_ids, is_tata, n_folds, seed):
    """Fold number per pair. Each group goes to the fold that holds the fewest pairs so far, TATA and non-TATA groups dealt separately."""
    rng = np.random.default_rng(seed)
    groups = pd.DataFrame({"group_id": group_ids, "is_tata": is_tata}).groupby("group_id").agg(size=("is_tata", "size"), is_tata=("is_tata", "max"))
    fold_of_group = {}
    for tata_flag in (True, False):
        flag_groups = groups[groups["is_tata"].astype(bool) == tata_flag]
        shuffled = flag_groups.iloc[rng.permutation(len(flag_groups))]
        pairs_in_fold = np.zeros(n_folds, dtype=int)
        for group_id, size in zip(shuffled.index, shuffled["size"]):
            fold = int(np.argmin(pairs_in_fold))
            fold_of_group[group_id] = fold
            pairs_in_fold[fold] += size
    return np.array([fold_of_group[group_id] for group_id in group_ids])


def split_off_validation(train_indices, group_ids, fraction, seed):
    """Hold out whole groups as validation. Returns (training indices, validation indices)."""
    rng = np.random.default_rng(seed)
    train_groups = np.unique(group_ids[train_indices])
    n_validation_groups = max(1, round(fraction * len(train_groups)))
    validation_groups = rng.choice(train_groups, size=n_validation_groups, replace=False)
    in_validation = np.isin(group_ids[train_indices], validation_groups)
    return train_indices[~in_validation], train_indices[in_validation]


def stack_pairs(pairs, indices):
    """Sequences and labels for the chosen pairs: every positive first, then every negative."""
    sequences = np.concatenate([pairs.positives[indices], pairs.negatives[indices]])
    labels = np.r_[np.ones(len(indices)), np.zeros(len(indices))].astype(np.float32)
    return sequences, labels


def mean_of_states(states):
    """Elementwise mean of several saved model states (the model has only float weights, no normalisation statistics)."""
    return {name: torch.stack([state[name] for state in states]).mean(dim=0) for name in states[0]}


def train_with_early_stopping(variant, seed, train, validation, architecture="shallow", average_last_epochs=1, positive_weight=None):
    """Returns the model at its best validation epoch, that epoch, and its validation AUROC.

    With average_last_epochs > 1, the model that is scored and kept is the mean of the weights saved at the ends of that many latest epochs
    (docs/autonomous_decisions.md A62). Training continues from the raw weights. 1 scores the raw weights.
    positive_weight (negatives per promoter) keeps the classes balanced when the training set holds extra negatives (A63).
    """
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = build_model(architecture, variant)
    scoring_model = copy.deepcopy(model)
    recent_states = deque(maxlen=average_last_epochs)
    optimizer = torch.optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY)
    best_score, best_epoch, best_state = -1.0, 0, None
    for epoch in range(1, MAX_EPOCHS + 1):
        train_epoch(model, optimizer, train[0], train[1], rng, pos_weight=positive_weight)
        recent_states.append({name: tensor.clone() for name, tensor in model.state_dict().items()})
        scoring_model.load_state_dict(mean_of_states(recent_states))
        score = auroc(scoring_model, *validation)
        if score > best_score:
            best_score, best_epoch = score, epoch
            best_state = {name: tensor.clone() for name, tensor in scoring_model.state_dict().items()}
        if epoch - best_epoch >= PATIENCE:
            break
    model.load_state_dict(best_state)
    return model, best_epoch, best_score


def predict_test_probabilities(model, windows, shift_average):
    """Predicted promoter probability per window: centred crop only, or the average over every training crop shift (docs/autonomous_decisions.md A60)."""
    if shift_average:
        return predict_probabilities_shift_averaged(model, windows)
    return 1 / (1 + np.exp(-predict_logits(model, windows)))


def ensemble_auroc(labels, probabilities_per_seed):
    """AUROC of the average of the seeds' predicted probabilities."""
    return float(roc_auc_score(labels, np.mean(probabilities_per_seed, axis=0)))


def run_fold(fold, pairs, fold_of_pair, variant, seeds, validation_fraction, validation_seed, shift_average=False):
    test_indices = np.flatnonzero(fold_of_pair == fold)
    train_pool = np.flatnonzero(fold_of_pair != fold)
    train_indices, validation_indices = split_off_validation(train_pool, pairs.group_ids, validation_fraction, validation_seed)
    train = stack_pairs(pairs, train_indices)
    validation = stack_pairs(pairs, validation_indices)
    test = stack_pairs(pairs, test_indices)
    runs = []
    test_probabilities_per_seed = []
    for seed in seeds:
        started = time.time()
        model, best_epoch, validation_auroc = train_with_early_stopping(variant, seed, train, validation)
        test_probabilities = predict_test_probabilities(model, test[0], shift_average)
        test_probabilities_per_seed.append(test_probabilities)
        run = {"seed": seed, "best_epoch": best_epoch, "val_auroc": validation_auroc, "test_auroc": float(roc_auc_score(test[1], test_probabilities))}
        runs.append(run)
        print(f"fold {fold} seed {seed}: epochs {best_epoch}, val {validation_auroc:.3f}, test {run['test_auroc']:.3f} ({time.time() - started:.0f}s)", flush=True)
    return {"fold": fold, "n_train": len(train_indices), "n_validation": len(validation_indices), "n_test": len(test_indices), "runs": runs,
            "seed_mean_test_auroc": float(np.mean([run["test_auroc"] for run in runs])),
            "ensemble_test_auroc": ensemble_auroc(test[1], test_probabilities_per_seed)}


def summarize_folds(fold_results):
    seed_means = [fold["seed_mean_test_auroc"] for fold in fold_results]
    ensembles = [fold["ensemble_test_auroc"] for fold in fold_results]
    return {"mean_of_seed_means": float(np.mean(seed_means)),
            "sd_across_folds": float(np.std(seed_means, ddof=1)) if len(seed_means) > 1 else 0.0,
            "lowest_fold": float(np.min(seed_means)),
            "highest_fold": float(np.max(seed_means)),
            "mean_of_ensembles": float(np.mean(ensembles))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--splits", default="splits/human_split_v1.csv")
    parser.add_argument("--variant", default="wide_12", choices=sorted(VARIANTS))
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--validation-fraction", type=float, default=0.1)
    parser.add_argument("--fold-seed", type=int, default=0)
    parser.add_argument("--shift-average", action="store_true", help="score each test window as the average over all training crop shifts")
    args = parser.parse_args()

    torch.set_num_threads(TORCH_THREADS)
    pairs = load_pairs(ROOT / args.arrays, ROOT / args.splits)
    fold_of_pair = assign_folds(pairs.group_ids, pairs.is_tata, args.folds, args.fold_seed)
    output_suffix = "_shift_averaged" if args.shift_average else ""
    output_path = ROOT / "data" / "processed" / "v2" / f"cv_position_cnn_{args.name}{output_suffix}.json"
    config = {"variant": args.variant, "folds": args.folds, "seeds": args.seeds, "validation_fraction": args.validation_fraction,
              "fold_seed": args.fold_seed, "n_pairs": len(fold_of_pair), "shift_average": args.shift_average}
    fold_results = []
    for fold in range(args.folds):
        fold_results.append(run_fold(fold, pairs, fold_of_pair, args.variant, range(args.seeds), args.validation_fraction, args.fold_seed,
                                     shift_average=args.shift_average))
        summary = summarize_folds(fold_results)
        output_path.write_text(json.dumps({"config": config, "folds": fold_results, "summary": summary}, indent=2))
    print(f"\nRecipe {args.name}, {args.variant}, {args.folds}-fold cross-validation, {args.seeds} seeds per fold")
    for fold in fold_results:
        print(f"  fold {fold['fold']}: seed mean {fold['seed_mean_test_auroc']:.3f}, ensemble {fold['ensemble_test_auroc']:.3f} ({fold['n_test']} test pairs)")
    print(f"  mean of seed means {summary['mean_of_seed_means']:.3f} +/- {summary['sd_across_folds']:.3f} across folds "
          f"(lowest {summary['lowest_fold']:.3f}, highest {summary['highest_fold']:.3f}), mean of ensembles {summary['mean_of_ensembles']:.3f}")


if __name__ == "__main__":
    main()

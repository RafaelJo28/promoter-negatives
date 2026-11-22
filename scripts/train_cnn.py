"""Train one promoter CNN. Needs torch, so run it with the Phase 2/3 venv (.venv-explain) or on the GPU servers.

Usage: python scripts/train_cnn.py --arrays data/processed/train_arrays_C.npz --recipe C --seed 101 \
           --run-dir runs/C_seed101_train
Reads:  the arrays npz written by scripts/dump_training_arrays.py
Writes: <run-dir>/model.pt, result.json, checkpoint.pt, and done.marker last.
Rerunning the same command after an interruption resumes from the checkpoint. Rerunning after the marker
exists does nothing. --label-shuffle trains on shuffled training labels (the null-model control).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.train import train_one_run  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arrays", required=True)
    ap.add_argument("--recipe", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--max-epochs", type=int, default=30)
    ap.add_argument("--patience", type=int, default=5)
    ap.add_argument("--batch-size", type=int, default=256)
    ap.add_argument("--learning-rate", type=float, default=1e-3)
    ap.add_argument("--weight-decay", type=float, default=1e-4)
    ap.add_argument("--label-shuffle", action="store_true")
    ap.add_argument("--device", default="auto")
    args = ap.parse_args()
    result = train_one_run(
        args.arrays, args.run_dir, args.recipe, args.seed, args.max_epochs, args.patience, args.batch_size,
        args.learning_rate, args.weight_decay, args.label_shuffle, args.device)
    print(json.dumps({k: result[k] for k in ("recipe", "seed", "epochs_run", "best_epoch", "val_auroc", "test_auroc", "resumes")}, indent=2))


if __name__ == "__main__":
    main()

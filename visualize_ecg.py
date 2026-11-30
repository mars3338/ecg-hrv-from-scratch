"""Plot a window of an MIT-BIH record with the detector's results marked on it.

Unlike the rest of the project, this uses a third-party library (matplotlib). Nothing
else depends on it.

    python visualize_ecg.py 100                    record 100, first 60 seconds
    python visualize_ecg.py 108 --start 300        record 108, from 5 minutes in
    python visualize_ecg.py 100 --view 30          show 30 seconds at a time
    python visualize_ecg.py 100 --save record.png  save the figure instead of showing it
"""

import argparse
import sys

import project

try:
    import matplotlib.pyplot as plt
except ImportError:
    sys.exit("visualize_ecg.py needs matplotlib: pip install matplotlib")


def match(detected_peaks, reference_peaks, sampling_rate):
    """Sort detections into true positives, false positives, and false negatives.

    Walks the two lists the same way project.validate does, but keeps the indices
    so they can be plotted.

    Args:
        detected_peaks (list): The list of detected R-peak indices.
        reference_peaks (list): The list of annotated R-peak indices.
        sampling_rate (float): The sampling rate of the signal.

    Returns:
        tuple: Lists of true positive, false positive, and false negative indices.
    """
    i = j = 0
    tp, fp, fn = [], [], []
    tolerance = int(0.15 * sampling_rate)
    while i < len(reference_peaks) and j < len(detected_peaks):
        difference = detected_peaks[j] - reference_peaks[i]
        if abs(difference) <= tolerance:
            tp.append(detected_peaks[j])
            i += 1
            j += 1
        elif difference < 0:
            fp.append(detected_peaks[j])
            j += 1
        else:
            fn.append(reference_peaks[i])
            i += 1
    fp.extend(detected_peaks[j:])
    fn.extend(reference_peaks[i:])
    return tp, fp, fn


def main():
    parser = argparse.ArgumentParser(
        description="Plot detected R-peaks against the reference annotations."
    )
    parser.add_argument("record", help="record name, e.g. 100")
    parser.add_argument(
        "--start", type=int, default=0, help="second at which to begin (default 0)"
    )
    parser.add_argument(
        "--length",
        type=int,
        default=60,
        help="seconds to analyze (default 60). Thresholds are learned from the "
        "window itself, so very short windows detect less reliably",
    )
    parser.add_argument(
        "--view",
        type=float,
        default=10,
        help="seconds shown at once, pan or zoom for the rest (default 10)",
    )
    parser.add_argument(
        "--save", metavar="PATH", help="save the figure to PATH instead of showing it"
    )
    args = parser.parse_args()

    if args.record not in project.files:
        sys.exit(f"Invalid record name: {args.record}")
    if args.start < 0 or args.length < 1 or args.view <= 0:
        sys.exit("Start must be non-negative, and length and view must be positive.")
    try:
        record, fs, reference = project.load(args.record, args.start, args.length)
    except FileNotFoundError:
        sys.exit(
            "Record files not found. Download the database into mitdb/ (see README)."
        )
    except ValueError as e:
        sys.exit(f"Error: {e}")

    # Run the same pipeline as project.py
    cleaned = project.clean(record, fs)
    peaks = project.detect(cleaned, fs)
    sensitivity, ppv, n_tp, n_fp, n_fn = project.validate(peaks, reference, fs)
    tp, fp, fn = match(peaks, reference, fs)
    # match() mirrors validate(), so the two should always agree
    assert (len(tp), len(fp), len(fn)) == (n_tp, n_fp, n_fn)

    # x-axis in seconds from the start of the record
    def seconds(indices):
        return [args.start + k / fs for k in indices]

    time = seconds(range(len(record)))

    plt.style.use("dark_background")
    fig, (raw_ax, clean_ax) = plt.subplots(2, 1, sharex=True, figsize=(12, 6))
    fig.suptitle(
        f"Record {args.record}: sensitivity {sensitivity:.2%}, PPV {ppv:.2%} "
        f"over {args.length} s"
    )

    raw_ax.plot(time, record, color="tab:red", linewidth=0.8)
    raw_ax.set_title("Raw ECG", loc="left", fontsize="medium")
    raw_ax.set_ylabel("mV")

    clean_ax.plot(time, cleaned, color="tab:blue", linewidth=0.8)
    clean_ax.scatter(
        seconds(tp),
        [cleaned[p] for p in tp],
        color="white",
        s=20,
        zorder=3,
        label=f"True positives ({len(tp)})",
    )
    clean_ax.scatter(
        seconds(fp),
        [cleaned[p] for p in fp],
        color="yellow",
        marker="x",
        s=60,
        zorder=3,
        label=f"False positives ({len(fp)})",
    )
    clean_ax.scatter(
        seconds(fn),
        [cleaned[p] for p in fn],
        color="magenta",
        marker="v",
        s=60,
        zorder=3,
        label=f"False negatives ({len(fn)})",
    )
    clean_ax.set_title("Cleaned ECG (5-15 Hz)", loc="left", fontsize="medium")
    clean_ax.set_ylabel("mV")
    clean_ax.set_xlabel("Time (s)")
    # Legend sits above the panel, beside its title, so it never covers a peak
    clean_ax.legend(
        loc="lower right",
        bbox_to_anchor=(1, 1),
        ncol=3,
        frameon=False,
        fontsize="small",
    )
    clean_ax.set_xlim(args.start, args.start + min(args.view, args.length))
    fig.tight_layout()

    if args.save:
        fig.savefig(args.save, dpi=150)
        print(f"Saved to {args.save}")
    else:
        plt.show()


if __name__ == "__main__":
    main()

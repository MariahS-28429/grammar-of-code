#!/usr/bin/env python3
"""Create paper-ready figures from the full comment-study analysis tables.

Expected input files are those produced by ``full_comment_study.py``. By
default this script reads ``Project/analysis`` and writes PNG figures to
``Project/analysis/figures``. Paths can be changed with command-line options.

Examples
--------
    python plot_comment_study.py
    python plot_comment_study.py --analysis-dir Project/analysis

The manual annotation chart uses weighted estimates from the coded sample;
the punctuation and repository-position charts use full-corpus counts. These
are distinct evidence sources and are labeled accordingly in each figure.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


COLORS = {
    "standalone": "#3B6FB6",
    "inline": "#E69F00",
    "other": "#B8C2CC",
    "ink": "#263238",
    "grid": "#D9DEE3",
}

REPOSITORY_ORDER = [
    "apache/superset",
    "pallets/flask",
    "BerriAI/litellm",
    "Textualize/rich",
    "odoo/odoo",
    "psf/requests",
    "pandas-dev/pandas",
    "gradio-app/gradio",
    "huggingface/smolagents",
    "pallets/click",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plot the full-corpus and annotation findings from the study."
    )
    parser.add_argument(
        "--analysis-dir",
        type=Path,
        default=Path("Project") / "analysis",
        help="Directory containing the full_comment_study.py CSV outputs.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Figure output directory (default: <analysis-dir>/figures).",
    )
    parser.add_argument(
        "--format",
        choices=("png", "pdf", "both"),
        default="png",
        help="Figure format; PNG is suitable for documents and slides.",
    )
    return parser.parse_args()


def read_table(directory: Path, filename: str, required: set[str]) -> pd.DataFrame:
    path = directory / filename
    if not path.is_file():
        raise FileNotFoundError(
            f"Required analysis table not found: {path}\n"
            "Run full_comment_study.py first, or set --analysis-dir to the "
            "directory containing its CSV outputs."
        )
    frame = pd.read_csv(path)
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"{path} is missing required columns: {sorted(missing)}")
    return frame


def repository_order(values: list[str] | pd.Series) -> list[str]:
    present = set(values)
    return [name for name in REPOSITORY_ORDER if name in present] + sorted(
        present.difference(REPOSITORY_ORDER)
    )


def save_figure(fig: plt.Figure, output_dir: Path, stem: str, fmt: str) -> None:
    formats = ("png", "pdf") if fmt == "both" else (fmt,)
    for extension in formats:
        fig.savefig(
            output_dir / f"{stem}.{extension}",
            dpi=300 if extension == "png" else None,
            bbox_inches="tight",
            facecolor="white",
        )
    plt.close(fig)


def set_clean_axes(ax: plt.Axes, *, xgrid: bool = False, ygrid: bool = True) -> None:
    ax.set_axisbelow(True)
    ax.grid(axis="x" if xgrid else "y", color=COLORS["grid"], linewidth=0.7)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(COLORS["grid"])
    ax.spines["bottom"].set_color(COLORS["grid"])
    ax.tick_params(colors=COLORS["ink"])


def plot_comment_position(corpus: pd.DataFrame, output: Path, fmt: str) -> None:
    data = corpus.loc[
        (corpus["repository"] != "ALL")
        & (corpus["position"].isin(["inline", "standalone"]))
        & (corpus["file_role"] == "all"),
        ["repository", "position", "comment_units"],
    ].copy()
    if data.empty:
        raise ValueError("No repository-level position rows found in corpus table.")
    totals = data.groupby("repository")["comment_units"].transform("sum")
    data["share"] = data["comment_units"] / totals * 100
    order = repository_order(data["repository"])
    pivot = data.pivot(index="repository", columns="position", values="share").reindex(order)

    fig, ax = plt.subplots(figsize=(9.2, 5.6))
    y = np.arange(len(pivot))
    left = np.zeros(len(pivot))
    for position in ("standalone", "inline"):
        values = pivot[position].fillna(0).to_numpy()
        ax.barh(
            y,
            values,
            left=left,
            color=COLORS[position],
            label=position.capitalize(),
            height=0.68,
        )
        for index, (start, value) in enumerate(zip(left, values)):
            if value >= 8:
                ax.text(
                    start + value / 2,
                    index,
                    f"{value:.0f}%",
                    ha="center",
                    va="center",
                    fontsize=8,
                    color="white" if position == "standalone" else COLORS["ink"],
                )
        left += values
    ax.set_yticks(y, pivot.index)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of repository comment units")
    fig.suptitle(
        "Comment position across repositories",
        x=0.08,
        y=0.98,
        ha="left",
        weight="bold",
        color=COLORS["ink"],
    )
    fig.text(
        0.08,
        0.935,
        "Full extracted corpus; each bar totals 100%",
        fontsize=9,
        color="#59636E",
    )
    ax.legend(frameon=False, ncol=2, loc="lower center", bbox_to_anchor=(0.5, -0.20))
    set_clean_axes(ax, xgrid=True)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    save_figure(fig, output, "figure1_comment_position_by_repository", fmt)


def plot_punctuation(punctuation: pd.DataFrame, output: Path, fmt: str) -> None:
    data = punctuation.loc[
        (punctuation["repository"] == "ALL")
        & (punctuation["position"].isin(["standalone", "inline"]))
        & (punctuation["file_role"] == "all")
    ].set_index("position")
    if not {"inline", "standalone"}.issubset(data.index):
        raise ValueError("Punctuation table must include ALL inline and standalone rows.")

    marks = [
        (".", "period_per_1000_words"),
        (",", "comma_per_1000_words"),
        (":", "colon_per_1000_words"),
        (";", "semicolon_per_1000_words"),
        ("?", "question_mark_per_1000_words"),
        ("!", "exclamation_mark_per_1000_words"),
    ]
    fig, (ax_rate, ax_terminal) = plt.subplots(
        2, 1, figsize=(9.2, 7.0), gridspec_kw={"height_ratios": [1.35, 0.8]}
    )
    x = np.arange(len(marks))
    width = 0.36
    for offset, position in [(-width / 2, "standalone"), (width / 2, "inline")]:
        values = [float(data.loc[position, column]) for _, column in marks]
        ax_rate.bar(
            x + offset,
            values,
            width,
            label=position.capitalize(),
            color=COLORS[position],
        )
    ax_rate.set_xticks(x, [label for label, _ in marks], fontsize=11)
    ax_rate.set_ylabel("Literal marks per 1,000 words")
    fig.suptitle(
        "Punctuation by comment position",
        x=0.08,
        y=0.99,
        ha="left",
        weight="bold",
        color=COLORS["ink"],
    )
    fig.text(
        0.08,
        0.945,
        "Full extracted corpus; literal counts include technical syntax, URLs, and markup",
        fontsize=9,
        color="#59636E",
    )
    ax_rate.set_title("Literal character rates", loc="left", fontsize=11, weight="bold", color=COLORS["ink"])
    ax_rate.legend(frameon=False, ncol=2, loc="upper right")
    set_clean_axes(ax_rate)

    terminal = [
        float(data.loc[position, "ending_mark_units_per_1000_comment_units"])
        for position in ("standalone", "inline")
    ]
    bars = ax_terminal.bar(
        ["Standalone", "Inline"],
        terminal,
        color=[COLORS["standalone"], COLORS["inline"]],
        width=0.5,
    )
    ax_terminal.bar_label(bars, fmt="%.1f", padding=3, fontsize=9)
    ax_terminal.set_ylabel("Units ending in . ? ! per 1,000 units")
    ax_terminal.set_title("Units with sentence-final marks", loc="left", fontsize=11, weight="bold", color=COLORS["ink"])
    ax_terminal.set_ylim(0, max(terminal) * 1.22)
    set_clean_axes(ax_terminal)
    fig.tight_layout(rect=(0, 0, 1, 0.91), h_pad=1.8)
    save_figure(fig, output, "figure2_punctuation_by_position", fmt)


def plot_annotation(annotation: pd.DataFrame, output: Path, fmt: str) -> None:
    fields = [
        ("sentence_form", "Sentence form"),
        ("communicative_function", "Communicative function"),
        ("person_or_subject", "Person or subject"),
        ("modality_expression", "Modality expression"),
    ]
    data = annotation.loc[annotation["field"].isin([field for field, _ in fields])].copy()
    if data.empty:
        raise ValueError("Annotation table has no form, function, subject, or modality rows.")

    fig, axes = plt.subplots(2, 2, figsize=(11.2, 8.6))
    for ax, (field, title) in zip(axes.flat, fields):
        subset = data.loc[data["field"] == field].copy()
        subset = subset.sort_values("weighted_percent", ascending=True)
        bars = ax.barh(
            subset["label"],
            subset["weighted_percent"],
            color=COLORS["standalone"],
            height=0.68,
        )
        labels = [f"{v:.2f}%" if v < 0.1 else f"{v:.1f}%" for v in subset["weighted_percent"]]
        ax.bar_label(bars, labels=labels, padding=3, fontsize=8)
        ax.set_title(title, loc="left", fontsize=12, weight="bold", color=COLORS["ink"])
        ax.set_xlabel("Weighted estimate of included comments (%)", fontsize=8)
        ax.set_xlim(0, max(10, float(subset["weighted_percent"].max()) * 1.28))
        ax.tick_params(axis="y", labelsize=8)
        set_clean_axes(ax, xgrid=True)
    fig.suptitle(
        "Linguistic patterns in the annotated sample",
        x=0.08,
        y=1.01,
        ha="left",
        fontsize=15,
        weight="bold",
        color=COLORS["ink"],
    )
    fig.text(
        0.08,
        0.975,
        "Weighted by repository × position strata; n = 125 included units; descriptive estimates",
        ha="left",
        fontsize=9,
        color="#59636E",
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95), h_pad=2.0, w_pad=2.2)
    save_figure(fig, output, "figure3_annotated_linguistic_patterns", fmt)


def plot_directives(markers: pd.DataFrame, output: Path, fmt: str) -> None:
    data = markers.loc[
        (markers["repository"] != "ALL")
        & (markers["position"] == "all")
        & (markers["file_role"] == "all")
    ].copy()
    if data.empty:
        raise ValueError("No repository-level aggregate rows found in directive marker table.")
    order = repository_order(data["repository"])
    marker_order = ["TODO", "FIXME", "NOTE", "WARNING", "DEPRECATED", "BUG", "HACK", "XXX"]
    present_markers = [marker for marker in marker_order if marker in set(data["marker"])]
    matrix = (
        data.pivot(index="repository", columns="marker", values="units_with_marker_per_1000_units")
        .reindex(index=order, columns=present_markers)
        .fillna(0)
    )

    fig, ax = plt.subplots(figsize=(10.2, 6.0))
    image = ax.imshow(matrix.to_numpy(), aspect="auto", cmap="Blues", vmin=0)
    ax.set_xticks(np.arange(len(matrix.columns)), matrix.columns)
    ax.set_yticks(np.arange(len(matrix.index)), matrix.index)
    fig.suptitle(
        "Directive-marker strings by repository",
        x=0.08,
        y=0.98,
        ha="left",
        weight="bold",
        color=COLORS["ink"],
    )
    fig.text(
        0.08,
        0.94,
        "Comment units containing each string per 1,000 units; full corpus, all positions",
        fontsize=9,
        color="#59636E",
    )
    maximum = float(np.nanmax(matrix.to_numpy())) if matrix.size else 0
    midpoint = maximum * 0.53
    for row in range(matrix.shape[0]):
        for column in range(matrix.shape[1]):
            value = matrix.iat[row, column]
            ax.text(
                column,
                row,
                f"{value:.1f}",
                ha="center",
                va="center",
                fontsize=7,
                color="white" if value > midpoint else COLORS["ink"],
            )
    colorbar = fig.colorbar(image, ax=ax, pad=0.02)
    colorbar.set_label("Units per 1,000")
    ax.tick_params(axis="both", length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    save_figure(fig, output, "figure4_directive_markers_by_repository", fmt)


def write_notes(output: Path) -> None:
    (output / "FIGURE_NOTES.md").write_text(
        """# Figure notes\n\n"
        "These figures are generated from the CSV outputs of `full_comment_study.py`.\n\n"
        "1. **Comment position:** 100% stacked bars show each repository's corpus-wide share of standalone and inline comment units.\n"
        "2. **Punctuation:** The upper panel reports literal character counts per 1,000 words in the full extracted corpus. The lower panel reports units ending in `.`, `?`, or `!` per 1,000 comment units. Literal punctuation includes technical syntax, URLs, and markup.\n"
        "3. **Annotated linguistic patterns:** Bars show weighted estimates for the 125 units included in the manual linguistic analysis. Weighting reflects the repository-by-position sampling strata. These are descriptive sample estimates; no confidence intervals or significance tests are shown.\n"
        "4. **Directive-marker strings:** The heat map shows comment units containing each string per 1,000 units. Matches were not all manually checked, so these values are not a validated count of TODO/FIXME-type directives.\n\n"
        "Do not combine the full-corpus literal punctuation figures with the manually annotated language estimates as if they were measured on the same subset. Keyword matches are not semantic modality judgments.\n""",
        encoding="utf-8",
    )


def main() -> int:
    args = parse_args()
    analysis_dir = args.analysis_dir.expanduser().resolve()
    output_dir = (args.output_dir or analysis_dir / "figures").expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        corpus = read_table(
            analysis_dir,
            "corpus_by_repository_position.csv",
            {"repository", "position", "file_role", "comment_units"},
        )
        punctuation = read_table(
            analysis_dir,
            "punctuation_by_repository_position.csv",
            {
                "repository",
                "position",
                "file_role",
                "period_per_1000_words",
                "comma_per_1000_words",
                "colon_per_1000_words",
                "semicolon_per_1000_words",
                "question_mark_per_1000_words",
                "exclamation_mark_per_1000_words",
                "ending_mark_units_per_1000_comment_units",
            },
        )
        annotation = read_table(
            analysis_dir,
            "manual_annotation_frequencies.csv",
            {"field", "label", "weighted_percent"},
        )
        markers = read_table(
            analysis_dir,
            "directive_markers_by_repository_position.csv",
            {"repository", "position", "file_role", "marker", "units_with_marker_per_1000_units"},
        )
        plot_comment_position(corpus, output_dir, args.format)
        plot_punctuation(punctuation, output_dir, args.format)
        plot_annotation(annotation, output_dir, args.format)
        plot_directives(markers, output_dir, args.format)
        write_notes(output_dir)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(f"Created four figures and FIGURE_NOTES.md in: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

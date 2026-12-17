#!/usr/bin/env python3
"""Analyze the existing ten-repository code-comment corpus.

This script starts from the outputs of extract_comments.py and
prepare_annotation_sample.py. It does not download repositories or re-extract
comments. Run it from the directory that contains the Project folder:

    python Project/full_comment_study.py

The annotation workbook must contain a coded "Full metadata" sheet. Use
--annotations to point to a differently named workbook.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook

DEFAULT_PROJECT = Path("Project")
WORD_RE = re.compile(r"\b\w+(?:['’]\w+)?\b", re.UNICODE)
PUNCTUATION = {
    "period": ".", "comma": ",", "colon": ":", "semicolon": ";",
    "question_mark": "?", "exclamation_mark": "!", "left_parenthesis": "(",
    "right_parenthesis": ")", "left_bracket": "[", "right_bracket": "]",
    "left_brace": "{", "right_brace": "}", "hyphen": "-",
    "en_dash": "–", "em_dash": "—", "slash": "/", "backslash": "\\",
    "single_quote": "'", "double_quote": '"', "backtick": "`",
    "asterisk": "*", "hash": "#", "at_sign": "@", "equals": "=",
}
MODALS = {
    "can": r"\bcan\b", "could": r"\bcould\b", "may": r"\bmay\b",
    "might": r"\bmight\b", "must": r"\bmust\b", "shall": r"\bshall\b",
    "should": r"\bshould\b", "will": r"\bwill\b", "would": r"\bwould\b",
    "need to": r"\bneed(?:s|ed)?\s+to\b",
    "have to": r"\b(?:have|has|had)\s+to\b",
    "probably": r"\bprobably\b", "maybe": r"\bmaybe\b",
    "perhaps": r"\bperhaps\b", "possibly": r"\bpossibly\b",
}
MARKERS = {
    "TODO": r"\bTODO\b", "FIXME": r"\bFIXME\b", "XXX": r"\bXXX\b",
    "NOTE": r"\bNOTE\b", "HACK": r"\bHACK\b", "BUG": r"\bBUG\b",
    "WARNING": r"\bWARNING\b", "DEPRECATED": r"\bDEPRECATED\b",
}
ANALYSIS_FIELDS = {
    "sentence_form": "sentence_form",
    "communicative_function": "communicative_function",
    "person_or_subject": "person_or_subject",
    "modality_expression": "modality_expression",
}


def word_count(text: str) -> int:
    # Kept identical to profile_corpus.py so word-normalized rates are comparable.
    return len(WORD_RE.findall(text))


def is_sentence_final(text: str) -> bool:
    text = re.sub(r"[`*_~\"'”’)}\]]+\s*$", "", text.rstrip())
    return bool(text) and text[-1] in ".!?"


def clean_annotation_text(text: str) -> str:
    """Remove selected markup/directive wrappers, retaining explanatory prose."""
    text = text.strip()
    text = re.sub(
        r"^\s*(?:pyright|mypy|pylint|ruff):\s*ignore\b[^#]*(?:#\s*)?",
        "", text, flags=re.I,
    )
    text = re.sub(r"^\s*(?:mutable-ok|cast-ok|test-quality-ok)\s*:\s*", "", text, flags=re.I)
    text = re.sub(r"(?m)^\s*:\s?", "", text)  # Sphinx field-list prefix
    return text.replace("`", "").replace("**", "").replace("__", "").strip()


def read_annotations(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"Coded annotation workbook not found: {path}")
    workbook = load_workbook(path, read_only=True, data_only=True)
    if "Full metadata" not in workbook.sheetnames:
        raise ValueError("The workbook needs a 'Full metadata' sheet.")
    sheet = workbook["Full metadata"]
    header = {cell.value: index for index, cell in enumerate(sheet[1])}
    required = {
        "unit_id", "repository", "position", "comment_text",
        "include_in_natural_language_analysis", *ANALYSIS_FIELDS.values(),
    }
    missing = sorted(required - set(header))
    if missing:
        raise ValueError("Full metadata is missing: " + ", ".join(missing))

    rows = []
    for values in sheet.iter_rows(min_row=2, values_only=True):
        if not values[header["unit_id"]]:
            continue
        row = {name: values[index] for name, index in header.items()}
        row["unit_id"] = str(row["unit_id"])
        row["repository"] = str(row["repository"])
        row["position"] = str(row["position"])
        row["comment_text"] = str(row.get("comment_text") or "")
        value = row["include_in_natural_language_analysis"]
        row["include"] = value is True or str(value).strip().lower() in {"yes", "true", "1"}
        rows.append(row)
    workbook.close()
    return rows


def read_file_counts(path: Path) -> dict[str, int]:
    totals = Counter()
    with path.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            totals[row["repository"]] += int(row["code_bearing_lines"])
    return dict(totals)


def read_units(path: Path, annotations: list[dict], output: Path) -> tuple[list[dict], dict, dict]:
    """Stream full comment units into corpus summaries and keyword review files."""
    group_data = defaultdict(lambda: {
        "units": 0, "tokens": 0, "words": 0, "final_mark_units": 0,
        "punctuation": Counter(), "markers": defaultdict(Counter),
        "modals": defaultdict(Counter),
    })
    stratum_population = Counter()
    unit_ids = set()
    modal_examples_path = output / "modal_keyword_examples.csv"
    with path.open(newline="", encoding="utf-8-sig") as source, modal_examples_path.open(
        "w", newline="", encoding="utf-8-sig"
    ) as examples_file:
        reader = csv.DictReader(source)
        fields = ["repository", "path", "start_line", "position", "file_role",
                  "candidate_expressions", "comment_text"]
        examples_writer = csv.DictWriter(examples_file, fieldnames=fields)
        examples_writer.writeheader()

        for row in reader:
            repo, position = row["repository"], row["position"]
            role = row.get("file_role", "other") or "other"
            text = row["comment_text"]
            key = (repo, position, role)
            item = group_data[key]
            item["units"] += 1
            item["tokens"] += int(row.get("comment_token_count") or 1)
            item["words"] += word_count(text)
            item["final_mark_units"] += int(is_sentence_final(text))
            stratum_population[(repo, position)] += 1
            if row.get("unit_id"):
                unit_ids.add(row["unit_id"])
            for name, mark in PUNCTUATION.items():
                item["punctuation"][name] += text.count(mark)
            for marker, pattern in MARKERS.items():
                occurrences = len(re.findall(pattern, text, re.I))
                item["markers"][marker]["occurrences"] += occurrences
                item["markers"][marker]["units"] += int(occurrences > 0)
            found = []
            for term, pattern in MODALS.items():
                occurrences = len(re.findall(pattern, text, re.I))
                item["modals"][term]["occurrences"] += occurrences
                item["modals"][term]["units"] += int(occurrences > 0)
                if occurrences:
                    found.append(term)
            if found:
                examples_writer.writerow({
                    "repository": repo, "path": row["path"],
                    "start_line": row["start_line"], "position": position,
                    "file_role": role, "candidate_expressions": "; ".join(found),
                    "comment_text": text,
                })

    missing_ids = [row["unit_id"] for row in annotations if row["unit_id"] not in unit_ids]
    if missing_ids:
        raise ValueError(
            f"{len(missing_ids)} annotation unit IDs do not occur in comment_units.csv; "
            f"first unmatched ID: {missing_ids[0]}"
        )
    return annotations, group_data, stratum_population


def make_rollups(group_data: dict) -> dict:
    """Add position/repository/all rollups to repository-position-role counts."""
    result = dict(group_data)
    keys = list(group_data)
    for repo, position, role in keys:
        data = group_data[(repo, position, role)]
        if (repo, position, "all") not in result:
            result[(repo, position, "all")] = _empty_group()
        _merge_group(result[(repo, position, "all")], data)
        if (repo, "all", role) not in result:
            result[(repo, "all", role)] = _empty_group()
        _merge_group(result[(repo, "all", role)], data)
        if (repo, "all", "all") not in result:
            result[(repo, "all", "all")] = _empty_group()
        _merge_group(result[(repo, "all", "all")], data)
        if ("ALL", position, role) not in result:
            result[("ALL", position, role)] = _empty_group()
        _merge_group(result[("ALL", position, role)], data)
        if ("ALL", position, "all") not in result:
            result[("ALL", position, "all")] = _empty_group()
        _merge_group(result[("ALL", position, "all")], data)
        if ("ALL", "all", "all") not in result:
            result[("ALL", "all", "all")] = _empty_group()
        _merge_group(result[("ALL", "all", "all")], data)
    return result


def _empty_group() -> dict:
    return {"units": 0, "tokens": 0, "words": 0, "final_mark_units": 0,
            "punctuation": Counter(), "markers": defaultdict(Counter),
            "modals": defaultdict(Counter)}


def _merge_group(target: dict, source: dict) -> None:
    target["units"] += source["units"]
    target["tokens"] += source["tokens"]
    target["words"] += source["words"]
    target["final_mark_units"] += source["final_mark_units"]
    target["punctuation"].update(source["punctuation"])
    for label, values in source["markers"].items():
        target["markers"][label].update(values)
    for label, values in source["modals"].items():
        target["modals"][label].update(values)


def write_corpus_outputs(group_data: dict, code_lines: dict[str, int], output: Path) -> None:
    rolled = make_rollups(group_data)
    corpus_rows, punctuation_rows, marker_rows, modal_rows = [], [], [], []
    for (repo, position, role), item in sorted(rolled.items()):
        code_count = code_lines.get(repo, 0) if repo != "ALL" else sum(code_lines.values())
        corpus_rows.append({
            "repository": repo, "position": position, "file_role": role,
            "comment_units": item["units"], "comment_tokens": item["tokens"],
            "words": item["words"], "code_bearing_lines": code_count,
            "comment_tokens_per_1000_code_lines": round(1000 * item["tokens"] / code_count, 2) if code_count else "",
        })
        punct = {
            "repository": repo, "position": position, "file_role": role,
            "comment_units": item["units"], "words": item["words"],
            "units_ending_in_period_question_or_exclamation": item["final_mark_units"],
            "ending_mark_units_per_1000_comment_units": round(1000 * item["final_mark_units"] / item["units"], 2) if item["units"] else "",
        }
        for name in PUNCTUATION:
            count = item["punctuation"][name]
            punct[name + "_count"] = count
            punct[name + "_per_1000_words"] = round(1000 * count / item["words"], 2) if item["words"] else ""
        punctuation_rows.append(punct)
        for marker in MARKERS:
            data = item["markers"][marker]
            marker_rows.append({
                "repository": repo, "position": position, "file_role": role,
                "marker": marker, "occurrences": data["occurrences"],
                "comment_units_with_marker": data["units"],
                "units_with_marker_per_1000_units": round(1000 * data["units"] / item["units"], 2) if item["units"] else "",
            })
        for term in MODALS:
            data = item["modals"][term]
            modal_rows.append({
                "repository": repo, "position": position, "file_role": role,
                "candidate_expression": term, "occurrences": data["occurrences"],
                "comment_units_with_match": data["units"],
                "units_with_match_per_1000_units": round(1000 * data["units"] / item["units"], 2) if item["units"] else "",
                "interpretation": "keyword match only; semantic modality is coded in the annotation sample",
            })
    _write_csv(output / "corpus_by_repository_position.csv", corpus_rows)
    _write_csv(output / "punctuation_by_repository_position.csv", punctuation_rows)
    _write_csv(output / "directive_markers_by_repository_position.csv", marker_rows)
    _write_csv(output / "modal_keywords_by_repository_position.csv", modal_rows)


def annotation_outputs(annotations: list[dict], population: Counter, output: Path) -> dict:
    sample_counts = Counter((row["repository"], row["position"]) for row in annotations)
    weights = {}
    for key, sample_n in sample_counts.items():
        population_n = population[key]
        if sample_n == 0 or population_n == 0:
            raise ValueError(f"No valid stratum size for {key}.")
        weights[key] = population_n / sample_n

    included = [row for row in annotations if row["include"]]
    annotation_rows = []
    inclusion_weighted = Counter()
    for row in annotations:
        inclusion_weighted["yes" if row["include"] else "no"] += weights[(row["repository"], row["position"])]
    total_population = sum(population.values())
    for label in ("yes", "no"):
        raw_n = sum(row["include"] == (label == "yes") for row in annotations)
        est = inclusion_weighted[label]
        annotation_rows.append({
            "field": "include_in_natural_language_analysis", "label": label,
            "sample_count": raw_n, "sample_percent": round(100 * raw_n / len(annotations), 2),
            "weighted_estimated_units": round(est, 1),
            "weighted_percent": round(100 * est / total_population, 2) if total_population else "",
            "weighted_denominator": total_population,
        })

    included_weight = sum(weights[(row["repository"], row["position"])] for row in included)
    for field in ANALYSIS_FIELDS:
        raw_counts = Counter(str(row.get(field) or "blank") for row in included)
        weighted_counts = Counter()
        for row in included:
            label = str(row.get(field) or "blank")
            weighted_counts[label] += weights[(row["repository"], row["position"])]
        for label in sorted(raw_counts):
            raw_n = raw_counts[label]
            est = weighted_counts[label]
            annotation_rows.append({
                "field": field, "label": label, "sample_count": raw_n,
                "sample_percent": round(100 * raw_n / len(included), 2) if included else "",
                "weighted_estimated_units": round(est, 1),
                "weighted_percent": round(100 * est / included_weight, 2) if included_weight else "",
                "weighted_denominator": round(included_weight, 1),
            })

    cross_rows = []
    cross_fields = list(ANALYSIS_FIELDS)
    for i, field_a in enumerate(cross_fields):
        for field_b in cross_fields[i + 1:]:
            raw_counts, weighted_counts = Counter(), Counter()
            for row in included:
                a, b = str(row.get(field_a) or "blank"), str(row.get(field_b) or "blank")
                key = (a, b)
                raw_counts[key] += 1
                weighted_counts[key] += weights[(row["repository"], row["position"])]
            for (a, b), n in sorted(raw_counts.items()):
                estimate = weighted_counts[(a, b)]
                cross_rows.append({
                    "field_1": field_a, "label_1": a,
                    "field_2": field_b, "label_2": b,
                    "sample_count": n,
                    "weighted_estimated_units": round(estimate, 1),
                    "weighted_percent_among_included": round(100 * estimate / included_weight, 2) if included_weight else "",
                })

    _write_csv(output / "manual_annotation_frequencies.csv", annotation_rows)
    _write_csv(output / "manual_annotation_crosstabs.csv", cross_rows)
    return {"annotations": annotations, "weights": weights, "included": included,
            "population": population, "sample_counts": sample_counts}


def sample_punctuation_outputs(sample_info: dict, output: Path) -> None:
    grouped = defaultdict(lambda: {
        "raw_words": 0, "clean_words": 0, "raw_units": 0, "clean_units": 0,
        "raw_punctuation": Counter(), "clean_punctuation": Counter(),
        "weighted_raw_words": 0.0, "weighted_clean_words": 0.0,
        "weighted_raw_punctuation": Counter(), "weighted_clean_punctuation": Counter(),
    })
    for row in sample_info["included"]:
        key = (row["repository"], row["position"])
        item = grouped[key]
        raw = str(row.get("comment_text") or "")
        cleaned = clean_annotation_text(raw)
        weight = sample_info["weights"][key]
        item["raw_words"] += word_count(raw)
        item["clean_words"] += word_count(cleaned)
        item["raw_units"] += 1
        item["clean_units"] += 1
        item["weighted_raw_words"] += weight * word_count(raw)
        item["weighted_clean_words"] += weight * word_count(cleaned)
        for name, mark in PUNCTUATION.items():
            raw_count, clean_count = raw.count(mark), cleaned.count(mark)
            item["raw_punctuation"][name] += raw_count
            item["clean_punctuation"][name] += clean_count
            item["weighted_raw_punctuation"][name] += weight * raw_count
            item["weighted_clean_punctuation"][name] += weight * clean_count

    rows = []
    for (repo, position), item in sorted(grouped.items()):
        for scope in ("raw", "clean"):
            word_n = item[scope + "_words"]
            weighted_words = item["weighted_" + scope + "_words"]
            row = {
                "repository": repo, "position": position,
                "text_scope": "included_raw_text" if scope == "raw" else "included_cleaned_text",
                "included_sample_units": item[scope + "_units"],
                "sample_words": word_n,
                "weighted_estimated_words": round(weighted_words, 1),
            }
            for name in PUNCTUATION:
                count = item[scope + "_punctuation"][name]
                weighted_count = item["weighted_" + scope + "_punctuation"][name]
                row[name + "_count"] = count
                row[name + "_per_1000_sample_words"] = round(1000 * count / word_n, 2) if word_n else ""
                row[name + "_weighted_estimated_count"] = round(weighted_count, 1)
                row[name + "_weighted_per_1000_words"] = round(1000 * weighted_count / weighted_words, 2) if weighted_words else ""
            rows.append(row)
    _write_csv(output / "annotated_sample_punctuation.csv", rows)


def _write_csv(path: Path, rows: list[dict]) -> None:
    fields = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8-sig") as target:
        writer = csv.DictWriter(target, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", type=Path, default=DEFAULT_PROJECT)
    parser.add_argument("--annotations", type=Path, default=None,
                        help="Coded XLSX; defaults to PROJECT/manual_annotation_sample_coded.xlsx")
    args = parser.parse_args()
    project = args.project_dir
    units_file = project / "comment_units.csv"
    files_file = project / "python_file_counts.csv"
    annotation_file = args.annotations or project / "manual_annotation_sample_coded.xlsx"
    output = project / "analysis"
    output.mkdir(parents=True, exist_ok=True)
    for required in (units_file, files_file, annotation_file):
        if not required.exists():
            raise SystemExit(f"Required project file not found: {required}")

    annotations = read_annotations(annotation_file)
    code_lines = read_file_counts(files_file)
    annotations, group_data, population = read_units(units_file, annotations, output)
    write_corpus_outputs(group_data, code_lines, output)
    sample_info = annotation_outputs(annotations, population, output)
    sample_punctuation_outputs(sample_info, output)

    summary = {
        "comment_units": sum(population.values()),
        "repository_count": len({repo for repo, _ in population}),
        "annotation_sample_units": len(annotations),
        "included_sample_units": len(sample_info["included"]),
        "excluded_sample_units": len(annotations) - len(sample_info["included"]),
        "sampling_weights": "population units in each repository x position stratum divided by annotated sample units in that stratum",
        "word_count_rule": "Same regex as profile_corpus.py: Unicode word sequences with internal apostrophes retained; hyphenated compounds split.",
        "caveats": [
            "Corpus punctuation is a literal count over all comment-unit text; it includes markup, identifiers, URLs, and code-like material.",
            "Modal keyword counts are candidate strings, not semantic modality judgments; see modal_keyword_examples.csv.",
            "Directive marker counts may include a word used in ordinary prose; inspect examples before interpreting them as workflow directives.",
            "Weighted annotation estimates rely on the sample being random within repository x position strata, as in prepare_annotation_sample.py.",
            "Annotated-sample cleaned punctuation removes a small set of visible wrappers; raw and cleaned totals are both retained.",
        ],
        "outputs": [
            "corpus_by_repository_position.csv",
            "punctuation_by_repository_position.csv",
            "directive_markers_by_repository_position.csv",
            "modal_keywords_by_repository_position.csv",
            "modal_keyword_examples.csv",
            "manual_annotation_frequencies.csv",
            "manual_annotation_crosstabs.csv",
            "annotated_sample_punctuation.csv",
        ],
    }
    with (output / "analysis_summary.json").open("w", encoding="utf-8") as target:
        json.dump(summary, target, indent=2, ensure_ascii=False)
    print(f"Analyzed {summary['comment_units']:,} comment units across {summary['repository_count']} repositories.")
    print(f"Annotated sample: {summary['included_sample_units']} included / {summary['excluded_sample_units']} excluded.")
    print(f"Analysis tables saved to {output}")


if __name__ == "__main__":
    main()

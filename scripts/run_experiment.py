import argparse
from pathlib import Path

import pandas as pd
import yaml

try:
    from scripts.o1_process_od import process_all_plates
    from scripts.o2_plot_sample_grids import (
        plot_raw_well_grids_by_plate,
        plot_sample_grids,
    )
except ModuleNotFoundError:
    from o1_process_od import process_all_plates
    from o2_plot_sample_grids import plot_raw_well_grids_by_plate, plot_sample_grids


DEFAULT_CONFIG_NAME = "experiment.yaml"


def _resolve_path(base_dir, value):
    path = Path(value)
    if path.is_absolute():
        return path
    return (base_dir / path).resolve()


def _load_config(config_path):
    with open(config_path, "r") as handle:
        config = yaml.safe_load(handle)
    if not isinstance(config, dict):
        raise ValueError(f"{config_path} must contain a YAML mapping.")
    return config


def _require(config, key, config_path):
    if key not in config:
        raise ValueError(f"Missing required key '{key}' in {config_path}.")
    return config[key]


def _write_timepoint_filter(input_csv, output_csv, min_timepoint):
    df = pd.read_csv(input_csv)
    if "timept" not in df.columns:
        raise ValueError(f"{input_csv} does not contain a 'timept' column.")

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    filtered_df = df[pd.to_numeric(df["timept"]) > min_timepoint]
    filtered_df.to_csv(output_csv, index=False)
    print(f"Filtered timept > {min_timepoint}: {output_csv}")


def run_experiment(config_path):
    config_path = Path(config_path).resolve()
    exp_dir = config_path.parent
    config = _load_config(config_path)

    data_dir = _resolve_path(exp_dir, config.get("data_dir", "data"))
    samples_file = _resolve_path(exp_dir, config.get("samples_file", "samples.txt"))
    layout_path = _resolve_path(exp_dir, _require(config, "layout", config_path))
    plate_mapping = _require(config, "plates", config_path)

    if not isinstance(plate_mapping, dict) or not plate_mapping:
        raise ValueError(f"'plates' in {config_path} must be a non-empty mapping.")

    processing = config.get("processing", {})
    processed_csv = _resolve_path(exp_dir, processing.get("output", "results/processed_od.csv"))
    processed_csv.parent.mkdir(parents=True, exist_ok=True)

    process_all_plates(
        data_folder=str(data_dir),
        layout_path=str(layout_path),
        names_txt=str(samples_file),
        output_filename=str(processed_csv),
        plate_mapping=plate_mapping,
    )

    min_timepoint = processing.get("min_timepoint")
    filtered_csv = processed_csv
    if min_timepoint is not None:
        filtered_csv = _resolve_path(
            exp_dir,
            processing.get(
                "filtered_output",
                f"results/processed_od_timept_gt_{min_timepoint}.csv",
            ),
        )
        _write_timepoint_filter(processed_csv, filtered_csv, min_timepoint)

    figures = config.get("figures", {})
    figures_dir = _resolve_path(exp_dir, figures.get("output_dir", "figures"))
    figures_dir.mkdir(parents=True, exist_ok=True)

    if figures.get("sample_grids", True):
        sample_grid_base = figures_dir / figures.get(
            "sample_grids_base", "sample_grids_filtered.png"
        )
        plot_sample_grids(str(filtered_csv), str(sample_grid_base))

    if figures.get("raw_well_grids", False):
        plot_raw_well_grids_by_plate(str(processed_csv), output_dir=str(figures_dir))

    print(f"Finished experiment: {config.get('id', exp_dir.name)}")


def _config_path_from_arg(experiment_or_config):
    path = Path(experiment_or_config)
    if path.is_dir():
        return path / DEFAULT_CONFIG_NAME
    return path


def main():
    parser = argparse.ArgumentParser(
        description="Run an OD analysis experiment from experiment.yaml metadata."
    )
    parser.add_argument(
        "experiment_or_config",
        help="Experiment folder containing experiment.yaml, or a direct config path.",
    )
    args = parser.parse_args()

    run_experiment(_config_path_from_arg(args.experiment_or_config))


if __name__ == "__main__":
    main()

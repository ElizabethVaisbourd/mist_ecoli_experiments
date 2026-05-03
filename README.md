# MIST E. coli Experiments

This repository contains OD growth-curve analysis utilities for MIST E. coli experiments. The current architecture keeps reusable analysis code in `scripts/`, shared plate layouts in `plate_formations/`, and individual experiment folders for raw inputs, sample names, notebooks, and generated outputs.

For the first GitHub version, raw plate-reader data and generated outputs are intentionally ignored. The repository should contain the shared scripts, plate layout files, this README, packaging metadata, and `EE2.20.1` as one example experiment folder.

## Repository Layout

```text
.
├── README.md
├── .gitignore
├── pyproject.toml
├── plate_formations/
│   └── plate_*.txt
├── scripts/
│   ├── o1_process_od.py
│   ├── o2_plot_sample_grids.py
│   ├── o3_exclude_outliers.py
│   ├── o4_plot_growth.py
│   ├── o5_cluster_growth.py
│   └── run_experiment.py
└── EE2.20.1/
    ├── experiment.yaml
    ├── samples.txt
    └── analyze_2201.ipynb
```

Ignored files include experiment `data/` folders, `.asc` raw files, processed `.csv` files, generated `.png` figures, Excel helper files, OS files such as `Thumbs.db`, and Python cache folders.

## Shared Inputs

### `experiment.yaml`

Each experiment can be run from a small metadata file. This file stores the experiment-specific values that were previously copied into each notebook: raw data location, sample-name file, plate layout, plate-condition mapping, filtering threshold, and figure options.

Example:

```yaml
id: EE2.20.1

data_dir: data
samples_file: samples.txt
layout: ../plate_formations/plate_8s.txt

plates:
  plate1: plate1
  plate2: plate2

processing:
  output: results/processed_od.csv
  min_timepoint: 1
  filtered_output: results/processed_od_timept_gt_1.csv

figures:
  output_dir: figures
  sample_grids: true
  raw_well_grids: true
  sample_grids_base: sample_grids_filtered.png
```

Run an experiment with:

```bash
python scripts/run_experiment.py EE2.20.1
```

If the package is installed in editable mode, the same runner is available as:

```bash
mist-ecoli-run EE2.20.1
```

### `plate_formations/`

Plate layout files map wells to sample IDs. The processing script combines these numeric layouts with each experiment's `samples.txt` file to assign sample names to wells.

Examples:

```text
plate_formations/plate_8s.txt
plate_formations/plate_9s.txt
plate_formations/plate_12s.txt
```

### `samples.txt`

Each experiment folder has a `samples.txt` file with sample names. The processing code supports either one shared list of sample names or explicit per-plate sections such as:

```text
[plate1]
sample_a
sample_b

[plate2]
sample_c
sample_d
```

## Scripts

### `scripts/run_experiment.py`

Runs the standard analysis pipeline from an experiment metadata file.

Main behavior:

- reads `experiment.yaml`
- processes raw `.asc` files into `results/processed_od.csv`
- filters early timepoints when `processing.min_timepoint` is set
- writes sample-grid and raw-well-grid figures into `figures/`

Example command:

```bash
python scripts/run_experiment.py EE2.20.1
```

### `scripts/o1_process_od.py`

Parses raw `.asc` plate-reader files and creates a combined OD table.

Main function:

```python
process_all_plates(data_folder, layout_path, names_txt, output_filename, plate_mapping)
```

Inputs:

- `data_folder`: folder containing raw `.asc` files.
- `layout_path`: plate layout file from `plate_formations/`.
- `names_txt`: experiment sample-name file.
- `output_filename`: path for the processed CSV.
- `plate_mapping`: dictionary mapping plate IDs from filenames to condition names.

Output columns include well position, plate ID, condition, timepoint, measurement time, OD value, and sample name.

Example command:

```bash
python scripts/o1_process_od.py EE2.20.1/data plate_formations/plate_8s.txt EE2.20.1/samples.txt EE2.20.1/processed_od.csv plate1:plate1 plate2:plate2
```

### `scripts/o2_plot_sample_grids.py`

Creates grid plots from processed OD data.

Functions:

- `plot_sample_grids(input_csv, output_image_base)`: plots growth curves grouped by sample for each plate.
- `plot_raw_well_grids_by_plate(input_csv, output_dir=None, ncols=None)`: plots raw well-level growth curves in an 8-by-N plate grid.

Example command:

```bash
python scripts/o2_plot_sample_grids.py EE2.20.1/processed_od_timept_gt_1.csv sample_grids_filtered.png
```

### `scripts/o3_exclude_outliers.py`

Removes selected wells from a processed CSV.

Example command:

```bash
python scripts/o3_exclude_outliers.py EE2.20.1/processed_od.csv A1 B5 C12
```

The output is written back into the experiment folder with a generated filtered filename.

### `scripts/o4_plot_growth.py`

Creates general growth-curve plots:

- individual well curves colored by sample
- summary curves showing mean and standard deviation by sample

Example command:

```bash
python scripts/o4_plot_growth.py EE2.20.1/processed_od.csv individual_growth.png summary_growth.png
```

### `scripts/o5_cluster_growth.py`

Clusters growth curves by well and generates a dendrogram plus per-cluster trajectory plots.

Run without `K` to generate an elbow plot:

```bash
python scripts/o5_cluster_growth.py EE2.20.1/processed_od.csv clustering.png
```

Run with `K` to generate the clustering figure:

```bash
python scripts/o5_cluster_growth.py EE2.20.1/processed_od.csv clustering.png 4
```

## Typical Analysis Flow

1. Add raw `.asc` files to an experiment's ignored `data/` folder.
2. Add or update the experiment's tracked `samples.txt`.
3. Add or update the experiment's tracked `experiment.yaml`.
4. Run `python scripts/run_experiment.py <experiment_folder>`.
5. Inspect ignored outputs in `results/` and `figures/`.

## Package Usage

The repository includes a minimal `pyproject.toml` so the shared code can be installed as an editable local package:

```bash
pip install -e .
```

After installation, use:

```bash
mist-ecoli-run EE2.20.1
```

The existing scripts remain directly runnable with `python scripts/<script>.py ...`.

# python 01_process_od.py /home/labs/pilpel/elizabev/voodoo2/experiment1/data /home/labs/pilpel/elizabev/voodoo2/plate_formations/plate_12s.txt /home/labs/pilpel/elizabev/voodoo2/experiment1/samples.txt
# Output: /home/labs/pilpel/elizabev/voodoo2/experiment1/experiment1_unfiltered.csv


import pandas as pd
import io
import os
import glob
import sys
import re
from datetime import datetime


def _read_sample_lines(names_txt):
    with open(names_txt, 'r') as f:
        return [line.strip() for line in f if line.strip() and not line.strip().startswith('#')]


def _plate_sort_key(plate_id):
    match = re.search(r'(\d+)$', plate_id)
    if match:
        return (0, int(match.group(1)), plate_id)
    return (1, plate_id)


def _parse_sample_blocks(sample_lines):
    shared_lines = []
    blocks = {}
    current_plate = None

    for line in sample_lines:
        if line.startswith('[') and line.endswith(']'):
            current_plate = line[1:-1].strip()
            blocks[current_plate] = []
            continue

        if current_plate is None:
            shared_lines.append(line)
        else:
            blocks[current_plate].append(line)

    return shared_lines, blocks


def _get_layout_sample_count(layout_txt):
    layout_df = pd.read_csv(layout_txt, header=None, sep=None, engine='python')
    layout_values = pd.to_numeric(layout_df.stack(), errors='coerce').dropna()
    positive_values = layout_values[layout_values > 0]
    if positive_values.empty:
        raise ValueError(f"No positive sample IDs found in layout file: {layout_txt}")
    return int(positive_values.max())


def _resolve_plate_sample_names(names_txt, plate_ids, layout_txt, plate_order=None):
    sample_lines = _read_sample_lines(names_txt)
    shared_lines, plate_blocks = _parse_sample_blocks(sample_lines)
    layout_sample_count = _get_layout_sample_count(layout_txt)
    resolved = {}

    if plate_blocks:
        missing_blocks = [plate_id for plate_id in plate_ids if plate_id not in plate_blocks]
        if missing_blocks:
            raise ValueError(
                f"Missing sample block(s) in {names_txt}: {missing_blocks}. "
                f"Expected one block per plate: {sorted(plate_ids, key=_plate_sort_key)}"
            )

        for plate_id in plate_ids:
            block = plate_blocks[plate_id]
            if len(block) != layout_sample_count:
                raise ValueError(
                    f"Plate block [{plate_id}] in {names_txt} has {len(block)} samples; "
                    f"expected {layout_sample_count} for layout {layout_txt}."
                )
            resolved[plate_id] = block

        return resolved

    if len(shared_lines) <= layout_sample_count:
        for plate_id in plate_ids:
            resolved[plate_id] = shared_lines
        return resolved

    sorted_plate_ids = plate_order if plate_order is not None else sorted(plate_ids, key=_plate_sort_key)
    expected_total = len(sorted_plate_ids) * layout_sample_count
    if len(shared_lines) != expected_total:
        raise ValueError(
            f"Sample file {names_txt} has {len(shared_lines)} entries, but expected {expected_total} "
            f"for {len(sorted_plate_ids)} plates with {layout_sample_count} samples each. "
            f"Use shared samples (<= {layout_sample_count}) or explicit [plateX] sections."
        )

    for idx, plate_id in enumerate(sorted_plate_ids):
        start = idx * layout_sample_count
        end = start + layout_sample_count
        resolved[plate_id] = shared_lines[start:end]

    return resolved


def load_layout_mapping(layout_txt, names_txt=None, sample_names=None):
    layout_df = pd.read_csv(layout_txt, header=None, sep=None, engine='python')
    if sample_names is None:
        if names_txt is None:
            raise ValueError("Either names_txt or sample_names must be provided.")
        names = _read_sample_lines(names_txt)
    else:
        names = list(sample_names)

    layout_sample_count = _get_layout_sample_count(layout_txt)

    if len(names) > layout_sample_count:
        raise ValueError(
            f"Received {len(names)} sample names for layout {layout_txt}, "
            f"but the layout supports only {layout_sample_count} sample positions."
        )

    name_map = {0: "Control"}
    for i, name in enumerate(names):
        name_map[i + 1] = name

    rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    well_to_name = {}
    for r_idx, row_label in enumerate(rows):
        for c_idx in range(layout_df.shape[1]):
            sample_id = int(layout_df.iloc[r_idx, c_idx])
            well_id = f"{row_label}{c_idx + 1}"
            well_to_name[well_id] = name_map.get(sample_id, f"Unknown_{sample_id}")
    return well_to_name


def process_all_plates(data_folder, layout_path, names_txt, output_filename, plate_mapping):
    all_data = []
    file_pattern = os.path.join(data_folder, "*.asc")
    files = sorted(glob.glob(file_pattern))

    if not files:
        print(f"No .asc files found in {data_folder}")
        return

    plate_ids = []
    for file_path in files:
        file_name = os.path.basename(file_path)

        plate_match = re.search(r'plate(\d+)', file_name, re.IGNORECASE)
        if plate_match:
            plate_id = f"plate{plate_match.group(1)}"
        else:
            od_match = re.search(r'_OD_(.+?)_\d+_\d{8}_', file_name)
            plate_id = od_match.group(1) if od_match else "unknown_plate"

        if plate_id not in plate_ids:
            plate_ids.append(plate_id)

    plate_sample_names = _resolve_plate_sample_names(names_txt, plate_ids, layout_path,
                                                      plate_order=list(plate_mapping.keys()))
    temp_rows = []

    for file_path in files:
        file_name = os.path.basename(file_path)
        
        # 1. Identify Plate from filename
        # First try "plate<N>" style (e.g. plate1, plate2)
        plate_match = re.search(r'plate(\d+)', file_name, re.IGNORECASE)
        if plate_match:
            plate_id = f"plate{plate_match.group(1)}"
        else:
            # Fallback: extract name between "_OD_" and "_{timept}_{8-digit date}_"
            od_match = re.search(r'_OD_(.+?)_\d+_\d{8}_', file_name)
            plate_id = od_match.group(1) if od_match else "unknown_plate"
        
        # 2. Get the Condition string based on the plate ID
        if plate_id not in plate_mapping:
            raise ValueError(
                f"Plate ID '{plate_id}' was not found in plate_mapping. "
                f"Available keys: {sorted(plate_mapping.keys())}"
            )
        condition = plate_mapping[plate_id]

        if plate_id not in plate_sample_names:
            raise ValueError(
                f"Plate ID '{plate_id}' was not found in the resolved sample mapping."
            )

        well_map = load_layout_mapping(layout_path, sample_names=plate_sample_names[plate_id])

        tp_match = re.search(r'_(\d+)_20\d{2}', file_name)
        timept = int(tp_match.group(1)) if tp_match else 0

        with open(file_path, 'r', encoding='latin-1') as f:
            lines = f.readlines()

        dt_object = None
        dt_str = "Unknown"
        for line in lines:
            if "Date of measurement:" in line:
                match = re.search(r'(\d{4})-(\d{2})-(\d{2}).*?(\d{2}):(\d{2}):(\d{2})', line)
                if match:
                    y, m, d, hh, mm, ss = match.groups()
                    dt_object = datetime(int(y), int(m), int(d), int(hh), int(mm), int(ss))
                    dt_str = f"{y[2:]}{m}{d}_{hh}{mm}" 
                break

        start_line = next((i for i, line in enumerate(lines) if "<>" in line), None)
        if start_line is not None:
            df_grid = pd.read_csv(io.StringIO("".join(lines[start_line : start_line + 9])), 
                                  sep='\t', index_col=0)
            df_grid = df_grid.loc[:, ~df_grid.columns.str.contains('^Unnamed')]
            
            for row_label, row_data in df_grid.iterrows():
                for col_label, value in row_data.items():
                    if pd.notnull(value):
                        well_id = f"{row_label}{col_label}"
                        temp_rows.append({
                            'well': well_id,
                            'row': row_label,
                            'column': col_label,
                            'plate': plate_id,         # Added Plate Info
                            'condition': condition,    # Added Condition Info
                            'timept': timept,
                            'date_time': dt_str,
                            'dt_obj': dt_object,
                            'value': value,
                            'sample': well_map.get(well_id, "Unknown")
                        })

    master_df = pd.DataFrame(temp_rows)
    
    # Calculate delta hours from the start of the experiment
    t0 = master_df['dt_obj'].min()
    master_df['time'] = (master_df['dt_obj'] - t0).dt.total_seconds() / 3600.0
    master_df['time'] = master_df['time'].round(2)

    master_df = master_df.sort_values(by=['plate', 'well', 'timept'])
    master_df = master_df.drop(columns=['dt_obj'])
    
    master_df.to_csv(output_filename, index=False)
    print(f"Success! Processed {len(files)} files into {output_filename}")

if __name__ == "__main__":
    # Command line check: need data, layout, names, output, plus mapping pairs
    if len(sys.argv) < 6:
        print("Usage: python 01_process_od.py <folder> <layout> <names> <output> plate1:cond1 plate2:cond2 ...")
    else:
        # Parse the plate mappings (e.g. plate1:-kan plate2:+kan)
        cli_mappings = {}
        for arg in sys.argv[5:]:
            if ":" in arg:
                p, c = arg.split(":", 1)
                cli_mappings[p] = c
        
        process_all_plates(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], cli_mappings)


if __name__ == "__main__":
    # Command line check: need data, layout, names, output, plus mapping pairs
    if len(sys.argv) < 6:
        print("Usage: python 01_process_od.py <folder> <layout> <names> <output> plate1:cond1 plate2:cond2 ...")
    else:
        # Parse the plate mappings (e.g. plate1:-kan plate2:+kan)
        cli_mappings = {}
        for arg in sys.argv[5:]:
            if ":" in arg:
                p, c = arg.split(":", 1)
                cli_mappings[p] = c
        
        process_all_plates(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], cli_mappings)

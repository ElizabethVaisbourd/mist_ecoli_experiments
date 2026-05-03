# python 03_exclude_outliers.py /home/labs/pilpel/elizabev/voodoo2/experiment1/experiment1_unfiltered.csv A1 B5 C12
# Output: /home/labs/pilpel/elizabev/voodoo2/experiment1/experiment1_filtered.csv

import pandas as pd
import sys
import os

def exclude_outliers(input_csv, output_csv, wells_to_remove):
    # 1. Load the data
    if not os.path.exists(input_csv):
        print(f"Error: {input_csv} not found.")
        return
    
    df = pd.read_csv(input_csv)
    initial_count = len(df)

    # 2. Filter out the specified wells
    # This checks if the 'well' column value is NOT in our removal list
    filtered_df = df[~df['well'].isin(wells_to_remove)]
    
    removed_count = initial_count - len(filtered_df)

    # 3. Save the result
    filtered_df.to_csv(output_csv, index=False)
    
    print(f"--- Filtration Summary ---")
    print(f"Input file: {input_csv}")
    print(f"Wells removed: {', '.join(wells_to_remove)}")
    print(f"Data points removed: {removed_count}")
    print(f"Filtered file saved as: {output_csv}")

if __name__ == "__main__":
    # Usage: python 03_exclude_outliers.py <input> <well1> <well2> ...
    if len(sys.argv) < 3:
        print("Usage: python 03_exclude_outliers.py <input_csv> <well_to_remove1> [well_to_remove2] ...")
    else:
        input_file = sys.argv[1]
        # Everything from the 2nd argument onwards is a well ID
        outlier_wells = sys.argv[2:]

        # Get experiment folder and name from input file path
        experiment_folder = os.path.dirname(input_file)
        experiment_name = os.path.basename(experiment_folder)
        # Output to experiment folder with auto-generated name
        output_path = os.path.join(experiment_folder, f"{experiment_name}_filtered.csv")
        exclude_outliers(input_file, output_path, outlier_wells)
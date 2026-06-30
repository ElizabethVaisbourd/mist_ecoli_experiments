import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import sys
import os
import math



def plot_raw_well_grids_by_plate(input_csv, output_dir=None, ncols=None):
    """Plot raw OD growth curves in an 8xN well grid for each plate.

    This mirrors the notebook's per-plate well-grid visualization and writes one
    image per plate, named grid_raw_data_<plate>.png.
    """
    if not os.path.exists(input_csv):
        print(f"Error: {input_csv} not found.")
        return

    df = pd.read_csv(input_csv)
    required_cols = {'plate', 'well', 'condition', 'time', 'value'}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns for raw well grids: {sorted(missing)}")

    df['time'] = pd.to_numeric(df['time'])
    df['value'] = pd.to_numeric(df['value'])

    if output_dir is None:
        output_dir = os.path.dirname(os.path.abspath(input_csv))
    os.makedirs(output_dir, exist_ok=True)

    rows = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

    if ncols is None:
        if 'column' in df.columns:
            inferred = pd.to_numeric(df['column'], errors='coerce').dropna()
            if not inferred.empty:
                ncols = int(inferred.max())
            else:
                ncols = 12
        else:
            extracted = df['well'].astype(str).str.extract(r'([A-H])(\d+)$')
            inferred = pd.to_numeric(extracted[1], errors='coerce').dropna()
            ncols = int(inferred.max()) if not inferred.empty else 12

    cols = list(range(1, ncols + 1))

    for plate in sorted(df['plate'].unique()):
        plate_data = df[df['plate'] == plate]
        condition = plate_data['condition'].iloc[0]

        fig, axes = plt.subplots(8, ncols, figsize=(1.5 * ncols, 10), sharex=True, sharey=True)
        # For edge case ncols == 1, axes arrives as 1D; normalize to 2D indexing.
        if ncols == 1:
            axes = [[ax] for ax in axes]

        fig.suptitle(f"{plate}  |  {condition}", fontsize=18, y=1.01)

        for r_idx, row_label in enumerate(rows):
            for c_idx, col_num in enumerate(cols):
                ax = axes[r_idx][c_idx] if ncols == 1 else axes[r_idx, c_idx]
                well_id = f"{row_label}{col_num}"
                well_data = plate_data[plate_data['well'] == well_id]

                if not well_data.empty:
                    ax.plot(well_data['time'], well_data['value'], lw=0.8, color='steelblue')
                    sample = well_data['sample'].iloc[0] if 'sample' in well_data.columns else ''
                    title = f"{well_id} | {sample}" if sample else well_id
                    ax.set_title(title, fontsize=5, pad=2)
                else:
                    ax.set_title(well_id, fontsize=5, pad=2)
                    ax.set_visible(False)

                ax.tick_params(labelsize=4)

        fig.text(0.5, -0.01, 'Time (hours)', ha='center', fontsize=12)
        fig.text(-0.01, 0.5, 'OD600', va='center', rotation='vertical', fontsize=12)
        #despine:
        for ax in axes.flatten():
            sns.despine(ax=ax)
            ax.set_xlim(0, plate_data['time'].max() + 1)
            # set min to y axis:
            ax.set_ylim(bottom=4e-2)

            ax.set_yscale('log')
            # ax.set_ylim(4e-2, 1.5)

        plt.tight_layout()
        out_path = os.path.join(output_dir, f"grid_raw_data_{plate}.png")
        fig.savefig(out_path, dpi=300, bbox_inches='tight')
        plt.close(fig)
        print(f"Saved: {out_path}")


def plot_sample_grids(input_csv, output_image_base):
    # Set the global styling
    sns.set_theme(style="ticks")
    
    # Load data
    if not os.path.exists(input_csv):
        print(f"Error: {input_csv} not found.")
        return
    
    df = pd.read_csv(input_csv)
    df['time'] = pd.to_numeric(df['time'])
    df['value'] = pd.to_numeric(df['value'])
    
    # Identify unique plates and their corresponding conditions
    unique_plates = df['plate'].unique()
    
    for plate in unique_plates:
        # Filter data for the specific plate
        plate_df = df[df['plate'] == plate]
        condition = plate_df['condition'].iloc[0] # Get the condition mapped to this plate
        
        # Get unique samples for this specific plate
        samples = sorted(plate_df['sample'].unique())
        num_samples = len(samples)
        
        # Calculate grid dimensions (max 4 per row)
        cols = min(4, num_samples)
        rows = math.ceil(num_samples / cols)
        
        # Create the figure
        fig, axes = plt.subplots(rows, cols, figsize=(cols * 5, rows * 4), sharex=True)
        # Ensure axes is always iterable even with 1 subplot
        if num_samples == 1:
            axes = [axes]
        else:
            axes = axes.flatten()

        for i, sample_name in enumerate(samples):
            ax = axes[i]
            sample_data = plate_df[plate_df['sample'] == sample_name]
            
            # Plot individual lines for each well
            sns.lineplot(
                data=sample_data,
                x='time',
                y='value',
                hue='well',
                ax=ax,
                legend=False,
                palette='Blues'
            )
            
            # Add well annotations at the end of each line
            max_time = sample_data['time'].max()
            unique_wells = list(sample_data['well'].unique())
            
            for well_id, well_df in sample_data.groupby('well'):
                last_point = well_df[well_df['time'] == max_time].iloc[0]
                
                # Retrieve color from the rendered lines
                well_idx = unique_wells.index(well_id)
                line_color = ax.get_lines()[well_idx].get_color()
                
                ax.text(
                    last_point['time'] + 0.1,
                    last_point['value'],
                    well_id,
                    color=line_color,
                    va='center',
                    fontsize=9,
                    fontweight='bold'
                )

            ax.set_title(f"Sample: {sample_name}", fontsize=12, fontweight='bold')
            ax.set_xlabel("time (h)")
            ax.set_ylabel("OD Value")
            ax.set_yscale('log')
            ax.set_ylim(4e-2, 1.5)
            sns.despine(ax=ax)

        # Hide any unused subplots in the grid
        for j in range(i + 1, len(axes)):
            axes[j].axis('off')

        # Add a super-title to distinguish plates/conditions
        plt.suptitle(f"Plate: {plate} | Condition: {condition}", fontsize=20, y=1.02)
        
        # Create unique filename: name_plate1.png, name_plate2.png
        name, ext = os.path.splitext(output_image_base)
        final_output_path = f"{name}_{plate}{ext}"
        
        plt.tight_layout()
        plt.savefig(final_output_path, bbox_inches='tight', dpi=300)
        plt.close()
        print(f"Grid plot for {plate} saved to: {final_output_path}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python plot_sample_grids.py <input_csv> <output_image.png>")
    else:
        input_csv = sys.argv[1]
        output_image = sys.argv[2]
        
        # Ensure output directory exists
        input_dir = os.path.dirname(os.path.abspath(input_csv))
        output_path = os.path.join(input_dir, output_image)
        
        plot_sample_grids(input_csv, output_path)
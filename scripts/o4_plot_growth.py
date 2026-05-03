import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import sys
import os

def plot_growth_analysis(input_csv, output_individual, output_summary):
    # Set the global styling
    sns.set_theme(style="ticks")
    
    # Load the data
    if not os.path.exists(input_csv):
        print(f"Error: {input_csv} not found.")
        return
    
    df = pd.read_csv(input_csv)
    df['time'] = pd.to_numeric(df['time'])
    df['value'] = pd.to_numeric(df['value'])

    # --- Plot 1: Individual Wells ---
    plt.figure(figsize=(10, 6))
    
    # Use lineplot with 'units' to draw individual lines for every well
    # while 'hue' handles the color grouping by sample
    g1 = sns.lineplot(
        data=df, 
        x='time', 
        y='value', 
        hue='sample', 
        units='well', 
        estimator=None, 
        alpha=0.6, 
        linewidth=1
    )
    
    plt.title('Individual Growth Curves (Seaborn)', fontsize=14)
    plt.xlabel('time (h)', fontsize=12)
    plt.ylabel('OD Value', fontsize=12)
    
    # Style adjustments
    sns.despine() # Remove top and right spines
    plt.legend(title="Samples", bbox_to_anchor=(1.05, 1), loc='upper left')
    
    plt.savefig(output_individual, bbox_inches='tight', dpi=300)
    plt.close()
    print(f"Individual plot saved to: {output_individual}")

    # --- Plot 2: Summary Mean ± SD ---
    plt.figure(figsize=(10, 6))
    
    # Seaborn's lineplot calculates mean and confidence intervals/SD automatically
    # errorbar='sd' calculates the Standard Deviation
    g2 = sns.lineplot(
        data=df, 
        x='time', 
        y='value', 
        hue='sample', 
        # marker='o', 
        errorbar='sd', 
        # err_style='bars',
        # err_kws={'capsize': 3}
    )

    plt.title('Summary Growth: Mean ± SD', fontsize=14)
    plt.xlabel('Time Point', fontsize=12)
    plt.ylabel('Mean OD Value', fontsize=12)
    
    # Style adjustments
    sns.despine()
    plt.legend(title="Samples", bbox_to_anchor=(1.05, 1), loc='upper left')

    plt.savefig(output_summary, bbox_inches='tight', dpi=300)
    plt.close()
    print(f"Summary plot saved to: {output_summary}")

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python plot_growth.py <input_csv> <output_individual.png> <output_summary.png>")
    else:
        input_csv = sys.argv[1]
        output_individual = sys.argv[2]
        output_summary = sys.argv[3]
        # Place outputs in the same folder as input
        input_dir = os.path.dirname(input_csv)
        output_individual_path = os.path.join(input_dir, os.path.basename(output_individual))
        output_summary_path = os.path.join(input_dir, os.path.basename(output_summary))
        plot_growth_analysis(input_csv, output_individual_path, output_summary_path)
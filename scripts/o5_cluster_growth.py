# run: python 05_cluster_growth.py /home/labs/pilpel/elizabev/voodoo2/experiment1/experiment1_filtered.csv experiment1_growth_clustering__.png


import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg') # Prevent VS Code freezing
import matplotlib.pyplot as plt
from scipy.cluster.hierarchy import linkage, dendrogram, fcluster
from scipy.spatial.distance import pdist
from sklearn.cluster import KMeans
import sys
import os
import math

def calculate_elbow(data, max_k=15):
    sse = []
    print("Calculating Elbow Method...")
    for k in range(1, max_k + 1):
        print(f"  Testing K={k}/{max_k}...")
        kmeans = KMeans(n_init=10, n_clusters=k, random_state=42).fit(data)
        sse.append(kmeans.inertia_)
    return sse

def cluster_and_plot(input_csv, output_image, k_clusters=None):
    # Load and prep data
    df = pd.read_csv(input_csv)
    
    # Pivot for clustering
    pivot_df = df.pivot(index='well', columns='time', values='value').dropna()
    data = pivot_df.values

    # Metadata for labels
    meta = df[['well', 'sample']].drop_duplicates().set_index('well')
    # Combine Sample and Well for labels
    leaf_labels = [f"{meta.loc[w, 'sample']}_{w}" for w in pivot_df.index]

    if k_clusters is None:
        sse = calculate_elbow(data)
        plt.figure(figsize=(8, 5))
        plt.plot(range(1, 16), sse, marker='o')
        plt.title("Elbow Plot: Choose K at the 'Bend'")
        plt.xlabel("Number of Clusters")
        plt.ylabel("Inertia (SSE)")
        plt.savefig("elbow_plot.png")
        print("Done. Check 'elbow_plot.png' and choose a cluster number.")
        return

    # Hierarchical Clustering
    linked = linkage(pdist(data, metric='euclidean'), method='ward')
    cluster_ids = fcluster(linked, t=k_clusters, criterion='maxclust')
    pivot_df['cluster'] = cluster_ids

    # Figure Setup
    # Height is increased to accommodate labels and two distinct sections
    fig = plt.figure(figsize=(20, 16))
    
    # 1. Dendrogram (Top Section)
    ax_dendro = fig.add_axes([0.1, 0.55, 0.8, 0.35])
    dendro = dendrogram(
        linked, 
        ax=ax_dendro, 
        labels=leaf_labels,
        leaf_rotation=90,
        leaf_font_size=10,
        color_threshold=linked[-(k_clusters-1), 2] if k_clusters > 1 else 0
    )
    ax_dendro.set_title(f"Clustering Dendrogram (K={k_clusters})", fontsize=16, pad=20)
    for spine in ['top', 'right', 'bottom']: ax_dendro.spines[spine].set_visible(False)
    
    # 2. Cluster Plots (Bottom Section)
    # We create a standard grid with equal widths
    num_cols = 4
    num_rows = math.ceil(k_clusters / num_cols)
    
    # Sort clusters by numeric ID
    unique_clusters = sorted(pivot_df['cluster'].unique())
    
    for i, cluster_id in enumerate(unique_clusters):
        # Calculate grid position
        row = i // num_cols
        col = i % num_cols
        
        # Position mapping: [left, bottom, width, height]
        # These are equal widths regardless of how many wells are in the cluster
        left = 0.1 + (col * (0.8 / num_cols))
        bottom = 0.35 - (row * 0.15) 
        width = (0.8 / num_cols) * 0.9
        height = 0.12
        
        ax_cluster = fig.add_axes([left, bottom, width, height])
        
        # Get wells in this cluster
        wells_in_cluster = pivot_df[pivot_df['cluster'] == cluster_id].index
        
        # Plot individual lines
        for well in wells_in_cluster:
            well_data = df[df['well'] == well].sort_values('time')
            ax_cluster.plot(well_data['time'], well_data['value'], alpha=0.3, linewidth=1)
            
        # Plot Mean Trajectory
        mean_traj = pivot_df[pivot_df['cluster'] == cluster_id].drop(columns='cluster').mean()
        ax_cluster.plot(pivot_df.columns[:-1], mean_traj, color='black', linewidth=2)
        
        ax_cluster.set_title(f"Cluster {cluster_id} (n={len(wells_in_cluster)})", fontsize=11, fontweight='bold')
        ax_cluster.set_xlabel("Hours", fontsize=9)
        if col == 0: ax_cluster.set_ylabel("OD Value", fontsize=9)
        
        # Style
        ax_cluster.tick_params(labelsize=8)
        for spine in ['top', 'right']: ax_cluster.spines[spine].set_visible(False)

    plt.savefig(output_image, bbox_inches='tight', dpi=300)
    print(f"Analysis complete. Plot saved as: {output_image}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python 04_cluster_growth.py <input_csv> <output_png> [K]")
    else:
        k_val = int(sys.argv[3]) if len(sys.argv) > 3 else None
        cluster_and_plot(sys.argv[1], sys.argv[2], k_val)
import os
import argparse
import itertools

import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib
matplotlib.use('Agg')  # write figures to disk without opening windows
import matplotlib.pyplot as plt
from scipy.stats import ttest_rel
from statsmodels.stats.multitest import multipletests

# Example command:
# python analysis_plot_subject_level.py  -metrics-roi ~/nilab/Dermatomal_Mapping_R01/Aim2/data/pilot/BIDS/derivatives/dm_aim2_preprocessing_test_PILOT_ALL/results/n7/subject_metrics_rois_runs.txt  -path-out    ~/nilab/Dermatomal_Mapping_R01/Aim2/data/pilot/BIDS/derivatives/dm_aim2_preprocessing_test_PILOT_ALL/results/n7/plots
# Expected input: space-delimited, no header, one row per (task, run, subject, region):
#   tens threefingers_I sub-XXX left_sc_gm_mask <zscore> <voxels>

COLUMNS = ['task', 'run', 'subject', 'region', 'zscore', 'voxels']

RUN_ORDER = [
    'threefingers_I',
    'threefingers_II',
    'threefingers_reverse_I',
    'threefingers_reverse_II',
]

REGIONS_ROIS = [
    'left_sc_gm_mask', 'right_sc_gm_mask', 'left_sc_mask', 'right_sc_mask',
    'C6_left_sc_gm_mask', 'C6_right_sc_gm_mask',
    'C7_left_sc_gm_mask', 'C7_right_sc_gm_mask',
    'C8_left_sc_gm_mask', 'C8_right_sc_gm_mask',
]

# (label, left ROI, right ROI) used for the heatmap and the laterality index
SEGMENTS = [
    ('WholeGM', 'left_sc_gm_mask', 'right_sc_gm_mask'),
    ('C6', 'C6_left_sc_gm_mask', 'C6_right_sc_gm_mask'),
    ('C7', 'C7_left_sc_gm_mask', 'C7_right_sc_gm_mask'),
    ('C8', 'C8_left_sc_gm_mask', 'C8_right_sc_gm_mask'),
]

YLABELS = {'zscore': 'Mean Z Score', 'voxels': 'Active voxels', 'lr': 'LR Index (voxels)'}


def get_parser():
    parser = argparse.ArgumentParser(description='Create subject level plots for the TENS three-finger runs.')
    parser.add_argument('-metrics-roi', type=str, required=True, help='Path to the ROI metrics file')
    parser.add_argument('-path-out', type=str, required=True, help='Path to the output directory')
    parser.add_argument('-keep-zero-z', action='store_true',
                        help='Keep z=0 (ROI with no active voxels) in z-score means/tests. '
                             'By default these are treated as missing, since 0 is not a measured z-score.')
    return parser


def load_roi_metrics(path, keep_zero_z=False):
    """Read the ROI file, drop incomplete rows and duplicate rows."""
    df = pd.read_csv(path, sep=r'\s+', header=None, names=COLUMNS, engine='python')
    n_raw = len(df)

    # Rows written before the metrics were computed have no zscore/voxels
    df = df.dropna(subset=['zscore', 'voxels'])
    n_complete = len(df)

    # Each (run, subject, region) is written several times with identical values
    dup_check = df.groupby(['run', 'subject', 'region'])[['zscore', 'voxels']].nunique()
    conflicting = dup_check[(dup_check > 1).any(axis=1)]
    if not conflicting.empty:
        print('WARNING: duplicated entries with different values (keeping the first):')
        print(conflicting)
    df = df.drop_duplicates(subset=['run', 'subject', 'region'], keep='first').copy()

    df['voxels'] = df['voxels'].astype(int)
    if not keep_zero_z:
        df.loc[df['voxels'] == 0, 'zscore'] = np.nan

    print(f'Read {n_raw} rows: {n_raw - n_complete} incomplete dropped, '
          f'{n_complete - len(df)} duplicates dropped, {len(df)} kept.')
    print(f'Subjects (n={df.subject.nunique()}): {sorted(df.subject.unique())}')
    print(f'Runs: {sorted(df.run.unique())}')
    return df


def add_lr_index(df):
    """Laterality index from voxel counts: (L - R) / (L + R), per run/subject/segment."""
    rows = []
    for (run, subject), grp in df.groupby(['run', 'subject']):
        vox = grp.set_index('region')['voxels']
        for label, left_roi, right_roi in SEGMENTS:
            if left_roi in vox and right_roi in vox:
                total = vox[left_roi] + vox[right_roi]
                lr = (vox[left_roi] - vox[right_roi]) / total if total > 0 else np.nan
                rows.append({'run': run, 'subject': subject, 'region': f'{label}', 'lr': lr})
    return pd.DataFrame(rows)


def style_axis(ax):
    for axis in ['bottom', 'left']:
        ax.spines[axis].set_linewidth(1.5)
        ax.spines[axis].set_color('black')
    for axis in ['top', 'right']:
        ax.spines[axis].set_visible(False)
    ax.tick_params(labelsize=8, width=1.5, colors='black', bottom=False)


def plot_subject_lines(df, measure, region, path_out, runs):
    """Subject spaghetti plot across runs with mean ± SD overlaid."""
    data = df[df.region == region]
    if data.empty:
        return

    fig, ax = plt.subplots(figsize=(6, 4))
    x = np.arange(len(runs))

    wide = data.pivot(index='subject', columns='run', values=measure).reindex(columns=runs)
    for subject, yvals in wide.iterrows():
        ax.plot(x, yvals.values, color=(255/255, 208/255, 0/255), marker='o', markersize=3, linewidth=1)

    means = wide.mean()
    sds = wide.std()
    ns = wide.count()
    ax.errorbar(x, means.values, yerr=sds.values, color='black',
                linewidth=3, elinewidth=3, capsize=5, markeredgewidth=3)

    fmt = '.0f' if measure == 'voxels' else '.2f'
    ymin, ymax = np.nanmin(wide.values), np.nanmax(wide.values)
    label_y = ymax + 0.08 * (ymax - ymin)
    for xi, mean, sd, n in zip(x, means, sds, ns):
        if np.isfinite(mean):
            ax.text(xi, label_y, f'{mean:{fmt}}±{sd:{fmt}}\n(n={n})',
                    ha='center', va='bottom', fontsize=7)
    ax.set_ylim(top=ymax + 0.25 * (ymax - ymin))

    if measure == 'lr':
        ax.axhline(0, color='grey', linewidth=1, linestyle='--')

    ax.set_xticks(x)
    ax.set_xticklabels([r.replace('threefingers_', '') for r in runs], rotation=30)
    ax.set_xlabel('Run (threefingers_…)')
    ax.set_ylabel(YLABELS[measure], fontsize=14)
    ax.set_title(region)
    style_axis(ax)

    fig.tight_layout()
    fig.savefig(os.path.join(path_out, f'{measure}_{region}_subject.png'),
                dpi=600, bbox_inches='tight', pad_inches=0, transparent=True)
    plt.close(fig)


def paired_tests(df, measure, regions, runs):
    """Paired t-tests between every pair of runs, per region, FDR-corrected within each region."""
    results = []
    for region in regions:
        wide = df[df.region == region].pivot(index='subject', columns='run', values=measure)
        region_rows = []
        for run_i, run_j in itertools.combinations(runs, 2):
            if run_i not in wide or run_j not in wide:
                continue
            pair = wide[[run_i, run_j]].dropna()
            if len(pair) >= 3:
                t, p = ttest_rel(pair[run_i], pair[run_j])
            else:
                t, p = np.nan, np.nan
            region_rows.append({'measure': measure, 'region': region, 'run_1': run_i, 'run_2': run_j,
                                'n': len(pair), 'mean_1': pair[run_i].mean(), 'mean_2': pair[run_j].mean(),
                                't': t, 'p': p})
        valid = [r for r in region_rows if np.isfinite(r['p'])]
        if valid:
            _, p_fdr, _, _ = multipletests([r['p'] for r in valid], method='fdr_bh')
            for r, pf in zip(valid, p_fdr):
                r['p_fdr'] = pf
        results.extend(region_rows)
    return pd.DataFrame(results)


def plot_heatmap(df, measure, path_out, runs):
    """Rows = runs, columns = left/right GM per segment; cells = group mean."""
    col_labels = []
    for label, _, _ in SEGMENTS:
        col_labels += [f'{label}\nL', f'{label}\nR']

    values = []
    for run in runs:
        row = []
        for _, left_roi, right_roi in SEGMENTS:
            for roi in (left_roi, right_roi):
                row.append(df[(df.run == run) & (df.region == roi)][measure].mean())
        values.append(row)

    heat_df = pd.DataFrame(values, index=[r.replace('threefingers_', '') for r in runs], columns=col_labels)

    fig, ax = plt.subplots(figsize=(8, 4))
    fmt = '.2f' if measure == 'zscore' else '.0f'
    sns.heatmap(heat_df, annot=True, fmt=fmt, cmap='Reds', linewidths=0.5,
                cbar_kws={'label': YLABELS[measure]}, ax=ax)
    # visual separator between segments
    for k in range(2, len(col_labels), 2):
        ax.axvline(k, color='white', linewidth=3)
    ax.set_xlabel('Region')
    ax.set_ylabel('Run (threefingers_…)')
    ax.set_title(f'Segmental activation (group mean, {measure})')
    plt.setp(ax.get_yticklabels(), rotation=0)

    fig.tight_layout()
    fig.savefig(os.path.join(path_out, f'{measure}_segmental_heatmap_subject.png'),
                dpi=600, bbox_inches='tight', pad_inches=0, transparent=True)
    plt.close(fig)
    return heat_df


def main():
    args = get_parser().parse_args()
    path_out = os.path.expanduser(args.path_out)
    os.makedirs(path_out, exist_ok=True)

    dataset_roi = load_roi_metrics(os.path.expanduser(args.metrics_roi), keep_zero_z=args.keep_zero_z)
    runs = [r for r in RUN_ORDER if r in dataset_roi.run.unique()]
    dataset_roi.to_csv(os.path.join(path_out, 'subject_metrics_rois_clean.csv'), index=False)

    # Laterality index derived from left/right voxel counts
    dataset_lr = add_lr_index(dataset_roi)
    dataset_lr.to_csv(os.path.join(path_out, 'subject_lr_index.csv'), index=False)

    # 1) Subject-level line plots per ROI
    for measure in ['zscore', 'voxels']:
        for region in REGIONS_ROIS:
            plot_subject_lines(dataset_roi, measure, region, path_out, runs)
    for label, _, _ in SEGMENTS:
        plot_subject_lines(dataset_lr, 'lr', label, path_out, runs)

    # 2) Paired t-tests between runs (FDR within each region)
    stats = pd.concat([
        paired_tests(dataset_roi, 'zscore', REGIONS_ROIS, runs),
        paired_tests(dataset_roi, 'voxels', REGIONS_ROIS, runs),
        paired_tests(dataset_lr, 'lr', [s[0] for s in SEGMENTS], runs),
    ], ignore_index=True)
    stats.to_csv(os.path.join(path_out, 'paired_ttests_runs.csv'), index=False, float_format='%.4g')
    sig = stats[stats['p'] < 0.05]
    print(f'\nPaired t-tests: {len(stats)} comparisons, {len(sig)} with uncorrected p<0.05, '
          f'{(stats.get("p_fdr", pd.Series(dtype=float)) < 0.05).sum()} with FDR p<0.05')
    if not sig.empty:
        print(sig[['measure', 'region', 'run_1', 'run_2', 'n', 't', 'p', 'p_fdr']].to_string(index=False))

    # 3) Segmental heatmaps
    for measure in ['zscore', 'voxels']:
        heat_df = plot_heatmap(dataset_roi, measure, path_out, runs)
        print(f'\nGroup mean {measure}:\n{heat_df.round(2).to_string()}')


if __name__ == '__main__':
    main()
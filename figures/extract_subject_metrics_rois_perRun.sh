#!/bin/sh
# 
#

#Initialization of parameters
data_path=/home/sbedard/nilab/Dermatomal_Mapping_R01/Aim2/data/pilot/BIDS/derivatives/
data_out=${data_path}/dm_aim2_preprocessing_test_PILOT_ALL/results/n7

task=tens
runs=(threefingers_I threefingers_II threefingers_reverse_I threefingers_reverse_II)
subjects=(sub-DMAim2HCStimPilot004 sub-DMAim2HCStimPilot005 sub-DMAim2FTHC003 sub-DMAim2FTHC014 sub-DMAim2FTHC008 sub-DMAim2FTHC009 sub-DMAim2FTHC012)
rois=(left_sc_gm_mask right_sc_gm_mask left_sc_mask right_sc_mask C6_left_sc_gm_mask C6_right_sc_gm_mask C7_left_sc_gm_mask C7_right_sc_gm_mask C8_left_sc_gm_mask C8_right_sc_gm_mask) # left_sc_vh_mask right_sc_vh_mask left_sc_vq_mask right_sc_vq_mask)
#rois=(left_sc_mask right_sc_mask left_vh_mask right_vh_mask left_vq_mask right_vq_mask)

mkdir -p ${data_out}
rm -f subject_metrics_rois_runs.txt
#rm -f subject_metrics_rois.txt
echo task run subject region cope zscore_sc voxels_sc >> subject_metrics_rois_runs.txt
#echo task run subject region zscore_sc voxels_sc >> subject_metrics_rois.txt
cope=(1 2 3)
for run in ${runs[@]}; do
    for subject in ${subjects[@]}; do
        for c in ${cope[@]}; do

            for roi in ${rois[@]}; do

                session=""

                echo ${task} ${run} ${subject} ${roi} cope${c}
                #echo "${data_path}/dm_aim2_preprocessing_test_PILOT_ALL/data_processed/${subject}/ses-${session}spinalcord/func/run-${run}/${subject}_first_level.feat/thresh_zstat${cope}.nii.gz
                zscore=`fslstats ${data_path}/dm_aim2_preprocessing_test_PILOT_ALL/data_processed/${subject}/ses-${session}spinalcord/func/run-${run}/${subject}_first_level.feat/thresh_zstat${c}.nii.gz -k ${data_path}/masks/rois_n7/${roi}.nii.gz -M`
                voxels=`fslstats ${data_path}/dm_aim2_preprocessing_test_PILOT_ALL/data_processed/${subject}/ses-${session}spinalcord/func/run-${run}/${subject}_first_level.feat/thresh_zstat${c}.nii.gz -k ${data_path}/masks/rois_n7/${roi}.nii.gz -V | cut -d " " -f1`
                #zscore=`fslstats ${data_path}/preprocessing_ALL/${subject}/ses-${session}spinalcord/func/run-${run}/${subject}_ses-${session}spinalcord_task-${task}_run-${run}_bold_mc2_pnm_stc2template_smooth225_trialwise_second_level.gfeat/cope1.feat/thresh_zstat1.nii.gz -k ${data_path}/masks/rois_n25/${roi}.nii.gz -M`
                #voxels=`fslstats ${data_path}/preprocessing_ALL/${subject}/ses-${session}spinalcord/func/run-${run}/${subject}_ses-${session}spinalcord_task-${task}_run-${run}_bold_mc2_pnm_stc2template_smooth225_trialwise_second_level.gfeat/cope1.feat/thresh_zstat1.nii.gz -k ${data_path}/masks/rois_n25/${roi}.nii.gz -V | cut -d " " -f1`

                echo ${task} ${run} ${subject} ${roi}  cope${c} ${zscore} ${voxels}
                echo ${task} ${run} ${subject} ${roi}  cope${c} ${zscore} ${voxels} >> subject_metrics_rois_runs.txt
                #echo ${task} ${run} ${subject} ${roi} ${zscore} ${voxels} >> subject_metrics_rois.txt

            done
        done
    done
done

mv subject_metrics_rois_runs.txt ${data_out}/subject_metrics_rois_runs.txt
#mv subject_metrics_rois.txt ${data_out}/subject_metrics_rois.txt
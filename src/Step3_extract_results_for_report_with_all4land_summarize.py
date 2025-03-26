import os
import pandas as pd
import pathlib
import numpy as np
import matplotlib.pyplot as plt

from omegaconf import OmegaConf
from recorded_station_codes import khoa_tideObs_en2kr, khoa_tideObs_kr2code
from sklearn.metrics import confusion_matrix, classification_report


def f1_score(y_true, y_pred, zero_division=1.0):
    tp = np.sum((y_true == 1) & (y_pred == 1))
    fp = np.sum((y_true == 0) & (y_pred == 1))
    tn = np.sum((y_true == 0) & (y_pred == 0))
    fn = np.sum((y_true == 1) & (y_pred == 0))

    assert tp + fp + tn + fn == len(y_true)
    f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn != 0 else zero_division
    return round(f1, 2)


if __name__ == "__main__":
    csv_path = "D:/2024/HTY/Code/HTY_deploy/save/miscellaneous/gt_ai_all4land"
    csv_save_path = "save/miscellaneous/gt_ai_all4land"

    # stations = cfg.station_list.non_fieldWork
    stations = [
        "Incheon",
        "Janghang",
        "Tongyeong",
        "Yeonggwang",
        "Mokpo",
        "Jindo",
        "Wando",
        "Yeosu",
        "Sokcho",
        "Busan",
        "Jeju",
        "Seongsanpo",
        "Seogwipo",
    ]
    months = [
        7,
        8,
        9,
    ]

    # 8월 19일 3시 ~ 8월 20일 18시

    # 8월 18일 0시 ~ 8월 23일 0시, 7월 6일 ~ 9일, 7월 21일 ~ 24일, 9월 3일 ~ 9월 6일, 9월 18일 ~ 9월 21일

    df_all = pd.DataFrame(index=["24h", "48h"], columns=stations)
    df_all_all4land = pd.DataFrame(index=["24h", "48h"], columns=stations)
    df_typhoon = pd.DataFrame(index=["24h", "48h"], columns=stations)
    df_typhoon_all4land = pd.DataFrame(index=["24h", "48h"], columns=stations)
    df_toht = pd.DataFrame(index=["24h", "48h"], columns=stations)
    df_toht_all4land = pd.DataFrame(index=["24h", "48h"], columns=stations)

    for station in stations:
        df_merged = pd.DataFrame()
        csvs = os.listdir(csv_path)
        csvs = [csv for csv in csvs if station in csv]
        for csv in csvs:  # 7, 8, 9월 합치기
            df = pd.read_csv(os.path.join(csv_path, csv), index_col=0)
            df_merged = pd.concat([df_merged, df])

        # FIXME '관심': 0, '주의': 1, '경계': 2, '위험': 3

        # for c in range(4):
        #     print(f"class {c} count: \n{np.sum(df_merged == c)}")
        # print()

        # !!! 순서 중요함
        df_merged[df_merged <= 1] = 0
        df_merged[df_merged > 1] = 1
        # print(f"class 1 count: \n{np.sum(df_merged == 1)}")
        # print()

        df_24 = df_merged.filter(like="24")
        df_48 = df_merged.filter(like="48")

        # Assuming df_24 and df_48 have columns like 'label_24h_gt', 'label_24h_ai', 'label_24h_all4land'
        y_true_24 = df_24["label_24h_gt"]
        y_pred_24_ai = df_24["label_24h_ai"]
        y_pred_24_all4land = df_24["label_24h_all4land"]

        y_true_48 = df_48["label_48h_gt"]
        y_pred_48_ai = df_48["label_48h_ai"]
        y_pred_48_all4land = df_48["label_48h_all4land"]

        df_all.loc["24h", station] = f1_score(
            y_true_24, y_pred_24_ai, zero_division=1.0
        )
        df_all_all4land.loc["24h", station] = f1_score(
            y_true_24, y_pred_24_all4land, zero_division=1.0
        )
        df_all.loc["48h", station] = f1_score(
            y_true_48, y_pred_48_ai, zero_division=1.0
        )
        df_all_all4land.loc["48h", station] = f1_score(
            y_true_48, y_pred_48_all4land, zero_division=1.0
        )

        #  ===================== TYPHOON =====================
        # Filter df_24 and df_48 for the specific time period
        df_24_typhoon = df_24.loc["2024-08-19 03:00:00":"2024-08-20 18:00:00"]
        df_48_typhoon = df_48.loc["2024-08-19 03:00:00":"2024-08-20 18:00:00"]

        # Confusion matrix and classification report for 24h filtered
        y_true_24_typhoon = df_24_typhoon["label_24h_gt"]
        y_pred_24_ai_typhoon = df_24_typhoon["label_24h_ai"]
        y_pred_24_all4land_typhoon = df_24_typhoon["label_24h_all4land"]

        # Confusion matrix and classification report for 48h filtered
        y_true_48_typhoon = df_48_typhoon["label_48h_gt"]
        y_pred_48_ai_typhoon = df_48_typhoon["label_48h_ai"]
        y_pred_48_all4land_typhoon = df_48_typhoon["label_48h_all4land"]

        df_typhoon.loc["24h", station] = f1_score(
            y_true_24_typhoon, y_pred_24_ai_typhoon, zero_division=1.0
        )
        df_typhoon_all4land.loc["24h", station] = f1_score(
            y_true_24_typhoon, y_pred_24_all4land_typhoon, zero_division=1.0
        )
        df_typhoon.loc["48h", station] = f1_score(
            y_true_48_typhoon, y_pred_48_ai_typhoon, zero_division=1.0
        )
        df_typhoon_all4land.loc["48h", station] = f1_score(
            y_true_48_typhoon, y_pred_48_all4land_typhoon, zero_division=1.0
        )

        #  ===================== TOHT =====================
        # Define the time periods
        time_periods = [
            ("2024-08-18 00:00:00", "2024-08-23 00:00:00"),
            ("2024-07-06 00:00:00", "2024-07-09 23:59:59"),
            ("2024-07-21 00:00:00", "2024-07-24 23:59:59"),
            ("2024-09-03 00:00:00", "2024-09-06 23:59:59"),
            ("2024-09-18 00:00:00", "2024-09-21 23:59:59"),
        ]

        df_24_toht = pd.DataFrame()
        df_48_toht = pd.DataFrame()
        for start_time, end_time in time_periods:
            df_24_typhoon = df_24.loc[start_time:end_time]
            df_48_typhoon = df_48.loc[start_time:end_time]

            df_24_toht = pd.concat([df_24_toht, df_24_typhoon])
            df_48_toht = pd.concat([df_48_toht, df_48_typhoon])

        # Confusion matrix and classification report for 24h toht
        y_true_24_toht = df_24_toht["label_24h_gt"]
        y_pred_24_ai_toht = df_24_toht["label_24h_ai"]
        y_pred_24_all4land_toht = df_24_toht["label_24h_all4land"]

        # Confusion matrix and classification report for 48h toht
        y_true_48_toht = df_48_toht["label_48h_gt"]
        y_pred_48_ai_toht = df_48_toht["label_48h_ai"]
        y_pred_48_all4land_toht = df_48_toht["label_48h_all4land"]

        df_toht.loc["24h", station] = f1_score(
            y_true_24_toht, y_pred_24_ai_toht, zero_division=1.0
        )
        df_toht_all4land.loc["24h", station] = f1_score(
            y_true_24_toht, y_pred_24_all4land_toht, zero_division=1.0
        )
        df_toht.loc["48h", station] = f1_score(
            y_true_48_toht, y_pred_48_ai_toht, zero_division=1.0
        )
        df_toht_all4land.loc["48h", station] = f1_score(
            y_true_48_toht, y_pred_48_all4land_toht, zero_division=1.0
        )

    # Save the results
    df_all.to_csv(os.path.join(csv_save_path, "df_all.csv"))
    df_all_all4land.to_csv(os.path.join(csv_save_path, "df_all_all4land.csv"))
    df_typhoon.to_csv(os.path.join(csv_save_path, "df_typhoon.csv"))
    df_typhoon_all4land.to_csv(os.path.join(csv_save_path, "df_typhoon_all4land.csv"))
    df_toht.to_csv(os.path.join(csv_save_path, "df_toht.csv"))
    df_toht_all4land.to_csv(os.path.join(csv_save_path, "df_toht_all4land.csv"))

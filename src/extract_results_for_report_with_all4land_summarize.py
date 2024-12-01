import os
import pandas as pd
import pathlib
import numpy as np
import matplotlib.pyplot as plt

from omegaconf import OmegaConf
from recorded_station_codes import khoa_tideObs_en2kr, khoa_tideObs_kr2code
from sklearn.metrics import confusion_matrix, classification_report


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

    df_merged = pd.DataFrame()
    for station in stations:
        csvs = os.listdir(csv_path)
        csvs = [csv for csv in csvs if station in csv]
        for csv in csvs:
            df = pd.read_csv(os.path.join(csv_path, csv), index_col=0)
            df_merged = pd.concat([df_merged, df])

        df_merged[df_merged != 0] = 1
        df_24 = df_merged.filter(like="24")
        df_48 = df_merged.filter(like="48")

        # Assuming df_24 and df_48 have columns like 'label_24h_gt', 'label_24h_ai', 'label_24h_all4land'
        y_true_24 = df_24["label_24h_gt"]
        y_pred_24_ai = df_24["label_24h_ai"]
        y_pred_24_all4land = df_24["label_24h_all4land"]

        y_true_48 = df_48["label_48h_gt"]
        y_pred_48_ai = df_48["label_48h_ai"]
        y_pred_48_all4land = df_48["label_48h_all4land"]

        # Confusion matrix and classification report for 24h
        cm_24_ai = confusion_matrix(y_true_24, y_pred_24_ai)
        cm_24_all4land = confusion_matrix(y_true_24, y_pred_24_all4land)
        report_24_ai = classification_report(y_true_24, y_pred_24_ai)
        report_24_all4land = classification_report(y_true_24, y_pred_24_all4land)

        print("Confusion Matrix for 24h AI:")
        print(cm_24_ai)
        print("Classification Report for 24h AI:")
        print(report_24_ai)

        print("Confusion Matrix for 24h All4Land:")
        print(cm_24_all4land)
        print("Classification Report for 24h All4Land:")
        print(report_24_all4land)


        13개 지점별 f1 score를 표로 정리하도록!!



        # Confusion matrix and classification report for 48h
        # 행: 실제값 [0, 1], 열: 예측값 [0, 1]
        cm_48_ai = confusion_matrix(y_true_48, y_pred_48_ai)
        cm_48_all4land = confusion_matrix(y_true_48, y_pred_48_all4land)
        report_48_ai = classification_report(y_true_48, y_pred_48_ai)
        report_48_all4land = classification_report(y_true_48, y_pred_48_all4land)

        print("Confusion Matrix for 48h AI:")
        print(cm_48_ai)
        print("Classification Report for 48h AI:")
        print(report_48_ai)

        print("Confusion Matrix for 48h All4Land:")
        print(cm_48_all4land)
        print("Classification Report for 48h All4Land:")
        print(report_48_all4land)

        #  ===================== TYPHOON =====================
        # Filter df_24 and df_48 for the specific time period
        df_24_filtered = df_24.loc["2023-08-19 03:00:00":"2023-08-20 18:00:00"]
        df_48_filtered = df_48.loc["2023-08-19 03:00:00":"2023-08-20 18:00:00"]

        # Confusion matrix and classification report for 24h filtered
        y_true_24_filtered = df_24_filtered["label_24h_gt"]
        y_pred_24_ai_filtered = df_24_filtered["label_24h_ai"]
        y_pred_24_all4land_filtered = df_24_filtered["label_24h_all4land"]

        cm_24_ai_filtered = confusion_matrix(y_true_24_filtered, y_pred_24_ai_filtered)
        cm_24_all4land_filtered = confusion_matrix(
            y_true_24_filtered, y_pred_24_all4land_filtered
        )
        report_24_ai_filtered = classification_report(
            y_true_24_filtered, y_pred_24_ai_filtered
        )
        report_24_all4land_filtered = classification_report(
            y_true_24_filtered, y_pred_24_all4land_filtered
        )

        print("Filtered Confusion Matrix for 24h AI:")
        print(cm_24_ai_filtered)
        print("Filtered Classification Report for 24h AI:")
        print(report_24_ai_filtered)

        print("Filtered Confusion Matrix for 24h All4Land:")
        print(cm_24_all4land_filtered)
        print("Filtered Classification Report for 24h All4Land:")
        print(report_24_all4land_filtered)

        # Confusion matrix and classification report for 48h filtered
        y_true_48_filtered = df_48_filtered["label_48h_gt"]
        y_pred_48_ai_filtered = df_48_filtered["label_48h_ai"]
        y_pred_48_all4land_filtered = df_48_filtered["label_48h_all4land"]

        cm_48_ai_filtered = confusion_matrix(y_true_48_filtered, y_pred_48_ai_filtered)
        cm_48_all4land_filtered = confusion_matrix(
            y_true_48_filtered, y_pred_48_all4land_filtered
        )
        report_48_ai_filtered = classification_report(
            y_true_48_filtered, y_pred_48_ai_filtered
        )
        report_48_all4land_filtered = classification_report(
            y_true_48_filtered, y_pred_48_all4land_filtered
        )

        print("Filtered Confusion Matrix for 48h AI:")
        print(cm_48_ai_filtered)
        print("Filtered Classification Report for 48h AI:")
        print(report_48_ai_filtered)

        print("Filtered Confusion Matrix for 48h All4Land:")
        print(cm_48_all4land_filtered)
        print("Filtered Classification Report for 48h All4Land:")
        print(report_48_all4land_filtered)

        #  ===================== TOHT =====================
        # Define the time periods
        time_periods = [
            ("2023-08-18 00:00:00", "2023-08-23 00:00:00"),
            ("2023-07-06 00:00:00", "2023-07-09 23:59:59"),
            ("2023-07-21 00:00:00", "2023-07-24 23:59:59"),
            ("2023-09-03 00:00:00", "2023-09-06 23:59:59"),
            ("2023-09-18 00:00:00", "2023-09-21 23:59:59"),
        ]

        df_24_toht = pd.DataFrame()
        df_48_toht = pd.DataFrame()
        for start_time, end_time in time_periods:
            df_24_filtered = df_24.loc[start_time:end_time]
            df_48_filtered = df_48.loc[start_time:end_time]

            df_24_toht = pd.concat([df_24_toht, df_24_filtered])
            df_48_toht = pd.concat([df_48_toht, df_48_filtered])

        # Confusion matrix and classification report for 24h toht
        y_true_24_toht = df_24_toht["label_24h_gt"]
        y_pred_24_ai_toht = df_24_toht["label_24h_ai"]
        y_pred_24_all4land_toht = df_24_toht["label_24h_all4land"]

        cm_24_ai_toht = confusion_matrix(y_true_24_toht, y_pred_24_ai_toht)
        cm_24_all4land_toht = confusion_matrix(y_true_24_toht, y_pred_24_all4land_toht)
        report_24_ai_toht = classification_report(y_true_24_toht, y_pred_24_ai_toht)
        report_24_all4land_toht = classification_report(
            y_true_24_toht, y_pred_24_all4land_toht
        )

        print("TOHT Confusion Matrix for 24h AI:")
        print(cm_24_ai_toht)
        print("TOHT Classification Report for 24h AI:")
        print(report_24_ai_toht)

        print("TOHT Confusion Matrix for 24h All4Land:")
        print(cm_24_all4land_toht)
        print("TOHT Classification Report for 24h All4Land:")
        print(report_24_all4land_toht)

        # Confusion matrix and classification report for 48h toht
        y_true_48_toht = df_48_toht["label_48h_gt"]
        y_pred_48_ai_toht = df_48_toht["label_48h_ai"]
        y_pred_48_all4land_toht = df_48_toht["label_48h_all4land"]

        cm_48_ai_toht = confusion_matrix(y_true_48_toht, y_pred_48_ai_toht)
        cm_48_all4land_toht = confusion_matrix(y_true_48_toht, y_pred_48_all4land_toht)
        report_48_ai_toht = classification_report(y_true_48_toht, y_pred_48_ai_toht)
        report_48_all4land_toht = classification_report(
            y_true_48_toht, y_pred_48_all4land_toht
        )

        print("TOHT Confusion Matrix for 48h AI:")
        print(cm_48_ai_toht)
        print("TOHT Classification Report for 48h AI:")
        print(report_48_ai_toht)

        print("TOHT Confusion Matrix for 48h All4Land:")
        print(cm_48_all4land_toht)
        print("TOHT Classification Report for 48h All4Land:")
        print(report_48_all4land_toht)

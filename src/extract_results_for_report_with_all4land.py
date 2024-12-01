import os
import pandas as pd
import pathlib
import numpy as np
import matplotlib.pyplot as plt

from omegaconf import OmegaConf
from recorded_station_codes import khoa_tideObs_en2kr, khoa_tideObs_kr2code


def is_satisty_criteria(df: pd.DataFrame, df_meta: pd.DataFrame) -> bool:
    # for every feature of criteria
    for i in range(len(df)):
        threshold_type = df_meta["threshold_type"].values[i]
        threshold1 = df_meta["threshold1"].values[i]
        threshold2 = df_meta["threshold2"].values[i]

        arr = df.iloc[i].values

        if threshold_type == 1:
            if not (arr > threshold1).any():
                return False
        elif threshold_type == 2:
            if not (arr < threshold1).any():
                return False
        elif threshold_type == 3:
            if not ((arr > threshold2) & (arr < threshold1)).any():
                return False
        elif threshold_type == 4:
            if not ((arr > threshold1) | (arr < threshold2)).any():
                return False
        else:
            raise ValueError("Invalid threshold type")

    return True


if __name__ == "__main__":
    """TODO:FIXME:
    df_all4land에서 모든 feature별 threshold를 24시간 이내 시간에서 추출한다

    # df_all4land = df_all4land.iloc[0, 23:47]

    모든 기준이 만족되면 class 1 or 2 or 3 or 4
    이걸 모든 날에 대해서 기록한다.

    우리모델도 4단계 라벨을 추출해서 기록한다.

    두 모델을 직접비교 할 수 없다.

    우리모델은 4단계 경보이므로 올포에서 만든거랑은 달라서 직접비교는 안됨
    간접비교만 가능함
    """

    csv_path = "save/output/"
    all4land_path = "save/miscellaneous/output_all4land"
    csv_save_path = "save/miscellaneous/gt_ai_all4land"

    root_dir = pathlib.Path(os.path.abspath(".")).parent  # deploy path
    cfg = OmegaConf.load(f"{root_dir}/HTY_deploy/conf/config.yaml")

    dict_site2KMAarea = {
        "Incheon": "인천경기남부앞바다",
        "Janghang": "충남남부앞바다",
        "Tongyeong": "경남서부남해앞바다",
        "Yeonggwang": "전남북부서해앞바다",
        "Mokpo": "전남중부서해앞바다",
        "Jindo": "전남남부서해앞바다",
        "Wando": "전남서부남해앞바다",
        "Yeosu": "전남동부남해앞바다",
        "Sokcho": "강원북부앞바다",
        "Busan": "부산앞바다",
        "Jeju": "제주도북부앞바다",
        "Seongsanpo": "제주도동부앞바다",
        "Seogwipo": "제주도남부앞바다",
    }

    dict_site2KMAareaNum = {
        "Incheon": 2,
        "Janghang": 4,
        "Tongyeong": 12,
        "Yeonggwang": 7,
        "Mokpo": 8,
        "Jindo": 9,
        "Wando": 10,
        "Yeosu": 11,
        "Sokcho": 21,
        "Busan": 15,
        "Jeju": 23,
        "Seongsanpo": 26,
        "Seogwipo": 25,
    }

    # https://www.khoa.go.kr/hightide/manual/High_Tide_Manual.pdf
    dict_site2TideLevelThresh = {
        "Incheon": [886, 906, 953, 1000],
        "Janghang": [725, 745, 791, 838],
        "Tongyeong": [280, 300, 322, 345],
        "Yeonggwang": [670, 690, 731, 773],
        "Mokpo": [486, 506, 528, 550],
        "Jindo": [380, 400, 425, 450],
        "Wando": [401, 421, 445, 470],
        "Yeosu": [362, 382, 411, 440],
        "Sokcho": [59, 79, 107, 135],
        "Busan": [150, 170, 207, 245],
        "Jeju": [278, 298, 329, 360],
        "Seongsanpo": [223, 243, 281, 320],
        "Seogwipo": [303, 323, 354, 385],
    }

    cfg.pred_horizon = (
        cfg.pred_horizon["ML"] if not cfg.run_DL else cfg.pred_horizon["DL"]
    )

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

    rmse_results = {}
    for station in stations:
        rmse_results[station] = {}
        code = khoa_tideObs_kr2code[khoa_tideObs_en2kr[station]]
        code = code.replace("_", "-")

        kmaAreaNum = dict_site2KMAareaNum[station]
        kmaArea = dict_site2KMAarea[station]

        df_ai = pd.read_csv(csv_path + f"{station}.csv", index_col="timestamp")
        df_ai.index = pd.to_datetime(df_ai.index)

        # all4land에서 예측한 정보를 같이 그려서 비교하려고 함
        # 매일 예측한 정보 of all4land에 맞는 지점의 맞는 조위관측소 예측시간을 가져와서
        # df_all4land를 만들고 같이 가시화, 성능 계산해서 그리기

        # 월별로 분석하는 경우가 있어서, 궂이 월별로 for loop 나눔
        for month in months:
            days = pd.date_range(
                start=f"2024-{month}-01",
                end=f"2024-{month + 1}",
                freq="D",
                inclusive="left",
            )
            df_ai_month = df_ai[df_ai.index.month == month]
            df_ai_month = df_ai_month.drop(columns=["err_log"])

            df_summary = pd.DataFrame(
                index=days,
                columns=[
                    "label_24h_gt",
                    "label_24h_ai",
                    "label_24h_all4land",
                    "label_48h_gt",
                    "label_48h_ai",
                    "label_48h_all4land",
                ],
            )
            df_summary[:] = 0
            for day in days:
                # ======================= all4land 결과 =======================
                df_all4land = pd.read_csv(
                    f"{all4land_path}/model_timeseries_{day.strftime('%Y%m%d')}_for_alarm_v6.csv",
                    encoding="euc-kr",
                )

                df_all4land = df_all4land[df_all4land["area"] == kmaAreaNum]

                df_meta = df_all4land.iloc[:, :23]
                df_24h = df_all4land.iloc[:, 23:47]
                df_48h = df_all4land.iloc[:, 47:71]

                classes = sorted(np.unique(df_meta["type"].values))
                for cls in classes:
                    df_meta_cls = df_meta[df_meta["type"] == cls]
                    df_24h_cls = df_24h[df_meta["type"] == cls]
                    df_48h_cls = df_48h[df_meta["type"] == cls]

                    # 24, 48시간 결과 각각 기록
                    # 더 큰 class가 만족되면 더 큰 class로 기록
                    if is_satisty_criteria(df_24h_cls, df_meta_cls):
                        df_summary.loc[day, "label_24h_all4land"] = cls

                    if is_satisty_criteria(df_48h_cls, df_meta_cls):
                        df_summary.loc[day, "label_48h_all4land"] = cls

                # ======================= AI 결과 =======================
                df_ai_day_24h = df_ai_month[
                    (df_ai_month.index <= (day + pd.Timedelta(hours=24)))
                    & (df_ai_month.index > day)
                ]
                df_ai_day_48h = df_ai_month[
                    (df_ai_month.index <= (day + pd.Timedelta(hours=48)))
                    & (df_ai_month.index > (day + pd.Timedelta(hours=24)))
                ]

                for idx, threshold in enumerate(dict_site2TideLevelThresh[station]):
                    if (df_ai_day_24h["tide_obs"] >= threshold).any():
                        df_summary.loc[day, "label_24h_gt"] = idx + 1
                    if (df_ai_day_48h["tide_obs"] >= threshold).any():
                        df_summary.loc[day, "label_48h_gt"] = idx + 1
                    if (df_ai_day_24h["tide_AI"] >= threshold).any():
                        df_summary.loc[day, "label_24h_ai"] = idx + 1
                    if (df_ai_day_48h["tide_AI"] >= threshold).any():
                        df_summary.loc[day, "label_48h_ai"] = idx + 1

            # print(f"{station} {month}월", df_summary)
            df_summary.to_csv(f"{csv_save_path}/{station}_month{month}_summary.csv")
            print(f"{station} {month}월 done")

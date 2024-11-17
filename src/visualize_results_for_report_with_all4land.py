import os
import pandas as pd
import pathlib
import numpy as np
import matplotlib.pyplot as plt

from omegaconf import OmegaConf
from recorded_station_codes import khoa_tideObs_en2kr, khoa_tideObs_kr2code

if __name__ == "__main__":
    csv_path = "save/output/"
    all4land_path = "save/miscellaneous/output_all4land"
    img_save_path = "D:/2024/HTY/Result/deploy_visualization"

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

        df = pd.read_csv(csv_path + f"{station}.csv", index_col="timestamp")
        df.index = pd.to_datetime(df.index)

        # all4land에서 예측한 정보를 같이 그려서 비교하려고 함
        # 매일 예측한 정보 of all4land에 맞는 지점의 맞는 조위관측소 예측시간을 가져와서
        # df_all4land를 만들고 같이 가시화, 성능 계산해서 그리기

        for month in months:
            days = pd.date_range(
                start=f"2024-{month}-01",
                end=f"2024-{month + 1}",
                freq="D",
                inclusive="left",
            )

            # record all4land predictions
            list_df_all4land = []
            for day in days:
                df_all4land = pd.read_csv(
                    f"{all4land_path}/model_timeseries_{day.strftime('%Y%m%d')}_for_alarm_v6.csv",
                    encoding="euc-kr",
                )
                df_all4land = df_all4land[df_all4land.area == kmaAreaNum]
                df_all4land = df_all4land[df_all4land.code == code]
                df_all4land = df_all4land[
                    ["조위" in item for item in df_all4land.detail]
                ]
                df_all4land = df_all4land.iloc[0, 23:47]
                df_all4land = df_all4land.to_frame()
                df_all4land.index = [
                    day + pd.Timedelta(f"{idx}H") for idx in df_all4land.index
                ]
                df_all4land.columns = ["tide_all4land"]

                list_df_all4land.append(df_all4land)

            df_all4land_merged = pd.concat(list_df_all4land)
            df_all4land_merged.index.name = "timestamp"

            # select month from obs and ai
            df_month = df[df.index.month == month]
            df_month = df_month.drop(columns=["err_log"])

            # merge obs, ai, all4land
            df_merged = df_month.merge(
                df_all4land_merged, left_index=True, right_index=True
            )
            df_merged.replace(np.inf, np.nan, inplace=True)
            df_merged.replace(-np.inf, np.nan, inplace=True)

            # Calculate residuals for all4land predictions
            residual_astro = df_merged["tide_obs"] - df_merged["tide_astro"]
            residual_ai = df_merged["tide_obs"] - df_merged["tide_AI"]
            residual_all4land = df_merged["tide_obs"] - df_merged["tide_all4land"]

            rmse_astro = residual_astro.apply(lambda x: x**2).mean() ** 0.5
            rmse_ai = residual_ai.apply(lambda x: x**2).mean() ** 0.5
            rmse_all4land = residual_all4land.apply(lambda x: x**2).mean() ** 0.5

            rmse_results[station][f"{month}월"] = {
                "rmse_astro": rmse_astro,
                "rmse_ai": rmse_ai,
                "rmse_all4land": rmse_all4land,
            }

            # Plot the results
            date = df_merged.index[0]
            plt.ioff()
            plt.figure(figsize=(15, 5))
            plt.plot(residual_astro, label="Residual Astro", color="red")
            plt.plot(residual_ai, label="Residual AI", color="blue")
            plt.plot(residual_all4land, label="Residual All4Land", color="yellow")
            plt.title(
                f'{station} on {date.strftime("%Y-%m")}\n RMSE [Astro: {rmse_astro:.2f}, AI: {rmse_ai:.2f}, All4Land: {rmse_all4land:.2f}]',
                fontsize=20,
            )
            plt.xlabel("Time", fontsize=17)
            plt.ylabel("Residual", fontsize=17)
            plt.legend(loc="lower center")
            plt.grid(True)

            img_filename = os.path.join(
                img_save_path, f'{station}_{date.strftime("%Y%m")}.jpg'
            )
            plt.tight_layout()
            plt.savefig(img_filename)
            plt.close()

        # Save RMSE results
        avg_rmse_astro = np.mean([rmse_results[station][f"{month}월"]["rmse_astro"] for month in months])
        avg_rmse_ai = np.mean([rmse_results[station][f"{month}월"]["rmse_ai"] for month in months])
        avg_rmse_all4land = np.mean([rmse_results[station][f"{month}월"]["rmse_all4land"] for month in months])

        rmse_results[station]["avg_rmse"] = {
            "avg_rmse_astro": avg_rmse_astro,
            "avg_rmse_ai": avg_rmse_ai,
            "avg_rmse_all4land": avg_rmse_all4land,
        }


    # Reformat rmse_results to match the desired structure
    reformatted_results = {}
    for station, results in rmse_results.items():
        reformatted_results[f"{station}_avg"] = {
            "astro": results["avg_rmse"]["avg_rmse_astro"],
            "ai": results["avg_rmse"]["avg_rmse_ai"],
            "all4land": results["avg_rmse"]["avg_rmse_all4land"],
        }
        for month in months:
            reformatted_results[f"{station}_{month}월"] = {
                "astro": results[f"{month}월"]["rmse_astro"],
                "ai": results[f"{month}월"]["rmse_ai"],
                "all4land": results[f"{month}월"]["rmse_all4land"],
            }

    rmse_results_df = pd.DataFrame(reformatted_results).T
    rmse_results_df["improvement"] = (
        (rmse_results_df["astro"] - rmse_results_df["ai"]) / rmse_results_df["astro"]
    ) * 100
    
    rmse_results_df.to_csv("save/miscellaneous/rmse_results_obs_AI_all4land.csv")
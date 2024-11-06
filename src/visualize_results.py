import os
import pandas as pd
import matplotlib.pyplot as plt

csv_path = "save/output/"
img_save_path = "D:/2024/HTY/Result/deploy_visualization"
for station in ["Incheon", "Janghang", "Tongyeong"]:
    for month in [7, 8, 9]:
        df = pd.read_csv(csv_path + station + f"_{month}월.csv", index_col="timestamp")
        df.index = pd.to_datetime(df.index)
        df = df.drop(columns=["err_log"])

        residual_astro = df["tide_obs"] - df["tide_astro"]
        residual_ai = df["tide_obs"] - df["tide_AI"]

        for date in pd.date_range(start=df.index.min(), end=df.index.max(), freq="D"):
            start_time = date + pd.Timedelta(hours=1)
            end_time = date + pd.Timedelta(hours=24)
            daily_residual_astro = residual_astro[start_time:end_time]
            daily_residual_ai = residual_ai[start_time:end_time]

            plt.ioff()
            plt.figure(figsize=(10, 5))
            plt.plot(daily_residual_astro, label="Residual Astro")
            plt.plot(daily_residual_ai, label="Residual AI")
            plt.title(f'{station} on {date.strftime("%Y-%m-%d")}')
            plt.xlabel("Time")
            plt.ylabel("Residual")
            plt.legend()
            plt.grid(True)

            img_filename = os.path.join(
                img_save_path, f'{station}_{date.strftime("%Y%m%d")}.jpg'
            )
            plt.savefig(img_filename)
            plt.close()

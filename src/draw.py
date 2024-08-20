import matplotlib.pyplot as plt
import pandas as pd
import os
import sys
import numpy as np


def draw(date_str: str):
    date = pd.to_datetime(date_str, format="%Y%m%d%H")

    sites = [item.split('.')[0] for item in os.listdir(f"save/output/{date_str}")]
    for site in sites:
        data = pd.read_csv(f"save/output/{date_str}/{site}.csv", index_col="timestamp")
        data.index = pd.to_datetime(data.index)
        data.replace(-99., np.nan, inplace=True)

        # 총해수위로 그리기: 잔차개념으로 그릴려면 실측조위기 필요한데, 지금 하루씩
        # 귾어서 그리는 것에서는 구할 수 없음.

        x = data.index[::len(data)//10]  
        fig, ax = plt.subplots(figsize=(9, 6))
        ax.plot(data.index, data["tide_obs"], "-o", label="tide_obs", color="green", linewidth=2)
        ax.plot(data.index, data["tide_AI"], label="tide_AI", linewidth=5, alpha=1., color="blue")
        ax.plot(data.index, data["tide_astro"], label="tide_astro", linewidth=2, alpha=1., color="red")

        ax.set_xticks(x)
        ax.set_xticklabels(x.strftime("%Y-%m-%d %H")[::len(x)//10], rotation=25, fontsize=6)
        
        ax.set_xlabel("Date", fontsize=10)
        ax.set_ylabel("Tide Level", fontsize=10)

        ax.set_title(f"{site}", fontsize=12)
        # draw with the date

        ax.legend()
        plt.tight_layout()
        plt.savefig(f"save/output/{date_str}/{site}.png")
        plt.close()

        # performance : 하루씩 끊어서 뽑는 것에서는 구할 수 없음.


if __name__ == "__main__":
    if len(sys.argv) == 2:
        one_day = sys.argv[1]
        try:
            one_day = one_day[:10]
        except:
            print("시간이 yyyymmddHH 형식이 아닌 것 같습니다")
            exit()
    else:
        print("ERROR: 하나의 인자가 필요합니다")
        exit()
    
    if one_day not in os.listdir("save/output"):
        print("해당 날짜의 데이터가 없습니다.")
        exit()

    draw(one_day)
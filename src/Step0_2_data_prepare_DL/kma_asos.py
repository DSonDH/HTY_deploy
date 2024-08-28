import sys
import sqlalchemy
import warnings
import requests
import pandas as pd

# from utils import logger
from datetime import datetime, timedelta
from omegaconf import OmegaConf

warnings.simplefilter(action="ignore", category=FutureWarning)  # FutureWarning 제거


def generate_csv_kma_asos_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    """
    TODO: 240828: 조사원과는 달리, 여러날짜 한번에 세팅해서 불러오도록 함.
    이거 잘 안되면 이것도 날짜별로 불러오고 합치도록 해야함.

    기상청 ASOS API조회
    기상청 API 허브는 1시간 간격으로 조회됨
    하루에 2000회 조회가능함(제한적임)
    ASOS 목록은 지도에서 조회가능
    (https://data.kma.go.kr/data/grnd/selectAsosRltmList.do?pgmNo=36)
    강화(201), 인천(112), 부안(243), 정읍(245), 거제(294), 통영(162)
    """
    rain_codes = []
    for station in cfg.data_resources.keys():
        rain_codes.extend(cfg.data_resources[station]["kma_asos"])
    rain_codes = list(set(rain_codes))  # 중복제거

    start_date = cfg.dates_lagging[-1][:-2] + "0100"
    # end_date = cfg.dates_lagging[0][:-2] + "0000"
    end_date = cfg.dates_pred[0][:-2] + "0000"
    service_key = cfg.service_keys["kma"][0]


    여기부터 고치면 됨!!1
    ㄹ
    ㄴㅁㅇ
    ㄻㄴ
    ㅇㄹ
    ㅁㄴ

    for rain_code in rain_codes:
        url = f"https://apihub.kma.go.kr/api/typ01/url/kma_sfctm3.php?tm1={start_date}&tm2={end_date}&stn={rain_code}&disp=0&help=0&authKey={service_key}"
        try:
            response = requests.get(url, timeout=60)
            text_ = response.text
            text = text_.split("\n")[4:-2]
            if len(text) == 0:
                raise ValueError, "No data"
            
            df = pd.DataFrame(text)[0].str.split(expand=True)
            df.columns = text_.split("\n")[2].split()[1:]
            df = df.iloc[:, cfg.kma_asos_columns]
            # 누적강수량으로 계산하자.. 시간당 강수량이 겨울은 3개월마다 한번씩 업데이트라니까..
            df["RN"] = df["RN"].astype("float").replace(-9, 0)
            df["new_RN"] = 0
            for i in range(1, len(df)):
                if df.loc[i, ["RN"]].values[0] - df.loc[i - 1, ["RN"]].values[0] >= 0:
                    df.loc[i, ["new_RN"]] = (
                        df.loc[i, ["RN"]].values[0] - df.loc[i - 1, ["RN"]].values[0]
                    )
                else:
                    if i != 1:
                        print(f"누적 강수량 결측 발생:{start_date} {i}")
                        # logger(date_start,f"{start_date} {i} 누적 강수량 결측 발생")
            df.drop(columns="RN", inplace=True)
            df.rename(columns={"new_RN": "RN"}, inplace=True)
        except:
            print(f"kma_asos.py_{rain_code} {date_start} api 호출 에러")
            # logger(date_start,f"kma_asos.py_{rain_code} {date_start} api 호출 에러")
            df = pd.DataFrame(
                {
                    "YYMMDDHHMI": [
                        datetime.strptime(start_date, "%Y%m%d%H%M"),
                        datetime.strptime(end_date, "%Y%m%d%H%M"),
                    ]
                }
            )
            df.set_index("YYMMDDHHMI", inplace=True)
            df = df.resample(rule="H").last()
            df["STN"] = rain_code
            df["RN"] = -99
            df = df.reset_index().rename(columns={"index": "YYMMDDHHMI"})
        df["source"] = "4"
        df.rename(columns={"STN": "site"}, inplace=True)
        df["YYMMDDHHMI"] = pd.to_datetime(df["YYMMDDHHMI"])
        df.rename(columns={"YYMMDDHHMI": "timestamp"}, inplace=True)
        if rain_code == "112" or rain_code == "245" or rain_code == "162":
            df.rename(columns={"RN": "rain2"}, inplace=True)
            df = df[["timestamp", "source", "site", "rain2"]]
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.set_index("timestamp")
            df = df.resample(rule="H").last()
            df["rain2"] = df["rain2"].astype("float")
            df["rain2"] = df["rain2"].interpolate()
            df = df.reset_index().rename(columns={"index": "timestamp"})
        else:
            df.rename(columns={"RN": "rain1"}, inplace=True)
            df = df[["timestamp", "source", "site", "rain1"]]
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.set_index("timestamp")
            df = df.resample(rule="H").last()
            df["rain1"] = df["rain1"].astype("float")
            df["rain1"] = df["rain1"].interpolate()
            df = df.reset_index().rename(columns={"index": "timestamp"})
        df.sort_values("timestamp", inplace=True)
        df = df.set_index("timestamp")
        df = df.resample(rule="H").last()
        df.rename(columns={"rain1": "asos_rain1"}, inplace=True)
        df.rename(columns={"rain2": "asos_rain2"}, inplace=True)
        df = df.reset_index().rename(columns={"index": "timestamp"})
        df["source"] = "kma_asos"
        df["site"] = rain_code

        if df.isnull().values.any():
            print(f"kma_asos.py_{rain_code}_{date_start} 일부 결측")
            # logger(date_start,f"kma_asos.py_{rain_code}_{date_start} 일부 결측")
            df = df.fillna(-99)
        input_df = pd.DataFrame()
        input_df["timestamp"] = df["timestamp"]
        input_df["source"] = df["source"]
        input_df["obs_post_id"] = rain_code
        if rain_code == "112" or rain_code == "245" or rain_code == "162":
            input_df["item_code"] = "asos_rain2"
            input_df["value"] = df["asos_rain2"]
        else:
            input_df["item_code"] = "asos_rain1"
            input_df["value"] = df["asos_rain1"]
        # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
        
        # TODO: drop 현재시간 보다 미래의 데이터
        
        upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
        # print(input_df)


if __name__ == "__main__":
    ...

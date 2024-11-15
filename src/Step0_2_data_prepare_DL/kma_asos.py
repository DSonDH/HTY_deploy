import sqlalchemy
import warnings
import requests
import pandas as pd
import numpy as np

# from utils import logger
from datetime import datetime, timedelta
from omegaconf import OmegaConf
from utils import upsert_dataframe_to_db

warnings.simplefilter(action="ignore", category=FutureWarning)  # FutureWarning 제거


def generate_csv_kma_asos_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    """
    240828: 조사원과 달리, 여러날짜 한번에 세팅해서 불러옴

    기상청 ASOS API조회
    기상청 API 허브는 1시간 간격으로 조회됨
    하루에 2000회 조회가능함(제한적임)
    ASOS 목록은 지도에서 조회가능
    (https://data.kma.go.kr/data/grnd/selectAsosRltmList.do?pgmNo=36)
    강화(201), 인천(112), 부안(243), 정읍(245), 거제(294), 통영(162)
    """
    err_log = []
    rain_codes = []
    for station in cfg.data_resources.keys():
        if station in cfg.stations:
            rain_codes.extend(cfg.data_resources[station]["kma_asos_rain"])
    rain_codes = list(set(rain_codes))  # 중복제거

    start_date = cfg.dates_lagging[-1]  # 왜 1시간부터 불렀지?
    end_date = cfg.str_date_ymdhm
    service_key = cfg.service_keys["kma"][0]

    indices_mustHave = pd.date_range(
        start=pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H%M"),
        end=pd.to_datetime(cfg.str_date_ymdh, format="%Y%m%d%H%M"),
        freq=cfg.granularity,
    )
    for rain_code in rain_codes:
        url = f"https://apihub.kma.go.kr/api/typ01/url/kma_sfctm3.php?tm1={start_date}&tm2={end_date}&stn={rain_code}&disp=0&help=0&authKey={service_key}"
        try:
            response = requests.get(url, timeout=60)
            text_ = response.text
            text = text_.split("\n")[4:-2]
            if len(text) == 0:
                raise ValueError

            df = pd.DataFrame(text)[0].str.split(expand=True)
            df.columns = text_.split("\n")[2].split()[1:]
            df = df.iloc[:, cfg.kma_asos_columns]
            # 누적강수량으로 계산하자.. 시간당 강수량이 겨울은 3개월마다 한번씩 업데이트라니까..
            df["RN"] = df["RN"].astype("float").replace(-9, 0)
            first_RN_value = df["RN"].values[0]
            # 가정 : 시간간격이 일정해야함. 그렇지 않으면 시간워프해서 계산하는것.
            df["RN"] = df["RN"].diff()
            df["RN"][0] = first_RN_value

            # 비가 음수값인건 말이 안되므로
            df["RN"] = df["RN"].apply(lambda x: 0 if x < -0 else x)

            df["YYMMDDHHMI"] = pd.to_datetime(df["YYMMDDHHMI"])
            df = df.set_index("YYMMDDHHMI")

            if df.isnull().values.any():
                print(f"kma_asos.py_{rain_code} 일부 결측")
                df = df.fillna(-np.inf)
        except:
            print(f"kma_asos.py_{rain_code} api 호출 에러")
            indices = pd.date_range(
                start=pd.to_datetime(start_date, format="%Y%m%d%H%M"),
                end=pd.to_datetime(end_date, format="%Y%m%d%H%M"),
                freq=cfg.granularity,
            )
            df = pd.DataFrame(index=indices)
            df.index.name = "YYMMDDHHMI"
            df["STN"] = rain_code
            df["RN"] = -np.inf

        df["RN"] = df["RN"].astype("float")
        df["RN"] = df["RN"].interpolate()
        df = df.resample(rule=cfg.granularity).last()

        # drop 현재시간 보다 미래의 데이터
        to_drop = df.index > pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")
        df = df.drop(df[to_drop].index)

        # 예외처리: 비어서 들어오는시간 0로 채우기
        for idx in indices_mustHave:
            if idx not in df.index:
                print("There was hidden missing time @ kma_asos.py rain")
                df.loc[idx] = 0
        df.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # buoy는 여러지점별로 1,2,3, 이렇게 이름 붙이지 않았는데 여기서는 붙이는
        # 이유가 없을 것 같음. asos, river도 마찬가지.
        # 나중에 자료 재조합할 때 timestamp, obs_post_id 기준으로 가져오므로 여기선 네이밍 무관한듯
        df.rename(columns={"RN": "value"}, inplace=True)
        df = df.reset_index().rename(columns={"YYMMDDHHMI": "timestamp"})
        df["source"] = "kma_asos_rain"
        df["item_code"] = "kma_asos_rain"
        df["obs_post_id"] = rain_code

        upsert_dataframe_to_db(df, cfg.input_table_name, dbConnection)

        # record nan ratio for debugging
        inf_ratio = (df["value"] == -np.inf).sum() / len(df)
        err_log.append(f"khoa_asos_{rain_code}_rain : {inf_ratio :.2f}")

    print("kma_asos.py done")
    return err_log


if __name__ == "__main__":
    ...

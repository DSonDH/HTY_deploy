import requests
import pandas as pd
import sqlalchemy
import numpy as np

from utils import upsert_dataframe_to_db
from datetime import datetime, timedelta
from omegaconf import OmegaConf


def generate_csv_kma_buoy_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    """
    TODO: 240828: 조사원과는 달리, 여러날짜 한번에 세팅해서 불러오도록 함.
    이거 잘 안되면 이것도 날짜별로 불러오고 합치도록 해야함.

    기상청 해양기상부이 API조회
    30분간격으로 조회
    하루에 2000회 조회가능함(제한적임)
    해양기상부이 목록은 지도에서 조회가능
    https://data.kma.go.kr/data/sea/selectBuoyRltmList.do?pgmNo=52
    덕적도(22101), 외연도(22108), 칠발도(22102), 거제도(22104), 거문도(22103)
    """
    err_log = []
    kma_buoys = []
    for station in cfg.data_resources.keys():
        if station in cfg.stations:
            kma_buoys.extend(cfg.data_resources[station]["kma_buoy"])
    kma_buoys = list(set(kma_buoys))  # 중복제거
    cfg.str_date_ymdhm
    start_date = pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H%M") - timedelta(
        days=1
    )  # 00시가 포함되기도 안되기도 해서 그냥 그 전날까지 뽑음

    # 이것도 궂이 시간, 분은 0000으로 때려야하는 이유가 있는지...
    # 그냥 내가 원하는 시,분을 지정하면 어떻게 바뀌는지 테스트 해봐야할듯

    start_date = start_date.strftime("%Y%m%d")
    end_date = cfg.dates_pred[0][:-2]
    service_key = cfg.service_keys["kma"][0]

    indices_mustHave = pd.date_range(
        start=pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H%M"),
        end=pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M"),
        freq=cfg.granularity,
    )
    for buoy_code in kma_buoys:
        url = f"https://apihub.kma.go.kr/api/typ01/url/kma_buoy2.php?tm1={start_date}0000&tm2={end_date}0000&stn={buoy_code}&help=0&authKey={service_key}"
        try:
            response = requests.get(url, timeout=60)
            content = response.text
            text = content.split("\n")
            text = [item for item in text if "#" not in item]
            text = [item.replace(" ", "").replace(",=", "").split(",") for item in text]
            df = pd.DataFrame(text)
            df.columns = cfg.kma_buoy_columns
            df_result = df.loc[:, ["시간", "풍속", "해면기압", "유의파고"]]
            df_result["시간"] = pd.to_datetime(df_result["시간"])
            df_result.rename(
                columns={
                    "시간": "timestamp",
                    "풍속": "ws",
                    "해면기압": "ap",
                    "유의파고": "wh",
                },
                inplace=True,
            )
            df_result = df_result.set_index("timestamp")
            df_result = df_result.astype("float")
            df_result.sort_index(inplace=True)
            for item in cfg.kma_buoy_features:
                df_result[item] = df_result[item].interpolate()
                df_result.rename(columns={item: f"kma_{item}"}, inplace=True)
            df_result = df_result.resample(rule=cfg.granularity).last()

            assert (
                df_result == -np.inf
            ).any().sum() == 0, (
                "원래 -np.inf가 있으므로 아래 코드에서 nan을 -np.inf로 채우면 안됨"
            )

            if df_result.isnull().values.any():
                print(f"kma_buoy.py_{buoy_code} 일부 결측")
                df_result = df_result.fillna(-np.inf)

        except:
            # except KeyError:라고 하면 어디서 KeyError가 발생했는지 알 수 없음
            # 다만, 경험에 의해서 dataframe에 원하는 키가 없으면 발생할 것임.
            print(f"KeyError @ khoa_buoyNtide.py {station} wave height api")
            start_date = pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H%M")
            indices = pd.date_range(
                # hour는 없어야함
                start=pd.to_datetime(start_date, format="%Y%m%d%H%M"),
                end=pd.to_datetime(end_date, format="%Y%m%d%H%M"),
                freq=cfg.granularity,
            )
            df_result = pd.DataFrame(index=indices)

            for item in cfg.kma_buoy_features:
                df_result[f"kma_{item}"] = -np.inf

        # 예외처리: 비어서 들어오는시간 -np.inf로 채우기
        for idx in indices_mustHave:
            if idx not in df_result.index:
                print("There was hidden missing time @ kma_buoy.py")
                df_result.loc[idx] = -np.inf

        df_result.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # 일괄 정리 후 db로 전송
        for item in cfg.kma_buoy_features:
            df_tmp = pd.DataFrame()
            df_tmp["timestamp"] = df_result.index
            df_tmp["source"] = "kma_buoy_" + item
            df_tmp["obs_post_id"] = buoy_code
            df_tmp["item_code"] = f"kma_{item}"
            df_tmp["value"] = df_result[f"kma_{item}"].values

            upsert_dataframe_to_db(df_tmp, cfg.input_table_name, dbConnection)
            
            # record nan ratio for debugging
            inf_ratio = (df_tmp['value'] == -np.inf).sum() / len(df_tmp)
            err_log.append(f"kma_buoy_{buoy_code}_{item} : {inf_ratio :.2f}")
    
    print("kma_buoy.py done")
    return err_log


if __name__ == "__main__":
    ...

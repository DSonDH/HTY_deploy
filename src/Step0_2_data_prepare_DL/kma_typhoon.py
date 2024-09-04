import datetime
import requests
import sqlalchemy
import numpy as np
import pandas as pd

from functools import reduce
from omegaconf import OmegaConf
from utils import upsert_dataframe_to_db


def dist(val1_1, val1_2, val2_1, val2_2):
    return np.sqrt((val1_1 - val1_2) ** 2 + (val2_1 - val2_2) ** 2)


def _val(val1_1, val1_2, val2_1, val2_2):
    return 1 + np.exp(-dist(val1_1, val1_2, val2_1, val2_2) / 20)


def error_handling(cfg, start_date, end_date, station, dbConnection):
    print(f"태풍정보: {station} 오류 발생으로 인한 더미데이터 삽입")
    indices = pd.date_range(
        start=pd.to_datetime(start_date, format="%Y%m%d%H%M"),
        end=pd.to_datetime(end_date, format="%Y%m%d%H%M"),
        freq="H",
    )
    df_out = pd.DataFrame(index=indices)
    for t in [0, 12, 24]:
        for ft in ["ap", "ws"]:
            df_out[f"typhn_{ft}_{t}"] = 0

            df_out_tmp = df_out[f"typhn_{ft}_{t}"]
            df_out_tmp = df_out_tmp.reset_index()
            df_out_tmp.rename(columns={f"index": "timestamp"}, inplace=True)
            df_out_tmp.rename(columns={f"typhn_{ft}_{t}": "value"}, inplace=True)
            df_out_tmp["obs_post_id"] = cfg.data_resources[station]["tide_station"]
            df_out_tmp["source"] = f"typhn_{ft}_{t}"
            df_out_tmp["item_code"] = f"typhn_{ft}_{t}"
            upsert_dataframe_to_db(df_out_tmp, cfg.input_table_name, dbConnection)


def generate_kma_typhoon_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    """
    과거태풍 정보:
    https://www.weather.go.kr/w/typhoon/typ-history.do

    0시, 6시, 12시, 18시에 최신 태풍정보가 올라오긴 하지만, 
    오후 5시임에도 12시 자료가 api에 올라오지 않았음. 오래 기다려야하는듯.
    그말은 현업화 할 때 실시간 관측자료보다는 태풍예보치에 더 의존하게 된다는 뜻.
    """
    year = cfg.str_date_ymdh[:4]
    start_date = cfg.dates_lagging[-1] + "00"  # 왜 1시간부터 불렀지?
    end_date = cfg.str_date_ymdh + "00"
    service_key = cfg.service_keys["kma"][0]
    url = f"https://apihub.kma.go.kr/api/typ01/url/typ_lst.php?YY={year}&disp=0&help=0&authKey={service_key}"

    indices_mustHave = pd.date_range(
        start=pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H"),
        end=pd.to_datetime(cfg.str_date_ymdh, format="%Y%m%d%H"),
        freq="H",
    )
    content = requests.get(url, timeout=60)
    if content.status_code == 200:
        text = content.text.split("\n")[2:-2]
        if len(text) == 0:
            error_handling(cfg, start_date, end_date, station, dbConnection)
            return
    else:
        error_handling(cfg, start_date, end_date, station, dbConnection)
        return

    assert len(text) > 0, "Assertion Error: No typhoon data!!"

    # 모든 항에 일괄 적용할 태풍정보 취합
    try:
        df_dummy = pd.DataFrame(text)[0].str.split(expand=True)
        typhn_lst = df_dummy[1].values.tolist()

        df = pd.DataFrame()
        typhoon_start_end = []
        for wind_num in typhn_lst:
            # url = f'https://apihub.kma.go.kr/api/typ01/url/typ_now.php?tm={year}&mode=1&disp=1&help=2&authKey={service_key}'
            url = f"https://apihub.kma.go.kr/api/typ01/url/typ_data.php?YY={year}&typ={wind_num}&seq=&mode=3&disp=0&help=0&authKey={service_key}"
            response = requests.get(url, timeout=60)
            content = response.text
            text = content.split("\n")[2:-2]
            df_tmp = pd.DataFrame(text)[0].str.split(expand=True)
            df_tmp = df_tmp[cfg.typhoon_col_typ_data]
            df_tmp.columns = [
                "ft",
                "seq",
                "tmd",
                "timestamp",
                "lat",
                "lon",
                "ps",
                "ws",
            ]
            df_tmp["ft"] = df_tmp["ft"].astype("int")
            df_tmp["seq"] = df_tmp["seq"].astype("int")
            df_tmp["tmd"] = df_tmp["tmd"].astype("int")
            df_tmp["timestamp"] = pd.to_datetime(df_tmp["timestamp"])
            df_tmp["lat"] = df_tmp["lat"].astype("float")
            df_tmp["lon"] = df_tmp["lon"].astype("float")
            df_tmp["ps"] = df_tmp["ps"].astype("float")
            df_tmp["ws"] = df_tmp["ws"].astype("float")

            df_tmp.sort_values("timestamp", inplace=True)
            df = pd.concat([df, df_tmp], axis=0, ignore_index=True)

            # 각 태풍 별 시작과 끝 시간 저장
            # ft: 분석 / 예측, seq: 태풍시퀀스번호, tmd: 예측시간 - 분석시간

            tmp = df_tmp[df_tmp["ft"] == 0]["timestamp"]
            typhoon_start_end.append([tmp.min(), tmp.max()])
            # 12시간예즉, 24시간예측 둘 다 가지고 있을 보장은 없음

        df.sort_values("timestamp", inplace=True)
        df.rename(columns={"ps": "typhn_ap"}, inplace=True)
        df.rename(columns={"ws": "typhn_ws"}, inplace=True)
        df.rename(columns={"ft": "typhn_ft"}, inplace=True)
        df.rename(columns={"seq": "typhn_seq"}, inplace=True)
        df.rename(columns={"tmd": "typhn_tmd"}, inplace=True)
        df.rename(columns={"lat": "typhn_lat"}, inplace=True)
        df.rename(columns={"lon": "typhn_lon"}, inplace=True)

        kma_typhn_0 = df[(df["typhn_ft"] == 0) & (df["typhn_tmd"] == 0)]
        kma_typhn_1 = df[(df["typhn_ft"] == 1) & (df["typhn_tmd"] == 12)]
        kma_typhn_2 = df[(df["typhn_ft"] == 1) & (df["typhn_tmd"] == 24)]

        for t, df_tmp in zip([0, 12, 24], [kma_typhn_0, kma_typhn_1, kma_typhn_2]):
            df_tmp.drop_duplicates(["timestamp"], inplace=True, keep="first")
            df_tmp["timestamp"] -= datetime.timedelta(hours=t)
            df_tmp.rename(
                columns={
                    "typhn_lat": f"typhn_lat_{t}",
                    "typhn_lon": f"typhn_lon_{t}",
                    "typhn_ap": f"typhn_ap_{t}",
                    "typhn_ws": f"typhn_ws_{t}",
                },
                inplace=True,
            )

        # merge 0, 12, 24 informations (key: timestamp)
        kma_typhn = reduce(
            lambda left, right: pd.merge(left, right, on="timestamp"),
            [kma_typhn_0, kma_typhn_1, kma_typhn_2],
        )
        kma_typhn = kma_typhn[cfg.typhoon_columns]
        kma_typhn = kma_typhn.set_index("timestamp")
        kma_typhn = kma_typhn.resample(rule="H").last()
    except:
        error_handling(cfg, start_date, end_date, station, dbConnection)
        return

    # 취합된 태풍정보에서 각 항별 맞춤 수정
    for station in cfg.stations:
        df = kma_typhn.copy(deep=True)
        for t in [0, 12, 24]:
            df[f"typhn_ap_{t}"] = (1050 - df[f"typhn_ap_{t}"]) * (
                _val(
                    df[f"typhn_lat_{t}"],
                    cfg.lat_lon[station][0],
                    df[f"typhn_lon_{t}"],
                    cfg.lat_lon[station][1],
                )
            )
            df[f"typhn_ws_{t}"] = df[f"typhn_ws_{t}"] * (
                _val(
                    df[f"typhn_lat_{t}"],
                    cfg.lat_lon[station][0],
                    df[f"typhn_lon_{t}"],
                    cfg.lat_lon[station][1],
                )
            )

        # 태풍별로 보간
        for start, end in typhoon_start_end:
            idx_start = df.index.get_loc(start)
            idx_end = df.index.get_loc(end)
            df.iloc[idx_start : idx_end + 1].interpolate(inplace=True)

        df = df[
            [
                "typhn_ap_0",
                "typhn_ap_12",
                "typhn_ap_24",
                "typhn_ws_0",
                "typhn_ws_12",
                "typhn_ws_24",
            ]
        ]

        indices = pd.date_range(
            start=pd.to_datetime(start_date, format="%Y%m%d%H%M"),
            end=pd.to_datetime(end_date, format="%Y%m%d%H%M"),
            freq="H",
        )
        df_out = pd.DataFrame(index=indices)

        # 예외처리: 비어서 들어오는시간 0으로 채우기
        for idx in indices_mustHave:
            if idx not in df_out.index:
                print("There was hidden missing time @ kma_typhoon.py TYPHOON")
                df_out.loc[idx] = 0
        df_out.sort_index(inplace=True)  # 추가했으니 다시 정렬

        # 구한 정보들을 저장해야하는 시간대에 맞게 수정
        intersect = df_out.index.intersection(df.index)
        df_out.loc[intersect, df.columns] = df.loc[intersect]
        df_out.fillna(0, inplace=True)

        for t in [0, 12, 24]:
            for ft in ["ap", "ws"]:
                df_out_tmp = df_out[f"typhn_{ft}_{t}"]
                df_out_tmp = df_out_tmp.reset_index()
                df_out_tmp.rename(columns={f"index": "timestamp"}, inplace=True)
                df_out_tmp.rename(columns={f"typhn_{ft}_{t}": "value"}, inplace=True)
                df_out_tmp["obs_post_id"] = cfg.data_resources[station]["tide_station"]
                df_out_tmp["source"] = f"typhn_{ft}_{t}"
                df_out_tmp["item_code"] = f"typhn_{ft}_{t}"
                upsert_dataframe_to_db(df_out_tmp, cfg.input_table_name, dbConnection)
        # end one station
    print("khoa_typhoon.py done")


if __name__ == "__main__":
    ...

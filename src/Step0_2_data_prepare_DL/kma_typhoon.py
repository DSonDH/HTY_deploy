import sys
import datetime
import requests
import sqlalchemy
import numpy as np
import pandas as pd

from functools import reduce
from omegaconf import OmegaConf


def dist(val1_1, val1_2, val2_1, val2_2):
    return np.sqrt((val1_1 - val1_2) ** 2 + (val2_1 - val2_2) ** 2)


def _val(val1_1, val1_2, val2_1, val2_2):
    return 1 + np.exp(-dist(val1_1, val1_2, val2_1, val2_2) / 20)


def generate_kma_typhoon_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
):
    year = cfg.str_date_ymdh[:4]
    service_key = cfg.service_keys["kma"][0]
    url = f"https://apihub.kma.go.kr/api/typ01/url/typ_lst.php?YY={year}&disp=0&help=0&authKey={service_key}"

    for station in cfg.stations:
        try:
            content = requests.get(url, timeout=60)
            text = content.text.split("\n")[2:-2]

            if len(text) == 0:
                print(f"kma_typhn.py 태풍 정보 없음")
                # logger(date,f"kma_typhn.py_{year}년도 태풍 정보 없음")
                # FIXME:

            df_dummy = pd.DataFrame(text)[0].str.split(expand=True)
            typhn_lst = df_dummy[1].values.tolist()
            df = pd.DataFrame()
            period = []
            period_index = []
            for idx, wind_num in enumerate(typhn_lst):
                # url = f'https://apihub.kma.go.kr/api/typ01/url/typ_now.php?tm={year}&mode=1&disp=1&help=2&authKey={service_key}'
                url = f"https://apihub.kma.go.kr/api/typ01/url/typ_data.php?YY={year}&typ={wind_num}&seq=&mode=3&disp=0&help=0&authKey={service_key}"
                response = requests.get(url, timeout=60)
                content = response.text
                text = content.split("\n")[2:-2]
                df_tmp = pd.DataFrame(text)[0].str.split(expand=True)
                df_tmp = df_tmp[cfg.typhoon_col_typ_data]
                # FIXME: api호출시 에러나면 여기서 out of index 발생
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
                for idx in range(len(df) - 2):  #
                    # ft: 분석 / 예측, seq: 태풍번호, tmd: 예측시간 - 분석시간
                    if (
                        df.loc[idx, "seq"] == df.loc[idx + 2, "seq"]
                        and df.loc[idx, "ft"] == 0
                    ):
                        temp = df.loc[idx, "timestamp"]
                # FIXME: period_index가 어떻게 쓰이는지 보고 period를 어떻게 수집하는게 맞는건지
                고민해보기
                !!!
                !!
                !
                
                period.append([df.loc[0, "timestamp"], temp])

            df["source"] = "typhn"
            df.sort_values("timestamp", inplace=True)
            df.rename(columns={"ps": "typhn_ap"}, inplace=True)
            df.rename(columns={"ws": "typhn_ws"}, inplace=True)
            df.rename(columns={"ft": "typhn_ft"}, inplace=True)
            df.rename(columns={"seq": "typhn_seq"}, inplace=True)
            df.rename(columns={"tmd": "typhn_tmd"}, inplace=True)
            df.rename(columns={"lat": "typhn_lat"}, inplace=True)
            df.rename(columns={"lon": "typhn_lon"}, inplace=True)

            for station in cfg.stations:
                kma_typhn_0 = df[(df["typhn_ft"] == 0) & (df["typhn_tmd"] == 0)]
                kma_typhn_1 = df[(df["typhn_ft"] == 1) & (df["typhn_tmd"] == 12)]
                kma_typhn_2 = df[(df["typhn_ft"] == 1) & (df["typhn_tmd"] == 24)]

                kma_typhn_0.sort_values("timestamp", inplace=True)
                kma_typhn_0.drop_duplicates(["timestamp"], inplace=True, keep="first")
                kma_typhn_0.columns = cfg.typhoon_columns
                kma_typhn_0["timestamp"] = kma_typhn_0["timestamp"]

                kma_typhn_1.sort_values("timestamp", inplace=True)
                kma_typhn_1.drop_duplicates(["timestamp"], inplace=True, keep="first")
                kma_typhn_1.columns = cfg.typhoon_columns
                kma_typhn_1["timestamp"] = kma_typhn_1[
                    "timestamp"
                ] - datetime.timedelta(hours=12)

                kma_typhn_2.sort_values("timestamp", inplace=True)
                kma_typhn_2.drop_duplicates(["timestamp"], inplace=True, keep="first")
                kma_typhn_2.columns = cfg.typhoon_columns
                kma_typhn_2["timestamp"] = kma_typhn_2[
                    "timestamp"
                ] - datetime.timedelta(hours=24)

                kma_typhn = reduce(
                    lambda left, right: pd.merge(left, right, on="timestamp"),
                    [kma_typhn_0, kma_typhn_1, kma_typhn_2],
                )
                kma_typhn.rename(
                    columns={
                        "typhoon_lat_x": "typhoon_lat_0",
                        "typhoon_lon_x": "typhoon_lon_0",
                        "typhoon_ap_x": "typoohn_ap_0",
                        "typhoon_ws_x": "typoohn_ws_0",
                        "typhoon_lat_y": "typhnoo_lat_12",
                        "typhoon_lon_y": "typhnoo_lon_12",
                        "typhoon_ap_y": "typhoon_ap_12",
                        "typhoon_ws_y": "typhoon_ws_12",
                        "typhoon_lat": "typhnoo_lat_24",
                        "typhoon_lon": "typhnoo_lon_24",
                        "typhoon_ap": "typhoon_ap_24",
                        "typhoon_ws": "typhoon_ws_24",
                    },
                    inplace=True,
                )
                kma_typhn = kma_typhn[
                    [
                        "timestamp",
                        "typhn_lat_0",
                        "typhn_lon_0",
                        "typhn_ap_0",
                        "typhn_ws_0",
                        "typhn_lat_12",
                        "typhn_lon_12",
                        "typhn_ap_12",
                        "typhn_ws_12",
                        "typhn_lat_24",
                        "typhn_lon_24",
                        "typhn_ap_24",
                        "typhn_ws_24",
                        "source",
                    ]
                ]
                kma_typhn.sort_values("timestamp", inplace=True)
                kma_typhn = kma_typhn.set_index("timestamp")
                kma_typhn = kma_typhn.resample(rule="H").last()

                for t in [0, 12, 24]:
                    kma_typhn[f"typhn_ap_{t}"] = (1050 - kma_typhn[f"typhn_ap_{t}"]) * (
                        _val(
                            kma_typhn[f"typhn_lat_{t}"],
                            cfg.lat_lon[station][0],
                            kma_typhn[f"typhn_lon_{t}"],
                            cfg.lat_lon[station][1],
                        )
                    )
                    kma_typhn[f"typhn_ws_{t}"] = kma_typhn[f"typhn_ws_{t}"] * (
                        _val(
                            kma_typhn[f"typhn_lat_{t}"],
                            cfg.lat_lon[station][0],
                            kma_typhn[f"typhn_lon_{t}"],
                            cfg.lat_lon[station][1],
                        )
                    )

                kma_typhn = kma_typhn.reset_index().rename(
                    columns={"index": "timestamp"}
                )

                for start, end in period:
                    period_index.append(
                        [
                            kma_typhn[kma_typhn["timestamp"] == start].index.values[0],
                            kma_typhn[kma_typhn["timestamp"] == end].index.values[0],
                        ]
                    )
                for start, end in period_index:
                    kma_typhn.loc[start : end + 1] = kma_typhn.loc[
                        start : end + 1
                    ].interpolate()

                if (
                    str(kma_typhn.iloc[0].values.tolist()[0])
                    != f"{year}-01-01 00:00:00"
                ):
                    temp_df = pd.DataFrame({"timestamp": [f"{year}-01-01 00:00:00"]})
                    temp_df["timestamp"] = pd.to_datetime(temp_df["timestamp"])
                    kma_typhn = pd.concat(
                        [kma_typhn, temp_df], axis=0, ignore_index=True
                    )
                if (
                    str(kma_typhn.iloc[-1].values.tolist()[0])
                    != f"{year}-12-31 23:00:00"
                ):
                    temp_df = pd.DataFrame({"timestamp": [f"{year}-12-31 23:00:00"]})
                    temp_df["timestamp"] = pd.to_datetime(temp_df["timestamp"])
                    kma_typhn = pd.concat(
                        [kma_typhn, temp_df], axis=0, ignore_index=True
                    )
                temp_df = pd.DataFrame(
                    {"timestamp": [f"{str(int(year)+1)}-01-01 00:00:00"]}
                )
                temp_df["timestamp"] = pd.to_datetime(temp_df["timestamp"])
                kma_typhn = pd.concat([kma_typhn, temp_df], axis=0, ignore_index=True)

                kma_typhn.sort_values("timestamp", inplace=True)
                kma_typhn = kma_typhn.set_index("timestamp")
                kma_typhn = kma_typhn.resample(rule="H").last()

                kma_typhn["source"] = "kma_typhn"
                kma_typhn["site"] = station
                kma_typhn = kma_typhn.reset_index().rename(
                    columns={"index": "timestamp"}
                )
                kma_typhn = kma_typhn[
                    [
                        "timestamp",
                        "typhn_ap_0",
                        "typhn_ap_1",
                        "typhn_ap_2",
                        "typhn_ws_0",
                        "typhn_ws_1",
                        "typhn_ws_2",
                        "source",
                        "site",
                    ]
                ]
                kma_typhn.rename(
                    columns={
                        "typhn_ap_1": "typhn_ap_12",
                        "typhn_ap_2": "typhn_ap_24",
                        "typhn_ws_1": "typhn_ws_12",
                        "typhn_ws_2": "typhn_ws_24",
                    },
                    inplace=True,
                )

                kma_typhn["timestamp"] = kma_typhn["timestamp"].astype("str")
                kma_typhn["timestamp"] = kma_typhn["timestamp"].str.replace("-", "")

                target = pd.DataFrame()
                target_index = kma_typhn["timestamp"].str.startswith(date)
                target_index = target_index.shift(1).fillna(False)
                target = kma_typhn[target_index]
                target = target.fillna(0)

        except Exception:
            print("태풍정보: 오류 발생으로 인한 더미데이터 삽입")

            for t in [0, 12, 24]:
                df = pd.DataFrame()
                df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
                df["item_code"] = f"typhn_ap_{t}"
                df["obs_post_id"] = station
                df["value"] = 0
                df["source"] = f"kma_typhn_ap_{t}"
                upsert_dataframe_to_db(df, cfg.input_table_name, dbConnection)

                df = pd.DataFrame()
                df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
                df["item_code"] = f"typhn_ws_{t}"
                df["obs_post_id"] = station
                df["value"] = 0
                df["source"] = f"kma_typhn_ws_{t}"
                upsert_dataframe_to_db(df, cfg.input_table_name, dbConnection)

        df = pd.DataFrame()
        df["timestamp"] = target["timestamp"]
        df["source"] = target["source"] + "_ap_0"
        df["obs_post_id"] = cfg.data_resources[station]["tide_station"]

        for t in [0, 12, 24]:
            for ft in ["ap", "ws"]:
                df["item_code"] = f"typhn_{ft}_{t}"
                df["value"] = target[f"typhn_{ft}_{t}"]
                # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
                upsert_dataframe_to_db(df, cfg.input_table_name, dbConnection)

    print()


if __name__ == "__main__":
    ...

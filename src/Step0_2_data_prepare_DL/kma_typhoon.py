import requests
import pandas as pd
import datetime
import sys

from functools import reduce
import numpy as np
import psycopg2
from sqlalchemy import create_engine, text, REAL

pd.set_option("mode.chained_assignment", None)
import warnings

warnings.simplefilter(action="ignore", category=FutureWarning)  # FutureWarning 제거

# from utils import logger
# import logger


def generate_kma_typhoon_DL(date: str):

    user = "cmk"
    password = "ust21"
    host_product = "localhost"
    dbname = "tWH"
    port = "5432"
    table_name = "twh_input"

    new_connection = "dbname={dbname} user={user} host={host} password={password} port={port}".format(
        dbname=dbname, user=user, host=host_product, password=password, port=port
    )
    try:
        conn = psycopg2.connect(new_connection)
    except:
        print(f"kma_typhoon.py_{date} db connection failed")
        # logger(date,f"kma_typhoon.py_{date} db connection failed")
        exit()
    cur = conn.cursor()
    alchemyEngine = create_engine(
        "postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}".format(
            dbname=dbname,
            user=user,
            host=host_product,
            password=password,
            port=port,
            table_nm=table_name,
        )
    )
    dbConnection = alchemyEngine.connect()

    try:
        service_key = "JXrtTyHMTAC67U8hzGwASA"  #    JXrtTyHMTAC67U8hzGwASA,  TrZt_XjXSwi2bf141wsICw
        year = date[0:4]

        url = f"https://apihub.kma.go.kr/api/typ01/url/typ_lst.php?YY={year}&disp=0&help=0&authKey={service_key}"

        content = requests.get(url, timeout=60)
        text = content.text.split("\n")[2:-2]
        if len(text) == 0:
            print(f"kma_typhoon.py_{year}년도 태풍 정보 없음")
            # logger(date,f"kma_typhoon.py_{year}년도 태풍 정보 없음")
            st = ["incheon", "janghang", "tongyeong"]
            for station in st:
                df_temp = pd.DataFrame()
                start_date = date
                end_date = datetime.datetime.strptime(
                    date, "%Y%m%d"
                ) + datetime.timedelta(days=1)
                end_date = datetime.datetime.strftime(end_date, "%Y%m%d")
                df_temp = pd.concat(
                    [
                        df_temp,
                        pd.DataFrame(
                            {
                                "timestamp": [
                                    datetime.datetime.strptime(
                                        start_date + "010000", "%Y%m%d%H%M%S"
                                    )
                                ]
                            }
                        ),
                    ],
                    axis=0,
                    ignore_index=True,
                )
                df_temp = pd.concat(
                    [
                        df_temp,
                        pd.DataFrame(
                            {
                                "timestamp": [
                                    datetime.datetime.strptime(
                                        end_date + "000000", "%Y%m%d%H%M%S"
                                    )
                                ]
                            }
                        ),
                    ],
                    axis=0,
                    ignore_index=True,
                )
                df_temp.sort_values("timestamp", inplace=True)
                df_temp = df_temp.set_index("timestamp")
                df_temp = df_temp.resample(rule="H").last()
                df_temp["source"] = "kma_typhoon"
                df_temp["site"] = station
                df_temp["typhoon_ap_0"] = 0
                df_temp["typhoon_ap_12"] = 0
                df_temp["typhoon_ap_24"] = 0
                df_temp["typhoon_ws_0"] = 0
                df_temp["typhoon_ws_12"] = 0
                df_temp["typhoon_ws_24"] = 0
                df_temp = df_temp.reset_index().rename(columns={"index": "timestamp"})

                input_df = pd.DataFrame()
                input_df["timestamp"] = df_temp["timestamp"]
                if station == "incheon":
                    input_df["obs_post_id"] = "DT_0001"
                elif station == "janghang":
                    input_df["obs_post_id"] = "DT_0024"
                elif station == "tongyeong":
                    input_df["obs_post_id"] = "DT_0014"

                input_df["item_code"] = "typhoon_ap_0"
                input_df["value"] = df_temp["typhoon_ap_0"]
                input_df["source"] = df_temp["source"] + "_ap_0"
                # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
                upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
                # print(input_df)
                input_df["item_code"] = "typhoon_ap_12"
                input_df["value"] = df_temp["typhoon_ap_12"]
                input_df["source"] = df_temp["source"] + "_ap_12"
                # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
                upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
                # print(input_df)
                input_df["item_code"] = "typhoon_ap_24"
                input_df["value"] = df_temp["typhoon_ap_24"]
                input_df["source"] = df_temp["source"] + "_ap_24"
                # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
                upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
                # print(input_df)
                input_df["item_code"] = "typhoon_ws_0"
                input_df["value"] = df_temp["typhoon_ws_0"]
                input_df["source"] = df_temp["source"] + "_ws_0"
                # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
                upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
                # print(input_df)
                input_df["item_code"] = "typhoon_ws_12"
                input_df["value"] = df_temp["typhoon_ws_12"]
                input_df["source"] = df_temp["source"] + "_ws_12"
                # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
                upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
                # print(input_df)
                input_df["item_code"] = "typhoon_ws_24"
                input_df["value"] = df_temp["typhoon_ws_24"]
                input_df["source"] = df_temp["source"] + "_ws_24"
                # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
                upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
                # print(input_df)
            exit()

        df = pd.DataFrame(text)[0].str.split(expand=True)
        typhoon_lst = df[1].values.tolist()
        # print(typhoon_lst)

        # url = 'http://apis.data.go.kr/1360000/TyphoonInfoService/getTyphoonInfo'
        # params ={'serviceKey' : 'K6Oy9S7B%2FiG7nuBzA4vu%2F4RMUHd2mfO86KV1rwRHP25s4VQtNlVsBk8pMY%2Bu1ypU%2BfrpMF4dlYa0cGwPROS6Gw%3D%3D', 'pageNo' : '1', 'numOfRows' : '10', 'dataType' : 'XML', 'fromTmFc' : '20120928', 'toTmFc' : '20120928' }

        tot = pd.DataFrame()
        period = []
        period_index = []
        for i in range(len(typhoon_lst)):
            # print(f'태풍번호:{str(i+1)}')
            wind_num = typhoon_lst[i]

            # url = f'https://apihub.kma.go.kr/api/typ01/url/typ_now.php?tm={year}&mode=1&disp=1&help=2&authKey={service_key}'

            url = f"https://apihub.kma.go.kr/api/typ01/url/typ_data.php?YY={year}&typ={wind_num}&seq=&mode=3&disp=0&help=0&authKey={service_key}"
            response = requests.get(url, timeout=60)
            content = response.text
            # text = content.split('\n')[2:-2]
            text = content.split("\n")[2:-2]
            # for i in text:
            #     i.split()
            df = pd.DataFrame(text)[0].str.split(expand=True)
            df = df[
                [0, 3, 4, 6, 7, 8, 11, 12]
            ]  # FIXME: api호출시 에러나면 여기서 out of index 발생

            df.columns = ["ft", "seq", "tmd", "timestamp", "lat", "lon", "ps", "ws"]
            df["ft"] = df["ft"].astype("int")
            df["seq"] = df["seq"].astype("int")
            df["tmd"] = df["tmd"].astype("int")
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df["lat"] = df["lat"].astype("float")
            df["lon"] = df["lon"].astype("float")
            df["ps"] = df["ps"].astype("float")
            df["ws"] = df["ws"].astype("float")

            df.sort_values("timestamp", inplace=True)
            # df =df.set_index('timestamp')
            # df =df.resample(rule='H').last()
            # df['lat','lon','ps',]=df.interpolate()
            # df=df.reset_index().rename(columns={"index": "timestamp"})
            tot = pd.concat([tot, df], axis=0, ignore_index=True)
            for i in range(len(df) - 2):
                if df.loc[i, "seq"] == df.loc[i + 2, "seq"] and df.loc[i, "ft"] == 0:
                    temp = df.loc[i, "timestamp"]
            period.append([df.loc[0, "timestamp"], temp])
        tot["source"] = "typhoon"
        tot.sort_values("timestamp", inplace=True)
        # period[-1][1]=tot.loc[len(tot)-1,'timestamp']
        # period.append([tot.loc[0,'timestamp'],df.loc[len(df)-1,'timestamp']])
        tot.rename(columns={"ps": "typhoon_ap"}, inplace=True)
        tot.rename(columns={"ws": "typhoon_ws"}, inplace=True)
        tot.rename(columns={"ft": "typhoon_ft"}, inplace=True)
        tot.rename(columns={"seq": "typhoon_seq"}, inplace=True)
        tot.rename(columns={"tmd": "typhoon_tmd"}, inplace=True)
        tot.rename(columns={"lat": "typhoon_lat"}, inplace=True)
        tot.rename(columns={"lon": "typhoon_lon"}, inplace=True)

        st = ["incheon", "janghang", "tongyeong"]
        for station in st:
            if station == "incheon":
                _lat, _lon = 37.27, 126.35
            elif station == "janghang":
                _lat, _lon = 36.00, 126.41
            elif station == "tongyeong":
                _lat, _lon = 34.49, 128.26

            # kma_typhoon_0   =pd.read_sql("select timestamp, lat, lon, ps, ws from kma_typhoon where ft='0' and tmd='0'",pgdb)
            kma_typhoon_0 = tot[(tot["typhoon_ft"] == 0) & (tot["typhoon_tmd"] == 0)]
            kma_typhoon_1 = tot[(tot["typhoon_ft"] == 1) & (tot["typhoon_tmd"] == 12)]
            kma_typhoon_2 = tot[(tot["typhoon_ft"] == 1) & (tot["typhoon_tmd"] == 24)]

            kma_typhoon_0.sort_values("timestamp", inplace=True)
            kma_typhoon_0.drop_duplicates(["timestamp"], inplace=True, keep="first")
            kma_typhoon_0.columns = [
                "typhoon_ft",
                "typhoon_seq",
                "typhoon_tmd",
                "timestamp",
                "typhoon_lat",
                "typhoon_lon",
                "typhoon_ap",
                "typhoon_ws",
                "source",
            ]
            kma_typhoon_0["timestamp"] = kma_typhoon_0[
                "timestamp"
            ] - datetime.timedelta(hours=0)

            kma_typhoon_1.sort_values("timestamp", inplace=True)
            kma_typhoon_1.drop_duplicates(["timestamp"], inplace=True, keep="first")
            kma_typhoon_1.columns = [
                "typhoon_ft",
                "typhoon_seq",
                "typhoon_tmd",
                "timestamp",
                "typhoon_lat",
                "typhoon_lon",
                "typhoon_ap",
                "typhoon_ws",
                "source",
            ]
            kma_typhoon_1["timestamp"] = kma_typhoon_1[
                "timestamp"
            ] - datetime.timedelta(hours=12)

            kma_typhoon_2.sort_values("timestamp", inplace=True)
            kma_typhoon_2.drop_duplicates(["timestamp"], inplace=True, keep="first")
            kma_typhoon_2.columns = [
                "typhoon_ft",
                "typhoon_seq",
                "typhoon_tmd",
                "timestamp",
                "typhoon_lat",
                "typhoon_lon",
                "typhoon_ap",
                "typhoon_ws",
                "source",
            ]
            kma_typhoon_2["timestamp"] = kma_typhoon_2[
                "timestamp"
            ] - datetime.timedelta(hours=24)

            kma_typhoon = reduce(
                lambda left, right: pd.merge(left, right, on="timestamp"),
                [kma_typhoon_0, kma_typhoon_1, kma_typhoon_2],
            )
            kma_typhoon.rename(
                columns={
                    "typhoon_lat_x": "typhoon_lat_0",
                    "typhoon_lon_x": "typhoon_lon_0",
                    "typhoon_ap_x": "typhoon_ap_0",
                    "typhoon_ws_x": "typhoon_ws_0",
                    "typhoon_lat_y": "typhoon_lat_1",
                    "typhoon_lon_y": "typhoon_lon_1",
                    "typhoon_ap_y": "typhoon_ap_1",
                    "typhoon_ws_y": "typhoon_ws_1",
                    "typhoon_lat": "typhoon_lat_2",
                    "typhoon_lon": "typhoon_lon_2",
                    "typhoon_ap": "typhoon_ap_2",
                    "typhoon_ws": "typhoon_ws_2",
                },
                inplace=True,
            )
            kma_typhoon = kma_typhoon[
                [
                    "timestamp",
                    "typhoon_lat_0",
                    "typhoon_lon_0",
                    "typhoon_ap_0",
                    "typhoon_ws_0",
                    "typhoon_lat_1",
                    "typhoon_lon_1",
                    "typhoon_ap_1",
                    "typhoon_ws_1",
                    "typhoon_lat_2",
                    "typhoon_lon_2",
                    "typhoon_ap_2",
                    "typhoon_ws_2",
                    "source",
                ]
            ]
            kma_typhoon.sort_values("timestamp", inplace=True)
            kma_typhoon = kma_typhoon.set_index("timestamp")
            kma_typhoon = kma_typhoon.resample(rule="H").last()

            kma_typhoon["typhoon_ap_0"] = (1050 - kma_typhoon["typhoon_ap_0"]) * (
                1
                + np.exp(
                    -(
                        np.sqrt(
                            (kma_typhoon["typhoon_lat_0"] - _lat) ** 2
                            + (kma_typhoon["typhoon_lon_0"] - _lon) ** 2
                        )
                    )
                    / 20
                )
            )
            kma_typhoon["typhoon_ap_1"] = (1050 - kma_typhoon["typhoon_ap_1"]) * (
                1
                + np.exp(
                    -(
                        np.sqrt(
                            (kma_typhoon["typhoon_lat_1"] - _lat) ** 2
                            + (kma_typhoon["typhoon_lon_1"] - _lon) ** 2
                        )
                    )
                    / 20
                )
            )
            kma_typhoon["typhoon_ap_2"] = (1050 - kma_typhoon["typhoon_ap_2"]) * (
                1
                + np.exp(
                    -(
                        np.sqrt(
                            (kma_typhoon["typhoon_lat_2"] - _lat) ** 2
                            + (kma_typhoon["typhoon_lon_2"] - _lon) ** 2
                        )
                    )
                    / 20
                )
            )
            kma_typhoon["typhoon_ws_0"] = kma_typhoon["typhoon_ws_0"] * (
                1
                + np.exp(
                    -(
                        np.sqrt(
                            (kma_typhoon["typhoon_lat_0"] - _lat) ** 2
                            + (kma_typhoon["typhoon_lon_0"] - _lon) ** 2
                        )
                    )
                    / 20
                )
            )
            kma_typhoon["typhoon_ws_1"] = kma_typhoon["typhoon_ws_1"] * (
                1
                + np.exp(
                    -(
                        np.sqrt(
                            (kma_typhoon["typhoon_lat_1"] - _lat) ** 2
                            + (kma_typhoon["typhoon_lon_1"] - _lon) ** 2
                        )
                    )
                    / 20
                )
            )
            kma_typhoon["typhoon_ws_2"] = kma_typhoon["typhoon_ws_2"] * (
                1
                + np.exp(
                    -(
                        np.sqrt(
                            (kma_typhoon["typhoon_lat_2"] - _lat) ** 2
                            + (kma_typhoon["typhoon_lon_2"] - _lon) ** 2
                        )
                    )
                    / 20
                )
            )

            kma_typhoon = kma_typhoon.reset_index().rename(
                columns={"index": "timestamp"}
            )

            for st, en in period:
                period_index.append(
                    [
                        kma_typhoon[kma_typhoon["timestamp"] == st].index.values[0],
                        kma_typhoon[kma_typhoon["timestamp"] == en].index.values[0],
                    ]
                )
            for st, en in period_index:
                kma_typhoon.loc[st : en + 1] = kma_typhoon.loc[
                    st : en + 1
                ].interpolate()

            if str(kma_typhoon.iloc[0].values.tolist()[0]) != f"{year}-01-01 00:00:00":
                temp_df = pd.DataFrame({"timestamp": [f"{year}-01-01 00:00:00"]})
                temp_df["timestamp"] = pd.to_datetime(temp_df["timestamp"])
                kma_typhoon = pd.concat(
                    [kma_typhoon, temp_df], axis=0, ignore_index=True
                )
            if str(kma_typhoon.iloc[-1].values.tolist()[0]) != f"{year}-12-31 23:00:00":
                temp_df = pd.DataFrame({"timestamp": [f"{year}-12-31 23:00:00"]})
                temp_df["timestamp"] = pd.to_datetime(temp_df["timestamp"])
                kma_typhoon = pd.concat(
                    [kma_typhoon, temp_df], axis=0, ignore_index=True
                )
            temp_df = pd.DataFrame(
                {"timestamp": [f"{str(int(year)+1)}-01-01 00:00:00"]}
            )
            temp_df["timestamp"] = pd.to_datetime(temp_df["timestamp"])
            kma_typhoon = pd.concat([kma_typhoon, temp_df], axis=0, ignore_index=True)

            kma_typhoon.sort_values("timestamp", inplace=True)
            kma_typhoon = kma_typhoon.set_index("timestamp")
            kma_typhoon = kma_typhoon.resample(rule="H").last()

            kma_typhoon["source"] = "kma_typhoon"
            kma_typhoon["site"] = station
            kma_typhoon = kma_typhoon.reset_index().rename(
                columns={"index": "timestamp"}
            )
            kma_typhoon = kma_typhoon[
                [
                    "timestamp",
                    "typhoon_ap_0",
                    "typhoon_ap_1",
                    "typhoon_ap_2",
                    "typhoon_ws_0",
                    "typhoon_ws_1",
                    "typhoon_ws_2",
                    "source",
                    "site",
                ]
            ]
            kma_typhoon.rename(
                columns={
                    "typhoon_ap_1": "typhoon_ap_12",
                    "typhoon_ap_2": "typhoon_ap_24",
                    "typhoon_ws_1": "typhoon_ws_12",
                    "typhoon_ws_2": "typhoon_ws_24",
                },
                inplace=True,
            )

            kma_typhoon["timestamp"] = kma_typhoon["timestamp"].astype("str")
            kma_typhoon["timestamp"] = kma_typhoon["timestamp"].str.replace("-", "")

            target = pd.DataFrame()
            target_index = kma_typhoon["timestamp"].str.startswith(date)
            target_index = target_index.shift(1).fillna(False)
            target = kma_typhoon[target_index]
            target = target.fillna(0)

            input_df = pd.DataFrame()
            input_df["timestamp"] = target["timestamp"]
            input_df["source"] = target["source"] + "_ap_0"

            if station == "incheon":
                input_df["obs_post_id"] = "DT_0001"
            elif station == "janghang":
                input_df["obs_post_id"] = "DT_0024"
            elif station == "tongyeong":
                input_df["obs_post_id"] = "DT_0014"

            input_df["item_code"] = "typhoon_ap_0"
            input_df["value"] = target["typhoon_ap_0"]
            # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)
            input_df["source"] = target["source"] + "_ap_12"
            input_df["item_code"] = "typhoon_ap_12"
            input_df["value"] = target["typhoon_ap_12"]
            # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)
            input_df["source"] = target["source"] + "_ap_24"
            input_df["item_code"] = "typhoon_ap_24"
            input_df["value"] = target["typhoon_ap_24"]
            # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)
            input_df["source"] = target["source"] + "_ws_0"
            input_df["item_code"] = "typhoon_ws_0"
            input_df["value"] = target["typhoon_ws_0"]
            # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)
            input_df["source"] = target["source"] + "_ws_12"
            input_df["item_code"] = "typhoon_ws_12"
            input_df["value"] = target["typhoon_ws_12"]
            # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)
            input_df["source"] = target["source"] + "_ws_24"
            input_df["item_code"] = "typhoon_ws_24"
            input_df["value"] = target["typhoon_ws_24"]
            # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)

    except Exception:
        start_date = datetime.datetime.strptime(date, "%Y%m%d") + datetime.timedelta(
            hours=1
        )
        end_date = start_date + datetime.timedelta(hours=23)
        input_df = pd.DataFrame()
        print("태풍정보: 오류 발생으로 인한 더미데이터 삽입")

        for pid in ["DT_0001", "DT_0014", "DT_0024"]:
            input_df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
            input_df["item_code"] = "typhoon_ap_0"
            input_df["obs_post_id"] = pid
            input_df["value"] = 0
            input_df["source"] = "kma_typhoon_ap_0"
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)

            input_df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
            input_df["item_code"] = "typhoon_ap_12"
            input_df["obs_post_id"] = pid
            input_df["value"] = 0
            input_df["source"] = "kma_typhoon_ap_12"
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)

            input_df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
            input_df["item_code"] = "typhoon_ap_24"
            input_df["obs_post_id"] = pid
            input_df["value"] = 0
            input_df["source"] = "kma_typhoon_ap_24"
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)

            input_df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
            input_df["item_code"] = "typhoon_ws_0"
            input_df["obs_post_id"] = pid
            input_df["value"] = 0
            input_df["source"] = "kma_typhoon_ws_0"
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)

            input_df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
            input_df["item_code"] = "typhoon_ws_12"
            input_df["obs_post_id"] = pid
            input_df["value"] = 0
            input_df["source"] = "kma_typhoon_ws_12"
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)

            input_df["timestamp"] = pd.date_range(start_date, end_date, freq="H")
            input_df["item_code"] = "typhoon_ws_24"
            input_df["obs_post_id"] = pid
            input_df["value"] = 0
            input_df["source"] = "kma_typhoon_ws_24"
            upsert_dataframe_to_db_DL(input_df, "twh_input", dbConnection)
            # print(input_df)


if __name__ == "__main__":
    generate_kma_typhoon_DL(sys.argv[1])

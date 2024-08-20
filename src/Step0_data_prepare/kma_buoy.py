# -*- coding: utf-8 -*-
"""
Created on Tue Jul  4 16:14:30 2023

@author: jh
@modified: cmk
"""

"""
기상청 해양기상부이 API조회
30분간격으로 조회
하루에 2000회 조회가능함(제한적임)
해양기상부이 목록은 지도에서 조회가능
https://data.kma.go.kr/data/sea/selectBuoyRltmList.do?pgmNo=52
덕적도(22101), 외연도(22108), 칠발도(22102), 거제도(22104), 거문도(22103)
"""

# 라이브러리
import sys
import time
import requests
import psycopg2
import pandas as pd
# from utils import logger
from sqlalchemy import create_engine, text, REAL
from datetime import datetime, timedelta

user = "cmk"
password = "ust21"
host_product = "localhost"
dbname = "tWH"
port = "5432"
table_name = "twh_inputs"

def upsert_dataframe_to_db(dataframe, table_name, db_connection):
    """
    데이터프레임을 한 행씩 처리하여 UPSERT(INSERT ON CONFLICT) 작업을 수행하는 함수.

    Parameters:
    - dataframe: pandas DataFrame, 데이터베이스에 삽입할 데이터프레임.
    - table_name: str, 데이터베이스의 테이블 이름.
    - db_connection: sqlalchemy.engine.base.Connection, 데이터베이스 연결 객체.
    """
    for index, row in dataframe.iterrows():
        upsert_query = text(f"""
            INSERT INTO {table_name} (timestamp, source, obs_post_id, item_code, value)
            VALUES (:timestamp, :source, :obs_post_id, :item_code, :value)
            ON CONFLICT (timestamp, obs_post_id, item_code)
            DO UPDATE SET value = EXCLUDED.value
            WHERE EXCLUDED.value != -99;
        """)

        db_connection.execute(upsert_query, {
            'timestamp': row['timestamp'],
            'source': row['source'],
            'obs_post_id': row['obs_post_id'],
            'item_code': row['item_code'],
            'value': row['value']
        })
    db_connection.commit()

def generate_csv_kma_buoy(date: str, id: int):
    new_connection = "dbname={dbname} user={user} host={host} password={password} port={port}".format(
        dbname=dbname, user=user, host=host_product, password=password, port=port
    )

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
    try:
        conn = psycopg2.connect(new_connection)
        cur = conn.cursor()
        dbConnection = alchemyEngine.connect()
    except:
        print(f"kma_buoy.py_db connection failed")
        # logger(date, f"kma_buoy.py_db connection failed")
        exit()

    service_key = (
        "JXrtTyHMTAC67U8hzGwASA"  # TrZt_XjXSwi2bf141wsICw    JXrtTyHMTAC67U8hzGwASA
    )
    # date_set=[]
    # list_df=[]
    # for i in range(24):
    #     date_set.append((datetime(int(date[:4]), int(date[4:6]), int(date[6:8]))+timedelta(hours=1)*i).strftime("%Y%m%d%H%M"))
    # for date_num in date_set:
    try:
        start_date = date
        end_date = datetime.strptime(date, "%Y%m%d") + timedelta(days=1)
        end_date = datetime.strftime(end_date, "%Y%m%d")
        # url=f'https://apihub.kma.go.kr/api/typ01/url/kma_buoy.php?tm={date_num}&stn={id}&help=0&authKey={service_key}'
        url = f"https://apihub.kma.go.kr/api/typ01/url/kma_buoy2.php?tm1={start_date}0100&tm2={end_date}0000&stn={id}&help=0&authKey={service_key}"
        # print(start_date, end_date)
        response = requests.get(url, timeout=60)
        content = response.text
        # print(content)
        text = content.split("\n")
        text = [item for item in text if "#" not in item]
        text = [item.replace(" ", "").replace(",=", "").split(",") for item in text]
        df = pd.DataFrame(text)
        col_list = [
            "시간",
            "지점번호",
            "풍향",
            "풍속",
            "GUST풍속",
            "풍향1",
            "풍속1",
            "GUST풍속1",
            "해면기압",
            "상대습도",
            "기온",
            "온도",
            "최대파고",
            "유의파고",
            "평균파고",
            "파주기",
            "파향",
            "_1",
            "_2",
        ]
        df.columns = col_list
        col_name = ["시간", "풍속", "해면기압", "유의파고"]
        df_result = df.loc[:, col_name]
    except:
        print(f"kma_buoy.py_{id}_{date} 연결 실패")
        # logger(date, f"kma_buoy.py_{id}_{date} 연결 실패")



    try:
        # df_result = pd.concat(list_df,ignore_index=True)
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
        df_result["source"] = "kma_buoy"
        df_result["site"] = id
        df_result = df_result[["timestamp", "source", "site", "ws", "ap", "wh"]]

        df_result["timestamp"] = pd.to_datetime(df_result["timestamp"])
        df_result = df_result.set_index("timestamp")
        df_result = df_result.resample(rule="H").last()
        df_result["ws"] = df_result["ws"].astype("float")
        df_result["ap"] = df_result["ap"].astype("float")
        df_result["wh"] = df_result["wh"].astype("float")

        df_result["site"] = df_result["site"].fillna(id)
        df_result["ws"] = df_result["ws"].interpolate()
        df_result["ap"] = df_result["ap"].interpolate()
        df_result["wh"] = df_result["wh"].interpolate()
        df_result = df_result.reset_index().rename(columns={"index": "timestamp"})

        if pd.to_datetime(df_result["timestamp"].values[0]).strftime("%H") == "23":
            df_result = df_result.drop(0)
        if (
            pd.to_datetime(df_result["timestamp"].values[0]).strftime("%H%M%S")
            != "010000"
        ):
            df_result = pd.concat(
                [
                    df_result,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.strptime(
                                    start_date[0:8] + "010000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        if (
            pd.to_datetime(df_result["timestamp"].values[-1]).strftime("%H%M%S")
            != "000000"
        ):
            df_result = pd.concat(
                [
                    df_result,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.strptime(
                                    end_date[0:8] + "000000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        df_result.sort_values("timestamp", inplace=True)
        df_result = df_result.set_index("timestamp")
        df_result = df_result.resample(rule="H").last()
        df_result = df_result.reset_index().rename(columns={"index": "timestamp"})
        df_result["source"] = "kma_buoy"
        df_result["site"] = id
        df_result.rename(columns={"ws": "kma_ws"}, inplace=True)
        df_result.rename(columns={"ap": "kma_ap"}, inplace=True)
        df_result.rename(columns={"wh": "kma_wh"}, inplace=True)
        if df_result.isnull().values.any():
            print(f"kma_buoy.py_{id}_{date} 일부 결측")
            # logger(date, f"kma_buoy.py_{id}_{date} 일부 결측")
            df_result = df_result.fillna(-99)

        input_ws = pd.DataFrame()
        input_ws["timestamp"] = df_result["timestamp"]
        input_ws["source"] = df_result["source"] + "_ws"
        input_ws["obs_post_id"] = id
        input_ws["item_code"] = "kma_ws"
        input_ws["value"] = df_result["kma_ws"]
        # input_ws.to_sql("twh_input", dbConnection, if_exists="append", index=False)

        input_ap = pd.DataFrame()
        input_ap["timestamp"] = df_result["timestamp"]
        input_ap["source"] = df_result["source"] + "_ap"
        input_ap["obs_post_id"] = id
        input_ap["item_code"] = "kma_ap"
        input_ap["value"] = df_result["kma_ap"]
        # input_ap.to_sql("twh_input", dbConnection, if_exists="append", index=False)

        input_wh = pd.DataFrame()
        input_wh["timestamp"] = df_result["timestamp"]
        input_wh["source"] = df_result["source"] + "_wh"
        input_wh["obs_post_id"] = id
        input_wh["item_code"] = "kma_wh"
        input_wh["value"] = df_result["kma_wh"]
        # input_wh.to_sql("twh_input", dbConnection, if_exists="append", index=False)

        # print(input_ws)
        # print(input_ap)
        # print(input_wh)

        upsert_dataframe_to_db(input_ws, "twh_input", dbConnection)
        upsert_dataframe_to_db(input_ap, "twh_input", dbConnection)
        upsert_dataframe_to_db(input_wh, "twh_input", dbConnection)

    except:
        print(f"kma_buoy.py_{id} 데이터 전체 결측")
        # logger(date, f"kma_buoy.py_{id} 데이터 전체 결측")
        df_result = pd.DataFrame()
        df_result = pd.concat(
            [
                df_result,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.strptime(start_date + "010000", "%Y%m%d%H%M%S")
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        df_result = pd.concat(
            [
                df_result,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.strptime(end_date + "000000", "%Y%m%d%H%M%S")
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        df_result = df_result.set_index("timestamp")
        df_result = df_result.resample(rule="H").last()
        df_result = df_result.reset_index().rename(columns={"index": "timestamp"})
        df_result["site"] = id
        df_result["source"] = "kma_buoy"
        df_result["kma_ws"] = -99
        df_result["kma_ap"] = -99
        df_result["kma_wh"] = -99

        input_ws = pd.DataFrame()
        input_ws["timestamp"] = df_result["timestamp"]
        input_ws["source"] = df_result["source"] + "_ws"
        input_ws["obs_post_id"] = id
        input_ws["item_code"] = "kma_ws"
        input_ws["value"] = df_result["kma_ws"]
        # input_ws.to_sql("twh_input", dbConnection, if_exists="append", index=False)

        input_ap = pd.DataFrame()
        input_ap["timestamp"] = df_result["timestamp"]
        input_ap["source"] = df_result["source"] + "_ap"
        input_ap["obs_post_id"] = id
        input_ap["item_code"] = "kma_ap"
        input_ap["value"] = df_result["kma_ap"]
        # input_ap.to_sql("twh_input", dbConnection, if_exists="append", index=False)

        input_wh = pd.DataFrame()
        input_wh["timestamp"] = df_result["timestamp"]
        input_wh["source"] = df_result["source"] + "_wh"
        input_wh["obs_post_id"] = id
        input_wh["item_code"] = "kma_wh"
        input_wh["value"] = df_result["kma_wh"]
        # input_wh.to_sql("twh_input", dbConnection, if_exists="append", index=False)

        # print(input_ws)
        # print(input_ap)
        # print(input_wh)
        
        upsert_dataframe_to_db(input_ws, "twh_input", dbConnection)
        upsert_dataframe_to_db(input_ap, "twh_input", dbConnection)
        upsert_dataframe_to_db(input_wh, "twh_input", dbConnection)


if __name__ == "__main__":
    generate_csv_kma_buoy(sys.argv[1], sys.argv[2])

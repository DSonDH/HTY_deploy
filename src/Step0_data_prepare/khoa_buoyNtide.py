import sys
import json
import psycopg2
import datetime
import requests
import numpy as np
import pandas as pd

# from utils import logger
# import logger
from sqlalchemy import create_engine, text, REAL, insert, Table, MetaData


user = "cmk"
password = "ust21"
host_product = "localhost"
dbname = "tWH"
port = "5432"
table_name1 = "twh_input"

from sqlalchemy import text


def upsert_dataframe_to_db(dataframe, table_name, db_connection):
    """
    데이터프레임을 한 행씩 처리하여 UPSERT(INSERT ON CONFLICT) 작업을 수행하는 함수.

    Parameters:
    - dataframe: pandas DataFrame, 데이터베이스에 삽입할 데이터프레임.
    - table_name: str, 데이터베이스의 테이블 이름.
    - db_connection: sqlalchemy.engine.base.Connection, 데이터베이스 연결 객체.
    """
    for index, row in dataframe.iterrows():
        upsert_query = text(
            f"""
            INSERT INTO {table_name} (timestamp, source, obs_post_id, item_code, value)
            VALUES (:timestamp, :source, :obs_post_id, :item_code, :value)
            ON CONFLICT (timestamp, obs_post_id, item_code)
            DO UPDATE SET value = EXCLUDED.value
            WHERE EXCLUDED.value != -99;
        """
        )

        db_connection.execute(
            upsert_query,
            {
                "timestamp": row["timestamp"],
                "source": row["source"],
                "obs_post_id": row["obs_post_id"],
                "item_code": row["item_code"],
                "value": row["value"],
            },
        )
    db_connection.commit()

from sqlalchemy import text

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


def generate_csv_khoa_buoyNtide(date: str):

    new_connection1 = "dbname={dbname} user={user} host={host} password={password} port={port}".format(
        dbname=dbname, user=user, host=host_product, password=password, port=port
    )

    alchemyEngine1 = create_engine(
        "postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}".format(
            dbname=dbname,
            user=user,
            host=host_product,
            password=password,
            port=port,
            table_nm=table_name1,
        )
    )

    try:
        conn1 = psycopg2.connect(new_connection1)
        dbConnection1 = alchemyEngine1.connect()
        # cur1 = conn1.cursor()
    except:
        print("khoa_buoyNtide.py_db connection failed")
        # logger(date, f"khoa_buoyNtide.py_db connection failed")
        exit()

    tomorrow = datetime.datetime.strptime(date, "%Y%m%d") + datetime.timedelta(days=1)
    tomorrow = datetime.datetime.strftime(tomorrow, "%Y%m%d")
    tomorrow2 = datetime.datetime.strptime(date, "%Y%m%d") + datetime.timedelta(days=2)
    tomorrow2 = datetime.datetime.strftime(tomorrow2, "%Y%m%d")

    service_key = "xNAVVwgQvVuKaZv/VRqZOA=="  # 기존
    # service_key='wldhxng34hkddbsgm81lwldhxng34hkddbsgm81l==' # 샘플
    service_key2 = "yn27qEyxKmWdl1zO7rt5eA=="  # 새로만든것
    # date = '20201101'
    """
    조사원 조위관측소
    인천 DT_0001 >> tideObs
    장항 DT_0024 >> tideObs
    통영 DT_0014 >> tideObs
    조사원 해양관측부이
    통영 KG_0025 >> tidalBuWind, tidalBuAirPres, obsWaveHight
    """
    site = "KG_0025"
    # obsWaveHight
    url = f"http://www.khoa.go.kr/api/oceangrid/obsWaveHight/search.do?ServiceKey={service_key}&ObsCode={site}&Date={date}&ResultType=json"
    url2 = f"http://www.khoa.go.kr/api/oceangrid/obsWaveHight/search.do?ServiceKey={service_key}&ObsCode={site}&Date={tomorrow}&ResultType=json"
    response = requests.get(url, timeout=30)
    response_tomorrow = requests.get(url2, timeout=30)
    content = json.loads(response.text)
    content_tomorrow = json.loads(response_tomorrow.text)
    try:
        # 다음날 00시 포함하려면 2일치 불러와서 나머지 드랍때려야할듯?
        oWH = pd.DataFrame(content["result"]["data"])
        try:
            oWH_2 = pd.DataFrame(content_tomorrow["result"]["data"])
            if oWH_2["record_time"].iloc[0][-5:] == "00:00":
                wh_tomorrow = oWH_2["wave_height"].iloc[0]
            else:
                wh_tomorrow = np.nan
        except KeyError:
            wh_tomorrow = np.nan
        drop_index = []
        for i in range(len(oWH)):
            if oWH["record_time"].iloc[i][-2:] != "00":
                drop_index.append(i)
            oWH["record_time"].iloc[i] = oWH["record_time"].iloc[i] + ":00"
        oWH.drop(drop_index, inplace=True)
        oWH.rename(columns={"record_time": "timestamp"}, inplace=True)
        oWH.rename(columns={"wave_height": "khoa_wh"}, inplace=True)
        oWH["source"] = "2"
        oWH["site"] = site
        oWH = oWH[["timestamp", "source", "site", "khoa_wh"]]
        oWH["timestamp"] = pd.to_datetime(oWH["timestamp"])
        oWH.reset_index(inplace=True, drop=True)
        oWH = oWH.set_index("timestamp")
        oWH = oWH.resample(rule="H").last()
        # oWH=oWH.reset_index().rename(columns={"index": "timestamp"})

        oWH["khoa_wh"] = oWH["khoa_wh"].astype("float")
        oWH["site"] = oWH["site"].fillna(site)
        oWH["khoa_wh"] = oWH["khoa_wh"].interpolate()
        oWH = oWH.reset_index().rename(columns={"index": "timestamp"})

        # if oWH.loc[len(oWH)-1,['timestamp']].values[0].strftime('%H') == '00':
        #     oWH=oWH.drop(len(oWH)-1)
        # print(oWH)
        # if pd.to_datetime(oWH.loc[[0],['timestamp']].values[0][0]).strftime('%H') == '00':
        #     oWH=oWH.drop(0)
        if oWH.loc[0, ["timestamp"]].values[0].strftime("%H") != "01":
            oWH = pd.concat(
                [
                    oWH,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    date + "010000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        if oWH.loc[len(oWH) - 1, ["timestamp"]].values[0].strftime("%H") != "00":
            oWH = pd.concat(
                [
                    oWH,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    tomorrow + "000000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        oWH.sort_values("timestamp", inplace=True)
        oWH = oWH.set_index("timestamp")
        oWH = oWH.resample(rule="H").last()
        oWH = oWH.reset_index().rename(columns={"index": "timestamp"})

        oWH["khoa_ap"] = np.NaN
        oWH["khoa_ws"] = np.NaN
        oWH["source"] = "khoa_wh"
        oWH["site"] = site
        # if oWH['khoa_wh'].isna().sum()>0:
        #     oWH['khoa_wh']=oWH['khoa_wh'].fillna(-99)
        #     print(f"khoa_buoyNtide.py_{site} wave height api 일부 결측")
        #     logger(date,f"khoa_buoyNtide.py_{site} wave height api 일부 결측")

        input_oWH = pd.DataFrame()
        input_oWH["timestamp"] = oWH["timestamp"]
        input_oWH["source"] = oWH["source"]
        input_oWH["obs_post_id"] = site
        input_oWH["item_code"] = "khoa_wh"
        input_oWH["value"] = oWH["khoa_wh"]
        input_oWH["value"].iloc[-1] = wh_tomorrow
        if input_oWH["value"].isna().sum() > 0:
            input_oWH["value"] = input_oWH["value"].fillna(-99)
            print(f"khoa_buoyNtide.py_{site} wave height api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} wave height api 일부 결측")

        # print(input_oWH)
        #input_oWH.to_sql("twh_input", dbConnection1, if_exists="append", index=False)
        
        upsert_dataframe_to_db(input_oWH, "twh_input", dbConnection1)

    except KeyError:
        print(f"khoa_buoyNtide.py_{site} wave height api 데이터 전체 결측")
        # logger(date, f"khoa_buoyNtide.py_{site} wave height api 데이터 전체 결측")
        oWH = pd.DataFrame()
        oWH = pd.concat(
            [
                oWH,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.datetime.strptime(date + "010000", "%Y%m%d%H%M%S")
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        oWH = pd.concat(
            [
                oWH,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.datetime.strptime(
                                tomorrow + "000000", "%Y%m%d%H%M%S"
                            )
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        oWH = oWH.set_index("timestamp")
        oWH = oWH.resample(rule="H").last()
        oWH = oWH.reset_index().rename(columns={"index": "timestamp"})
        oWH["site"] = site
        oWH["source"] = "khoa_wh"
        oWH["khoa_wh"] = -99
        oWH["khoa_ap"] = np.NaN
        oWH["khoa_ws"] = np.NaN

        input_oWH = pd.DataFrame()
        input_oWH["timestamp"] = oWH["timestamp"]
        input_oWH["source"] = oWH["source"]
        input_oWH["obs_post_id"] = site
        input_oWH["item_code"] = "khoa_wh"
        input_oWH["value"] = oWH["khoa_wh"]
        # print(input_oWH)
        # input_oWH.to_sql("twh_input", dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_oWH, "twh_input", dbConnection1)

    # tidalBuWind
    url = f"http://www.khoa.go.kr/api/oceangrid/tidalBuWind/search.do?ServiceKey={service_key}&ObsCode=KG_0025&Date={date}&ResultType=json"
    response = requests.get(url, timeout=30)
    content = json.loads(response.text)
    try:
        tWS = pd.DataFrame(content["result"]["data"])
        drop_index = []
        for i in range(len(tWS)):
            if tWS["record_time"].iloc[i][-5:-3] != "00":
                drop_index.append(i)
        tWS.drop("wind_dir", axis=1, inplace=True)
        tWS.drop(drop_index, inplace=True)
        tWS.rename(columns={"record_time": "timestamp"}, inplace=True)
        tWS.rename(columns={"wind_speed": "khoa_ws"}, inplace=True)
        tWS["source"] = "2"
        tWS["site"] = site
        tWS = tWS[["timestamp", "source", "site", "khoa_ws"]]
        tWS["timestamp"] = pd.to_datetime(tWS["timestamp"])
        tWS.reset_index(inplace=True, drop=True)
        tWS = tWS.set_index("timestamp")
        tWS = tWS.resample(rule="H").last()
        tWS = tWS.reset_index().rename(columns={"index": "timestamp"})
        tWS["khoa_ws"] = tWS["khoa_ws"].astype("float")
        tWS["site"] = tWS["site"].fillna(site)
        tWS["khoa_ws"] = tWS["khoa_ws"].interpolate()

        # if tWS.loc[len(tWS)-1,['timestamp']].values[0].strftime('%H') == '00':
        #     tWS=tWS.drop(len(tWS)-1)
        # if tWS.loc[0,['timestamp']].values[0].strftime('%H') == '00':
        #     tWS=tWS.drop(0)
        if tWS.loc[0, ["timestamp"]].values[0].strftime("%H") != "01":
            tWS = pd.concat(
                [
                    tWS,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    date + "010000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        if tWS.loc[len(tWS) - 1, ["timestamp"]].values[0].strftime("%H") != "00":
            tWS = pd.concat(
                [
                    tWS,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    tomorrow + "000000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        tWS.sort_values("timestamp", inplace=True)
        tWS = tWS.set_index("timestamp")
        tWS = tWS.resample(rule="H").last()
        tWS = tWS.reset_index().rename(columns={"index": "timestamp"})
        tWS["khoa_ap"] = np.NaN
        tWS["khoa_wh"] = np.NaN
        tWS["source"] = "khoa_ws"
        tWS["site"] = site
        if tWS["khoa_ws"].isna().sum() > 0:
            tWS["khoa_ws"] = tWS["khoa_ws"].fillna(-99)
            print(f"khoa_buoyNtide.py_{site} wind speed api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} wind speed api 일부 결측")

        input_tWS = pd.DataFrame()
        input_tWS["timestamp"] = tWS["timestamp"]
        input_tWS["source"] = tWS["source"]
        input_tWS["obs_post_id"] = site
        input_tWS["item_code"] = "khoa_ws"
        input_tWS["value"] = tWS["khoa_ws"]
        # print(input_tWS)
        # input_tWS.to_sql("twh_input", dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tWS, "twh_input", dbConnection1)

    except KeyError:
        print(f"khoa_buoyNtide.py_{site} wind speed api 데이터 전체 결측")
        # logger(date, f"khoa_buoyNtide.py_{site} wind speed api 데이터 전체 결측")
        tWS = pd.DataFrame()
        tWS = pd.concat(
            [
                tWS,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.datetime.strptime(date + "010000", "%Y%m%d%H%M%S")
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        tWS = pd.concat(
            [
                tWS,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.datetime.strptime(
                                tomorrow + "000000", "%Y%m%d%H%M%S"
                            )
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        tWS = tWS.set_index("timestamp")
        tWS = tWS.resample(rule="H").last()
        tWS = tWS.reset_index().rename(columns={"index": "timestamp"})
        tWS["site"] = site
        tWS["source"] = "khoa_ws"
        tWS["khoa_ws"] = -99
        tWS["khoa_ap"] = np.NaN
        tWS["khoa_wh"] = np.NaN

        input_tWS = pd.DataFrame()
        input_tWS["timestamp"] = tWS["timestamp"]
        input_tWS["source"] = tWS["source"]
        input_tWS["obs_post_id"] = site
        input_tWS["item_code"] = "khoa_ws"
        input_tWS["value"] = tWS["khoa_ws"]
        # print(input_tWS)
        # input_tWS.to_sql("twh_input", dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tWS, "twh_input", dbConnection1)

    url = f"http://www.khoa.go.kr/api/oceangrid/tidalBuAirPres/search.do?ServiceKey={service_key}&ObsCode=KG_0025&Date={date}&ResultType=json"
    response = requests.get(url, timeout=30)
    content = json.loads(response.text)
    try:
        tAP = pd.DataFrame(content["result"]["data"])
        drop_index = []
        for i in range(len(tAP)):
            if tAP["record_time"].iloc[i][-5:-3] != "00":
                drop_index.append(i)
        tAP.drop(drop_index, inplace=True)
        tAP.rename(columns={"record_time": "timestamp"}, inplace=True)
        tAP.rename(columns={"air_pres": "khoa_ap"}, inplace=True)
        tAP["source"] = "2"
        tAP["site"] = site
        tAP = tAP[["timestamp", "source", "site", "khoa_ap"]]
        tAP["timestamp"] = pd.to_datetime(tAP["timestamp"])
        tAP.reset_index(inplace=True, drop=True)
        tAP.sort_values("timestamp", inplace=True)
        tAP = tAP.set_index("timestamp")
        tAP = tAP.resample(rule="H").last()
        tAP = tAP.reset_index().rename(columns={"index": "timestamp"})

        tAP["khoa_ap"] = tAP["khoa_ap"].astype("float")
        tAP["site"] = tAP["site"].fillna(site)
        tAP["khoa_ap"] = tAP["khoa_ap"].interpolate()
        # if tAP.loc[len(tAP)-1,['timestamp']].values[0].strftime('%H') == '00':
        #     tAP=tAP.drop(len(tAP)-1)
        # if tAP.loc[0,['timestamp']].values[0].strftime('%H') == '00':
        #     tAP=tAP.drop(0)
        if tAP.loc[0, ["timestamp"]].values[0].strftime("%H") != "01":
            tAP = pd.concat(
                [
                    tAP,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    date + "010000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        if tAP.loc[len(tAP) - 1, ["timestamp"]].values[0].strftime("%H") != "00":
            tAP = pd.concat(
                [
                    tAP,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    tomorrow + "000000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        tAP.sort_values("timestamp", inplace=True)
        tAP = tAP.set_index("timestamp")
        tAP = tAP.resample(rule="H").last()
        tAP = tAP.reset_index().rename(columns={"index": "timestamp"})
        tAP["khoa_ws"] = np.NaN
        tAP["khoa_wh"] = np.NaN
        tAP["source"] = "khoa_ap"
        tAP["site"] = site
        if tAP["khoa_ap"].isna().sum() > 0:
            tAP["khoa_ap"] = tAP["khoa_ap"].fillna(-99)
            print(f"khoa_buoyNtide.py_{site} air pressure api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} air pressure api 일부 결측")

        input_tAP = pd.DataFrame()
        input_tAP["timestamp"] = tAP["timestamp"]
        input_tAP["source"] = tAP["source"]
        input_tAP["obs_post_id"] = site
        input_tAP["item_code"] = "khoa_ap"
        input_tAP["value"] = tAP["khoa_ap"]
        # print(input_tAP)
        # input_tAP.to_sql("twh_input", dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tAP, "twh_input", dbConnection1)

    except KeyError:
        print(f"khoa_buoyNtide.py_{site} air pressure api 데이터 전체 결측")
        # logger(date, f"khoa_buoyNtide.py_{site} air pressure api 데이터 전체 결측")
        tAP = pd.DataFrame()
        tAP = pd.concat(
            [
                tAP,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.datetime.strptime(date + "010000", "%Y%m%d%H%M%S")
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        tAP = pd.concat(
            [
                tAP,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.datetime.strptime(
                                tomorrow + "000000", "%Y%m%d%H%M%S"
                            )
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        tAP = tAP.set_index("timestamp")
        tAP = tAP.resample(rule="H").last()
        tAP = tAP.reset_index().rename(columns={"index": "timestamp"})
        tAP["site"] = site
        tAP["source"] = "khoa_ap"
        tAP["khoa_ap"] = -99
        tAP["khoa_ws"] = np.NaN
        tAP["khoa_wh"] = np.NaN

        input_tAP = pd.DataFrame()
        input_tAP["timestamp"] = tAP["timestamp"]
        input_tAP["source"] = tAP["source"]
        input_tAP["obs_post_id"] = site
        input_tAP["item_code"] = "khoa_ap"
        input_tAP["value"] = tAP["khoa_ap"]
        # print(input_tAP)
        # input_tAP.to_sql("twh_input", dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tAP, "twh_input", dbConnection1)

    # FIXME: hard coding
    obsCode = ["DT_0001", "DT_0014", "DT_0024"]

    for code in obsCode:
        url = f"http://www.khoa.go.kr/api/oceangrid/tideObs/search.do?ServiceKey={service_key2}&ObsCode={code}&Date={date}&ResultType=json"
        response = requests.get(url, timeout=30)
        content = json.loads(response.text)
        try:
            tide = pd.DataFrame(content["result"]["data"])
            drop_index = []
            for i in range(len(tide)):
                if tide["record_time"].iloc[i][-5:-3] != "00":
                    drop_index.append(i)
            tide.drop(drop_index, inplace=True)
            tide.rename(columns={"record_time": "timestamp"}, inplace=True)
            tide.rename(columns={"tide_level": "khoa_tide"}, inplace=True)

            tide.reset_index(inplace=True, drop=True)
            tide["timestamp"] = pd.to_datetime(tide["timestamp"])
            tide.sort_values("timestamp", inplace=True)
            tide = tide.set_index("timestamp")
            tide["khoa_tide"] = tide["khoa_tide"].astype("float")
            tide = tide.resample(rule="H").last()
            tide["khoa_tide"] = tide["khoa_tide"].interpolate()
            tide = tide.reset_index().rename(columns={"index": "timestamp"})

            tide["timestamp"] = pd.to_datetime(tide["timestamp"])

            tide["source"] = "1"
            tide["site"] = code
            tide["site"] = tide["site"].fillna(code)
            tide = tide[["timestamp", "source", "site", "khoa_tide"]]

            # print(tide)
            # if tide.loc[len(tide)-1,['timestamp']].values[0].strftime('%H') == '00':
            #     tide=tide.drop(len(tide)-1)
            # if tide.loc[0,['timestamp']].values[0].strftime('%H') == '00':
            #     tide=tide.drop(0)
            if tide.loc[0, ["timestamp"]].values[0].strftime("%H") != "01":
                tide = pd.concat(
                    [
                        tide,
                        pd.DataFrame(
                            {
                                "timestamp": [
                                    datetime.datetime.strptime(
                                        date + "010000", "%Y%m%d%H%M%S"
                                    )
                                ]
                            }
                        ),
                    ],
                    axis=0,
                    ignore_index=True,
                )
            if tide.loc[len(tide) - 1, ["timestamp"]].values[0].strftime("%H") != "00":
                tide = pd.concat(
                    [
                        tide,
                        pd.DataFrame(
                            {
                                "timestamp": [
                                    datetime.datetime.strptime(
                                        tomorrow + "000000", "%Y%m%d%H%M%S"
                                    )
                                ]
                            }
                        ),
                    ],
                    axis=0,
                    ignore_index=True,
                )
            tide.sort_values("timestamp", inplace=True)
            tide = tide.set_index("timestamp")
            tide = tide.resample(rule="H").last()

            tide = tide.reset_index().rename(columns={"index": "timestamp"})
            if tide["khoa_tide"].isna().sum() > 0:
                tide["khoa_tide"] = tide["khoa_tide"].fillna(-99)
                print(f"khoa_buoyNtide.py_{code} tide 일부 결측")
                # logger(date, f"khoa_buoyNtide.py_{code} tide 일부 결측")
            tide["khoa_tide_astro"] = np.NaN
            tide["site"] = code
            tide["source"] = "khoa_tide"

            input_tide = pd.DataFrame()
            input_tide["timestamp"] = tide["timestamp"]
            input_tide["source"] = tide["source"]
            input_tide["obs_post_id"] = code
            input_tide["item_code"] = "khoa_tide"
            input_tide["value"] = tide["khoa_tide"]
            # print(input_tide)
            # input_tide.to_sql(
            #     "twh_input", dbConnection1, if_exists="append", index=False
            # )
            upsert_dataframe_to_db(input_tide, "twh_input", dbConnection1)

        except KeyError:
            print(f"khoa_buoyNtide.py_{code} tide api 데이터 전체 결측")
            # logger(date, f"khoa_buoyNtide.py_{code} tide api 데이터 전체 결측")
            tide = pd.DataFrame()
            tide = pd.concat(
                [
                    tide,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    date + "010000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
            tide = pd.concat(
                [
                    tide,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    tomorrow + "000000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
            tide = tide.set_index("timestamp")
            tide = tide.resample(rule="H").last()
            tide = tide.reset_index().rename(columns={"index": "timestamp"})
            tide["source"] = "khoa_tide"
            tide["site"] = code
            tide["khoa_tide"] = -99
            tide["khoa_tide_astro"] = np.NaN

            input_tide = pd.DataFrame()
            input_tide["timestamp"] = tide["timestamp"]
            input_tide["source"] = tide["source"]
            input_tide["obs_post_id"] = code
            input_tide["item_code"] = "khoa_tide"
            input_tide["value"] = tide["khoa_tide"]
            # print(input_tide)
            input_tide.to_sql(
                "twh_input", dbConnection1, if_exists="append", index=False
            )
            upsert_dataframe_to_db(input_tide, "twh_input", dbConnection1)

    for code in obsCode:
        url = f"http://www.khoa.go.kr/api/oceangrid/tideObsPre/search.do?ServiceKey={service_key2}&ObsCode={code}&Date={date}&ResultType=json"
        date2 = datetime.datetime.strptime(date, "%Y%m%d") + datetime.timedelta(days=1)
        date2 = datetime.datetime.strftime(date2, "%Y%m%d")
        url2 = f"http://www.khoa.go.kr/api/oceangrid/tideObsPre/search.do?ServiceKey={service_key2}&ObsCode={code}&Date={date2}&ResultType=json"
        response_pre = requests.get(url, timeout=30)
        response_pre2 = requests.get(url2, timeout=30)
        content_pre = json.loads(response_pre.text)
        content_pre2 = json.loads(response_pre2.text)
        try:
            tide_pre = pd.DataFrame(content_pre["result"]["data"])
            tide_pre2 = pd.DataFrame(content_pre2["result"]["data"])
            tide_pre = pd.concat([tide_pre, tide_pre2], axis=0, ignore_index=True)
            tide_pre = tide_pre.drop_duplicates(
                ["tide_level", "record_time"], ignore_index=True
            )
            drop_index = []
            for i in range(len(tide_pre)):
                if tide_pre["record_time"].iloc[i][-5:-3] != "00":
                    drop_index.append(i)
            tide_pre.drop(drop_index, inplace=True)
            tide_pre.rename(columns={"record_time": "timestamp"}, inplace=True)
            tide_pre.rename(columns={"tide_level": "khoa_tide_astro"}, inplace=True)
            tide_pre["source"] = "1"
            tide_pre["site"] = code
            tide_pre = tide_pre[["timestamp", "source", "site", "khoa_tide_astro"]]
            tide_pre.reset_index(inplace=True, drop=True)

            tide_pre["timestamp"] = pd.to_datetime(tide_pre["timestamp"])
            tide_pre = tide_pre.set_index("timestamp")
            tide_pre["khoa_tide_astro"] = tide_pre["khoa_tide_astro"].astype("float")
            tide_pre["khoa_tide_astro"] = (
                tide_pre["khoa_tide_astro"].resample(rule="H").mean()
            )
            tide_pre = tide_pre.reset_index().rename(columns={"index": "timestamp"})

            tide_pre["khoa_tide_astro"] = tide_pre["khoa_tide_astro"].astype("float")

            tide_pre["site"] = tide_pre["site"].fillna(code)
            tide_pre["khoa_tide_astro"] = tide_pre["khoa_tide_astro"].interpolate()

            # if tide_pre.loc[0,['timestamp']].values[0].strftime('%H') == '00':
            #     tide_pre=tide_pre.drop(0)
            if tide_pre.loc[0, ["timestamp"]].values[0].strftime("%H") != "01":
                tide_pre = pd.concat(
                    [
                        tide_pre,
                        pd.DataFrame(
                            {
                                "timestamp": [
                                    datetime.datetime.strptime(
                                        date + "010000", "%Y%m%d%H%M%S"
                                    )
                                ]
                            }
                        ),
                    ],
                    axis=0,
                    ignore_index=True,
                )
            if (
                tide_pre.loc[len(tide_pre) - 1, ["timestamp"]].values[0].strftime("%H")
                != "00"
            ):
                tide_pre = pd.concat(
                    [
                        tide_pre,
                        pd.DataFrame(
                            {
                                "timestamp": [
                                    datetime.datetime.strptime(
                                        tomorrow2 + "000000", "%Y%m%d%H%M%S"
                                    )
                                ]
                            }
                        ),
                    ],
                    axis=0,
                    ignore_index=True,
                )
            tide_pre.sort_values("timestamp", inplace=True)
            tide_pre = tide_pre.set_index("timestamp")
            tide_pre = tide_pre.resample(rule="H").last()
            tide_pre = tide_pre.reset_index().rename(columns={"index": "timestamp"})
            if tide_pre["khoa_tide_astro"].isna().sum() > 0:
                tide_pre["khoa_tide_astro"] = tide_pre["khoa_tide_astro"].fillna(-99)
                print(f"khoa_buoyNtide.py_{site} {code} tide_pre 일부 결측")
                # logger(date, f"khoa_buoyNtide.py_{site} {code} tide_pre 일부 결측")
            tide_pre["khoa_tide"] = np.NaN
            tide_pre["source"] = "khoa_tide_astro"
            tide_pre["site"] = code

            input_tide_astro = pd.DataFrame()
            input_tide_astro["timestamp"] = tide_pre["timestamp"]
            input_tide_astro["source"] = tide_pre["source"]
            input_tide_astro["obs_post_id"] = code
            input_tide_astro["item_code"] = "khoa_tide_astro"
            input_tide_astro["value"] = tide_pre["khoa_tide_astro"]
            # print(input_tide_astro)
            # input_tide_astro.to_sql(
            #     "twh_input", dbConnection1, if_exists="append", index=False
            # )
            upsert_dataframe_to_db(input_tide_astro, "twh_input", dbConnection1)

        except KeyError:
            print(f"khoa_buoyNtide.py_{site} {code} tide_pre 데이터 전체 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} {code} tide_pre 데이터 전체 결측")
            tide_pre = pd.DataFrame()
            tide_pre = pd.concat(
                [
                    tide_pre,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    date + "010000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
            tide_pre = pd.concat(
                [
                    tide_pre,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.datetime.strptime(
                                    tomorrow2 + "000000", "%Y%m%d%H%M%S"
                                )
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
            tide_pre = tide_pre.set_index("timestamp")
            tide_pre = tide_pre.resample(rule="H").last()
            tide_pre = tide_pre.reset_index().rename(columns={"index": "timestamp"})
            tide_pre["source"] = "khoa_tide_astro"
            tide_pre["site"] = code
            tide_pre["khoa_tide_astro"] = -99
            tide_pre["khoa_tide"] = np.NaN

            input_tide_astro = pd.DataFrame()
            input_tide_astro["timestamp"] = tide_pre["timestamp"]
            input_tide_astro["source"] = tide_pre["source"]
            input_tide_astro["obs_post_id"] = code
            input_tide_astro["item_code"] = "khoa_tide_astro"
            input_tide_astro["value"] = tide_pre["khoa_tide_astro"]
            # print(input_tide_astro)
            # input_tide_astro.to_sql(
            #     "twh_input", dbConnection1, if_exists="append", index=False
            # )
            upsert_dataframe_to_db(input_tide_astro, "twh_input", dbConnection1)

    print("khoa_buoyNtide.py done")


if __name__ == "__main__":
    generate_csv_khoa_buoyNtide(sys.argv[1])

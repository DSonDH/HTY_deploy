import sys
import json
import psycopg2
import datetime
import requests
import numpy as np
import pandas as pd

from utils import upsert_dataframe_to_db
from omegaconf import OmegaConf
from sqlalchemy import create_engine, text, REAL, insert, Table, MetaData


def generate_csv_khoa_buoyNtide_DL(cfg: OmegaConf):

    alchemyEngine1 = create_engine(
        f"postgresql+psycopg2://{cfg.user}:{cfg.password}@{cfg.host}:{cfg.port}/{cfg.dbname}"
    )

    try:
        # conn1 = psycopg2.connect(new_connection)
        # cur1 = conn1.cursor()
        dbConnection1 = alchemyEngine1.connect()
    except:
        print("khoa_buoyNtide.py_db connection failed")
        # logger(date, f"khoa_buoyNtide.py_db connection failed")
        exit()

    yesterday = cfg.str_yesterday
    today = cfg.str_date_ymd
    tomorrow = cfg.dates_pred[0]

    service_keys = cfg.service_keys["khoa_buoyNtide"]
    """
    조사원 조위관측소
    인천 DT_0001 >> tideObs
    장항 DT_0024 >> tideObs
    통영 DT_0014 >> tideObs
    조사원 해양관측부이
    통영 KG_0025 >> tidalBuWind, tidalBuAirPres, obsWaveHight
    """
    # obsWaveHight
    prefix = f"http://www.khoa.go.kr/api/oceangrid/obsWaveHight/search.do?ServiceKey={service_keys[0]}&ObsCode="
    targets = [cfg.data_resources[site]["khoa_buoyNtide"] for site in cfg.stations]
    targets = [item for item in targets if item is not None]
    stations = [site for site in cfg.stations if cfg.data_resources[site]["khoa_buoyNtide"] is not None]
    # 가정: 1 station에서 1개 target만 수집

    # 다음날 00시 포함하려면 lagging 기간 + 1일(오늘)것 해야함.
    days = sorted(cfg.dates_lagging + [cfg.str_date_ymdh])

    for station, target in zip(stations, targets):
        # 한 지점에서 여러 날 수집
        urls = [f"{prefix}{target}&Date={day[:-2]}&ResultType=json" for day in days]
        oWHs = []
        for url in urls:
            response = requests.get(url, timeout=30)
            content = json.loads(response.text)

            try:
                oWH = pd.DataFrame(content["result"]["data"])
                drop_index = []
                for i in range(len(oWH)):
                    # 10분간격 아닌 자료 제거
                    if oWH["record_time"].iloc[i][-2:] != "00":
                        drop_index.append(i)
                    # 초 추가
                    oWH["record_time"].iloc[i] = oWH["record_time"].iloc[i] + ":00"
                oWH.drop(drop_index, inplace=True)
                oWH.rename(columns={"record_time": "timestamp"}, inplace=True)
                oWH.rename(columns={"wave_height": "khoa_wh"}, inplace=True)
                oWH = oWH[["timestamp", "khoa_wh"]]
                oWH["timestamp"] = pd.to_datetime(oWH["timestamp"])
                oWH = oWH.set_index("timestamp")
                oWH.sort_index(inplace=True)
                oWH = oWH.resample(rule="H").last()
                oWH["khoa_wh"] = oWH["khoa_wh"].astype("float")
                oWH["khoa_wh"] = oWH["khoa_wh"].interpolate()
            except (
                KeyError
            ):  # except KeyError:라고 하면 어디서 KeyError가 발생했는지 알 수 없음
                # 다만, 경험에 의해서 dataframe에 원하는 키가 없으면 발생할 것임.
                print(f"KeyError @ khoa_buoyNtide.py {station} wave height api")
                indices = pd.date_range(
                    # hour는 없어야함
                    start=pd.to_datetime(days[0][:-2], format="%Y%m%d"),
                    end=pd.to_datetime(days[-1], format="%Y%m%d%H"),
                    freq="H",
                )
                oWH = pd.DataFrame(index=indices)
                oWH["khoa_wh"] = -99

            oWHs.append(oWH)

        oWH = pd.concat(oWHs, axis=0)
        oWH.sort_index(inplace=True)

        # drop future times
        to_drop = oWH.index > pd.to_datetime(cfg.str_date_ymdh, format="%Y%m%d%H")
        oWH = oWH.drop(oWH[to_drop].index)
        oWH.rename(columns={"khoa_wh": "value"}, inplace=True)

        # 다 합치고 난 뒤 체크
        if oWH["value"].isna().any():
            oWH["value"].fillna(-99, inplace=True)
            print(f"khoa_buoyNtide.py_{station} wave height api 일부 결측")
            # logger(date, f"khoa_buoyNtide.py_{site} wave height api 일부 결측")

        oWH["item_code"] = "khoa_wh"
        oWH["source"] = "khoa_wh"
        oWH["obs_post_id"] = cfg.post_id[station]
        oWH.reset_index(inplace=True)

        # save to db
        upsert_dataframe_to_db(oWH, cfg.input_table_name, dbConnection1)




    여기서부터 고치면 됨
    ㄴㅇㄹ
    ㅇㄹ
    ㄴㅇㄹ
    ㄴ
    

    # tidalBuWind
    url = f"http://www.khoa.go.kr/api/oceangrid/tidalBuWind/search.do?ServiceKey={service_keys[0]}&ObsCode=KG_0025&Date={yesterday}&ResultType=json"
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
                                    yesterday + "010000", "%Y%m%d%H%M%S"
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
                                    today + "000000", "%Y%m%d%H%M%S"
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
        # input_tWS.to_sql(cfg.input_table_name, dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tWS, cfg.input_table_name, dbConnection1)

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
                            datetime.datetime.strptime(
                                yesterday + "010000", "%Y%m%d%H%M%S"
                            )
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
                            datetime.datetime.strptime(today + "000000", "%Y%m%d%H%M%S")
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
        # input_tWS.to_sql(cfg.input_table_name, dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tWS, cfg.input_table_name, dbConnection1)

    # tidalBuAirPres
    url = f"http://www.khoa.go.kr/api/oceangrid/tidalBuAirPres/search.do?ServiceKey={service_keys[0]}&ObsCode=KG_0025&Date={yesterday}&ResultType=json"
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
                                    yesterday + "010000", "%Y%m%d%H%M%S"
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
                                    today + "000000", "%Y%m%d%H%M%S"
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
        # input_tAP.to_sql(cfg.input_table_name, dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tAP, cfg.input_table_name, dbConnection1)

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
                            datetime.datetime.strptime(
                                yesterday + "010000", "%Y%m%d%H%M%S"
                            )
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
                            datetime.datetime.strptime(today + "000000", "%Y%m%d%H%M%S")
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
        # input_tAP.to_sql(cfg.input_table_name, dbConnection1, if_exists="append", index=False)
        upsert_dataframe_to_db(input_tAP, cfg.input_table_name, dbConnection1)

    # tideObs
    obsCode = list(cfg.post_id.values())
    for code in obsCode:
        url = f"http://www.khoa.go.kr/api/oceangrid/tideObs/search.do?ServiceKey={service_keys[1]}&ObsCode={code}&Date={yesterday}&ResultType=json"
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
                                        yesterday + "010000", "%Y%m%d%H%M%S"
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
                                        today + "000000", "%Y%m%d%H%M%S"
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
            #     cfg.input_table_name, dbConnection1, if_exists="append", index=False
            # )
            upsert_dataframe_to_db(input_tide, cfg.input_table_name, dbConnection1)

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
                                    yesterday + "010000", "%Y%m%d%H%M%S"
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
                                    today + "000000", "%Y%m%d%H%M%S"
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
                cfg.input_table_name, dbConnection1, if_exists="append", index=False
            )
            upsert_dataframe_to_db(input_tide, cfg.input_table_name, dbConnection1)

    # tideObsPre
    for code in obsCode:
        url = f"http://www.khoa.go.kr/api/oceangrid/tideObsPre/search.do?ServiceKey={service_keys[1]}&ObsCode={code}&Date={yesterday}&ResultType=json"
        url2 = f"http://www.khoa.go.kr/api/oceangrid/tideObsPre/search.do?ServiceKey={service_keys[1]}&ObsCode={code}&Date={today}&ResultType=json"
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
                                        yesterday + "010000", "%Y%m%d%H%M%S"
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
                                        tomorrow + "000000", "%Y%m%d%H%M%S"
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
            #     cfg.input_table_name, dbConnection1, if_exists="append", index=False
            # )
            upsert_dataframe_to_db(
                input_tide_astro, cfg.input_table_name, dbConnection1
            )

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
                                    yesterday + "010000", "%Y%m%d%H%M%S"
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
                                    tomorrow + "000000", "%Y%m%d%H%M%S"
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
            #     cfg.input_table_name, dbConnection1, if_exists="append", index=False
            # )
            upsert_dataframe_to_db(
                input_tide_astro, cfg.input_table_name, dbConnection1
            )

    print("khoa_buoyNtide.py done")


if __name__ == "__main__":
    generate_csv_khoa_buoyNtide_DL(sys.argv[1])

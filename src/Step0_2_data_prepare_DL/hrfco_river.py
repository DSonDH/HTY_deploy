# https://youngwonhan-family.tistory.com/entry/%EC%A0%84%EC%9E%90%EA%B3%B5%EC%8B%9C-Open-API-%ED%99%9C%EC%9A%A96-pandas-%EA%B8%B0%EC%B4%88-%EC%9E%AC%EB%AC%B4%EC%A0%9C%ED%91%9C-json-%EB%8D%B0%EC%9D%B4%ED%84%B0%EB%A5%BC-pandas-DataFrame%EC%9C%BC%EB%A1%9C-%EB%B3%80%ED%99%98
# https://www.hrfco.go.kr/web/openapiPage/openApi.do
# -*- coding: utf-8 -*-
"""
Created on Fri Jul  7 13:12:10 2023

@author: jh
@modified: cmk
"""

"""
1시간 간격 정보제공

수문현황정보_댐정보\수위편(2021)\4장_수위편\4.2_수위관측소일람표\4.2.1.수위일람표_환경부(2021).xls,
 4.2.2.수위관측소 일람표_한국수자원공사(2021)_수정.xls에서 강 ID확인 가능
"""
import sys
import urllib3
import requests
import psycopg2
import pandas as pd

# from utils import logger
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text, REAL

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def generate_csv_hrfco_river_DL(date: str):
    log_date = date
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
        print(f"hrfco_river.py_{date} connection failed")
        # logger(log_date,f"hrfco_river.py_{date} connection failed")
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

    # service_key= 'ACD8F7AC-A79D-4361-B8F7-05AD1411FAC5'
    service_key = "9DD29A7D-70D2-43C8-8993-38E9859892B3"
    id_1 = 3014670  # 서천군(옥포리)-3014670,청양군(백제보상)-3012662
    id_2 = 3012662

    try:
        # 기간
        end_date = datetime.strptime(date, "%Y%m%d") + timedelta(days=1)
        end_date = datetime.strftime(end_date, "%Y%m%d")
        end_date = end_date + "0000"
        # end_date = date+'2300'#202310122300
        start_date = date + "0100"  # 202310110000
        url = f"https://api.hrfco.go.kr/{service_key}/waterlevel/list/1H/{id_1}/{start_date}/{end_date}.JSON"
        response = requests.get(url, verify=False, timeout=10)
        data_json = response.json()
        content = data_json["content"]
        df = pd.DataFrame(content)
        col_name = ["지점코드", "시간", "수위1", "유량", ""]
        df.columns = col_name
        df = df[["시간", "지점코드", "수위1"]]
        for i in range(len(df)):
            df.iloc[i, 0] = df.iloc[i, 0] + "00"
        df["시간"] = pd.to_datetime(df["시간"])
        result = df.sort_values("시간")
        result["source"] = "5"

        url2 = f"https://api.hrfco.go.kr/{service_key}/waterlevel/list/1H/{id_2}/{start_date}/{end_date}.JSON"
        response2 = requests.get(url2, verify=False, timeout=10)
        data_json2 = response2.json()
        content2 = data_json2["content"]
        df2 = pd.DataFrame(content2)
        col_name2 = ["지점코드", "시간", "수위2", "유량", ""]
        df2.columns = col_name2
        df2 = df2[["시간", "지점코드", "수위2"]]
        for i in range(len(df2)):
            df2.iloc[i, 0] = df2.iloc[i, 0] + "00"
        df2["시간"] = pd.to_datetime(df2["시간"])
        result2 = df2.sort_values("시간")

        # result.rename(columns={'시간':'timestamp'},inplace=True)
        # result.rename(columns={'지점코드':'site'},inplace=True)
        # result.rename(columns={'수위':'timestamp'},inplace=True)

        tot = pd.merge(result, result2, on="시간")
        tot["site"] = tot["지점코드_x"] + "_" + tot["지점코드_y"]
        tot.drop("지점코드_x", axis=1, inplace=True)
        tot.drop("지점코드_y", axis=1, inplace=True)
        tot.rename(columns={"시간": "timestamp"}, inplace=True)
        tot.rename(columns={"수위1": "river1"}, inplace=True)
        tot.rename(columns={"수위2": "river2"}, inplace=True)
        tot = tot[["timestamp", "source", "site", "river1", "river2"]]
        # print(tot)
        tot["timestamp"] = pd.to_datetime(tot["timestamp"])
        tot.reset_index(inplace=True, drop=True)
        if tot.loc[0, ["timestamp"]].values[0].strftime("%H") != "01":
            tot = pd.concat(
                [
                    tot,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.strptime(start_date + "00", "%Y%m%d%H%M%S")
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        if tot.loc[len(tot) - 1, ["timestamp"]].values[0].strftime("%H") != "00":
            tot = pd.concat(
                [
                    tot,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.strptime(end_date + "00", "%Y%m%d%H%M%S")
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        tot.sort_values("timestamp", inplace=True)
        tot = tot.set_index("timestamp")
        tot = tot.resample(rule="H").last()
        if (tot["river1"] == " ").any() or (tot["river2"] == " ").any():
            print(f"hrfco_river.py_{date} 데이터 일부 결측")
            # logger(log_date,f'hrfco_river.py_{date} 데이터 일부 결측')
            tot["river1"].replace(" ", -99, inplace=True)
            tot["river2"].replace(" ", -99, inplace=True)
        tot["river1"] = tot["river1"].astype("float")
        tot["river2"] = tot["river2"].astype("float")

        tot["site"] = tot["site"].fillna(tot["site"].values[0])
        tot["river1"] = tot["river1"].interpolate()
        tot["river2"] = tot["river2"].interpolate()

        tot = tot.reset_index().rename(columns={"index": "timestamp"})

        tot["source"] = "hrfco_river"
        tot.rename(columns={"river1": "hrfco_river1"}, inplace=True)
        tot.rename(columns={"river2": "hrfco_river2"}, inplace=True)

        if tot.loc[0, ["timestamp"]].values[0].strftime("%H") != "01":
            tot = pd.concat(
                [
                    tot,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.strptime(start_date + "00", "%Y%m%d%H%M%S")
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        if tot.loc[len(tot) - 1, ["timestamp"]].values[0].strftime("%H") != "00":
            tot = pd.concat(
                [
                    tot,
                    pd.DataFrame(
                        {
                            "timestamp": [
                                datetime.strptime(end_date + "00", "%Y%m%d%H%M%S")
                            ]
                        }
                    ),
                ],
                axis=0,
                ignore_index=True,
            )
        tot.sort_values("timestamp", inplace=True)
        tot = tot.set_index("timestamp")
        tot = tot.resample(rule="H").last()
        tot = tot.reset_index().rename(columns={"index": "timestamp"})

        # tot.to_sql('twh_inputs',dbConnection,if_exists="append",index=False)
        tot1 = pd.DataFrame()
        tot2 = pd.DataFrame()
        tot1["timestamp"] = tot["timestamp"]
        tot1["source"] = tot["source"]
        tot1["value"] = tot["hrfco_river1"]
        tot1["obs_post_id"] = "3014670"
        tot1["item_code"] = "hrfco_river1"
        tot2["timestamp"] = tot["timestamp"]
        tot2["source"] = tot["source"]
        tot2["value"] = tot["hrfco_river2"]
        tot2["obs_post_id"] = "3012662"
        tot2["item_code"] = "hrfco_river2"
        # print(tot1)
        # print(tot2)
        # tot1.to_sql('twh_input',dbConnection,if_exists="append",index=False)
        # tot2.to_sql('twh_input',dbConnection,if_exists="append",index=False)
        upsert_dataframe_to_db_DL(tot1, "twh_input", dbConnection)
        upsert_dataframe_to_db_DL(tot2, "twh_input", dbConnection)
    except:
        print(f"hrfco_river.py_{date} 데이터 전체 결측")
        # logger(log_date,f'hrfco_river.py_{date} 데이터 전체 결측')
        tot = pd.DataFrame()
        tot = pd.concat(
            [
                tot,
                pd.DataFrame(
                    {
                        "timestamp": [
                            datetime.strptime(start_date + "00", "%Y%m%d%H%M%S")
                        ]
                    }
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        tot = pd.concat(
            [
                tot,
                pd.DataFrame(
                    {"timestamp": [datetime.strptime(end_date + "00", "%Y%m%d%H%M%S")]}
                ),
            ],
            axis=0,
            ignore_index=True,
        )
        tot.sort_values("timestamp", inplace=True)
        tot = tot.set_index("timestamp")
        tot = tot.resample(rule="H").last()
        tot["source"] = "hrfco_river"
        tot["site"] = str(id_1) + "_" + str(id_2)
        tot["hrfco_river1"] = -99
        tot["hrfco_river2"] = -99
        tot = tot.reset_index().rename(columns={"index": "timestamp"})

        tot1 = pd.DataFrame()
        tot2 = pd.DataFrame()
        tot1["timestamp"] = tot["timestamp"]
        tot1["source"] = tot["source"]
        tot1["value"] = tot["hrfco_river1"]
        tot1["obs_post_id"] = "3014670"
        tot1["item_code"] = "hrfco_river1"
        tot2["timestamp"] = tot["timestamp"]
        tot2["source"] = tot["source"]
        tot2["value"] = tot["hrfco_river2"]
        tot2["obs_post_id"] = "3012662"
        tot2["item_code"] = "hrfco_river2"
        print(tot1)
        print(tot2)
        # tot1.to_sql('twh_input',dbConnection,if_exists="append",index=False)
        # tot2.to_sql('twh_input',dbConnection,if_exists="append",index=False)
        upsert_dataframe_to_db_DL(tot1, "twh_input", dbConnection)
        upsert_dataframe_to_db_DL(tot2, "twh_input", dbConnection)


if __name__ == "__main__":
    generate_csv_hrfco_river_DL(sys.argv[1])

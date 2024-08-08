from utils import logger
from omegaconf import OmegaConf
from sqlalchemy import create_engine
from Step0_data_prepare.management import drop_table1, generate_all_data
from Step0_data_prepare.load_from_db import load_from_db
from Step1_preprocess_and_predict.get_TWH_via_predAndRep import run_step1_allPort
from Step2_calcSHAP.pipeline_SHAP import shap_to_db

import os
import joblib
import pathlib
import psycopg2
import datetime
import subprocess
import pandas as pd


def save_to_outputDB(cfg: OmegaConf):
    # new_connection1 = (
    #     f"dbname={cfg.dbname} user={cfg.user} host={cfg.host_product} "
    #     + f"password={cfg.password} port={cfg.port}"
    # )
    alchemyEngine = create_engine(
        f"postgresql+psycopg2://{cfg.user}:{cfg.password}@{cfg.host_product}:{cfg.port}/{cfg.dbname}"
    )
    try:
        dbConnection = alchemyEngine.connect()
    except:
        logger("20240122", "main.py -> output DB connection failed!")

    # 날짜 설정
    today = cfg.str_time_ymd
    tomorrow = datetime.datetime.strptime(today, "%Y%m%d") + datetime.timedelta(days=1)
    tomorrow = datetime.datetime.strftime(tomorrow, "%Y%m%d")
    day_aft_tmr = datetime.datetime.strptime(today, "%Y%m%d") + datetime.timedelta(days=2)
    day_aft_tmr = datetime.datetime.strftime(day_aft_tmr, "%Y%m%d")
    index = pd.date_range(f"{tomorrow} 010000", f"{day_aft_tmr} 000000", freq="1H")

    # dummy data of TWH, SHAP FIXME:
    for station in ["incheon", "janghang", "tongyeong"]:
        twh_path = f"{pathlib.Path(os.path.abspath('.'))}/save/meta/{cfg.str_time_ymd}/{station}_24pred_TWH.csv"
        # twh_path = f"{pathlib.Path(os.path.abspath('.')).parent}/save/meta/{cfg.str_time_ymd}/{station}_24pred_TWH.csv"

        twh_fromAI = pd.read_csv(twh_path, index_col="timestamp")
        twh_fromAI.drop(columns=["Unnamed: 0"], inplace=True)
        # twh_fromAI = joblib.load(twh_path)
        twh = twh_fromAI.values.tolist()[0]

        if station == "incheon":
            st = "DT_0001"
        elif station == "janghang":
            st = "DT_0024"
        elif station == "tongyeong":
            st = "DT_0014"

        data_twh = [[st, "TWH", twh[i], index[i]] for i in range(24)]
        df_twh = pd.DataFrame(
            index=index,
            data=data_twh,
            columns=["obs_post_id", "item_code", "value", "timestamp"],
        )
        df_twh.to_sql("twh_outputs", dbConnection, if_exists="append", index=False)


def get_value_from_db(pgdb, kwd: str, kwd2: str, post_id: str) -> pd.DataFrame:
    output = pd.read_sql(
        f"select timestamp, value from {kwd} where {kwd2} and obs_post_id='{post_id}'",
        pgdb,
    )
    output.set_index("timestamp", inplace=True)  # 과거~현재 자료
    return output


def main(date_yesterday: str):
    """deploy main code
    새벽 00시 10분에 모델 돌리기 시작하기로 함.

    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB
    """
    root_dir = pathlib.Path(os.path.abspath("."))  # .parent  # deploy path
    # root_dir = pathlib.Path(os.path.abspath(".")).parent  # deploy path

    cfg_base = OmegaConf.load(f"{root_dir}/conf/config.yaml")

    cfg_base.str_time_ymd = f"{date_yesterday[:8]}"
    cfg_base.root_dir = root_dir

    # ==========================================================================
    # get input data from Step0

    # 전날 input, output table 초기화
    drop_table1()  # input table 초기화

    # drop_table2() # output table 초기화

    # api, 수치모델 자료 --> input table
    generate_all_data(date_yesterday)

    load_from_db(f"{date_yesterday}00")
    # input table --> meta
    # try:
    #     subprocess.run(
    #         [
    #             "python",
    #             f"{cfg_base.root_dir}/src/Step0_data_prepare/load_from_db.py",
    #             f"{date}00",
    #         ],
    #         stderr=subprocess.STDOUT,
    #     )
    # except subprocess.CalledProcessError as e:
    #     raise RuntimeError(
    #         "command '{}' return with error (code {}): {}".format(
    #             e.cmd, e.returncode, e.output
    #         )
    #     )

    # get TWH prediction results from Step1
    run_step1_allPort(cfg_base)

    # upload some results to outputDB
    save_to_outputDB(cfg_base)

    # get SHAP results from Step2 and save to the DB
    shap_to_db(date_yesterday)

    # TODO:FIXME:
    # load_from_DB에서 .replace 부분을 살펴보면, 수치모델있으면 대체하고, 없으면 -99로 채워넣음
    # FIXME: shap_rain을 계산에서 뺐음. 올해는 다시 집어넣기

    pgdb = psycopg2.connect(
        database="tWH", user="cmk", password="ust21", host="192.168.121.234", port=5432
    )

    sts = ["incheon", "janghang", "tongyeong"]
    list_df_allSite = []
    for st in sts:
        if st == "incheon":
            post_id = "DT_0001"
        elif st == "janghang":
            post_id = "DT_0024"
        elif st == "tongyeong":
            post_id = "DT_0014"

        # 실측조위 기록
        # 인공지능 예측 기록
        # 예측조위 기록
        # SHAP 기록
        # 항 별로 한 csv파일에 기록

        date_today = pd.Timedelta(1, unit="D") + pd.Timestamp(date_yesterday)
        idx_time_past = pd.date_range(
            date_yesterday, periods=25, freq="H", inclusive="right"
        )
        idx_time_future = pd.date_range(
            date_today, periods=25, freq="H", inclusive="right"
        )

        # 과거 실측조위
        tide_obs = get_value_from_db(pgdb, "twh_input", "source='khoa_tide'", post_id)
        tide_obs.loc[idx_time_past].drop_duplicates()  # 과거~현재 자료
        tide_obs = tide_obs.loc[~tide_obs.index.duplicated(keep="last")]  # !!! keep last해야지 마지막에 제대로 수정한 값을 가져올 수 있음

        # 인공지능 모델
        tide_AI = get_value_from_db(pgdb, "twh_outputs", "item_code='TWH'", post_id)
        tide_AI = tide_AI.loc[idx_time_future]  # 미래자료
        tide_AI = tide_AI.loc[~tide_AI.index.duplicated(keep="last")]
        tide_AI.rename(columns={"value": "tide_AI"}, inplace=True)

        # 예측조위
        tide_astro = get_value_from_db(
            pgdb, "twh_input", "source='khoa_tide_astro'", post_id
        )
        tide_astro = tide_astro.loc[idx_time_future]
        tide_astro = tide_astro.loc[~tide_astro.index.duplicated(keep="last")]
        tide_astro.rename(columns={"value": "tide_astro"}, inplace=True)
        # FIXME: twh_input, twh_inputs 구분이 필요없을거같은데 ?
        # SHAP
        shap_ws = get_value_from_db(
            pgdb, "twh_outputs", "item_code='SHAP_WIND_SPED'", post_id
        )
        shap_ws = shap_ws.loc[idx_time_future]
        shap_ws = shap_ws.loc[~shap_ws.index.duplicated(keep="last")]
        shap_ws = shap_ws.rename(columns={"value": "shap_ws"})

        shap_ap = get_value_from_db(
            pgdb, "twh_outputs", "item_code='SHAP_AIR_PRES'", post_id
        )
        shap_ap = shap_ap.loc[idx_time_future]
        shap_ap = shap_ap.loc[~shap_ap.index.duplicated(keep="last")]
        shap_ap = shap_ap.rename(columns={"value": "shap_ap"})

        shap_wh = get_value_from_db(
            pgdb, "twh_outputs", "item_code='SHAP_WAVE_HEIGHT'", post_id
        )
        shap_wh = shap_wh.loc[idx_time_future]
        shap_wh = shap_wh.loc[~shap_wh.index.duplicated(keep="last")]
        shap_wh = shap_wh.rename(columns={"value": "shap_wh"})

        shap_river = get_value_from_db(
            pgdb, "twh_outputs", "item_code='SHAP_RIVER'", post_id
        )
        shap_river = shap_river.loc[idx_time_future]
        shap_river = shap_river.loc[~shap_river.index.duplicated(keep="last")]
        shap_river = shap_river.rename(columns={"value": "shap_river"})

        shap_typhoon = get_value_from_db(
            pgdb, "twh_outputs", "item_code='SHAP_TYPHOON'", post_id
        )
        shap_typhoon = shap_typhoon.loc[idx_time_future]
        shap_typhoon = shap_typhoon.loc[~shap_typhoon.index.duplicated(keep="last")]
        shap_typhoon = shap_typhoon.rename(columns={"value": "shap_typhoon"})

        df_output = pd.DataFrame()
        df_output["tide_obs"] = tide_obs["value"]
        df_output = pd.concat([df_output, tide_AI], axis=1)
        df_output = pd.concat([df_output, tide_astro], axis=1)
        df_output = pd.concat([df_output, shap_ws], axis=1)
        df_output = pd.concat([df_output, shap_ap], axis=1)
        df_output = pd.concat([df_output, shap_wh], axis=1)
        df_output = pd.concat([df_output, shap_river], axis=1)
        df_output = pd.concat([df_output, shap_typhoon], axis=1)

        list_df_allSite.append(df_output)

    return list_df_allSite



def main_debug(date_yesterday: str):
    """deploy main code
    새벽 00시 10분에 모델 돌리기 시작하기로 함.

    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB
    """
    root_dir = pathlib.Path(os.path.abspath("."))  # .parent  # deploy path
    # root_dir = pathlib.Path(os.path.abspath(".")).parent  # deploy path

    cfg_base = OmegaConf.load(f"{root_dir}/conf/config.yaml")

    cfg_base.str_time_ymd = f"{date_yesterday[:8]}"
    cfg_base.root_dir = root_dir

    # ==========================================================================
    pgdb = psycopg2.connect(
        database="tWH", user="cmk", password="ust21", host="192.168.121.234", port=5432
    )

    sts = ["incheon", "janghang", "tongyeong"]
    list_df_allSite = []
    for st in sts:
        if st == "incheon":
            post_id = "DT_0001"
        elif st == "janghang":
            post_id = "DT_0024"
        elif st == "tongyeong":
            post_id = "DT_0014"

        date_today = pd.Timedelta(1, unit="D") + pd.Timestamp(date_yesterday)
        idx_time_future = pd.date_range(
            date_today, periods=25, freq="H", inclusive="right"
        )

        # 인공지능 모델
        tide_AI = get_value_from_db(pgdb, "twh_outputs", "item_code='TWH'", post_id)
        tide_AI = tide_AI.loc[idx_time_future]  # 미래자료
        tide_AI = tide_AI.loc[~tide_AI.index.duplicated(keep="last")]

        df_output = pd.DataFrame()
        df_output["tide_AI"] = tide_AI["value"]

        list_df_allSite.append(df_output)

    return list_df_allSite



if __name__ == "__main__":
    # yesterday = datetime.datetime.today() - datetime.timedelta(days=1)
    # yesterday = datetime.datetime.strftime(yesterday, "%Y%m%d")
    # main(yesterday)

    # """
    df_july_site1 = pd.DataFrame()
    df_july_site2 = pd.DataFrame()
    df_july_site3 = pd.DataFrame()

    dates_july = pd.date_range("20240729", periods=3, freq="D")  # period=32
    dates_july = [datetime.datetime.strftime(item, "%Y%m%d") for item in dates_july]
    for one_day in dates_july:
        df_one_day_site1, df_one_day_site2, df_one_day_site3 = main(one_day)
        df_july_site1 = df_july_site1.combine_first(df_one_day_site1)
        df_july_site2 = df_july_site2.combine_first(df_one_day_site2)
        df_july_site3 = df_july_site3.combine_first(df_one_day_site3)

    df_july_site1.reset_index(inplace=True)
    df_july_site1.rename(columns={"index": "timestamp"}, inplace=True)
    df_july_site2.reset_index(inplace=True)
    df_july_site2.rename(columns={"index": "timestamp"}, inplace=True)
    df_july_site3.reset_index(inplace=True)
    df_july_site3.rename(columns={"index": "timestamp"}, inplace=True)

    df_july_site1.to_csv("./df_july_incheon.csv", index=True)
    df_july_site2.to_csv("./df_july_janghang.csv", index=True)
    df_july_site3.to_csv("./df_july_tongyeong.csv", index=True)
    # """
    
    # # TODO: 모든날짜가 한 db에서 저장되는건 아닌가? 28일을 처리하면 1~27일은 사라지는듯?
    # # debug
    # df_july_site1 = pd.DataFrame()
    # df_july_site2 = pd.DataFrame()
    # df_july_site3 = pd.DataFrame()

    # dates_july = pd.date_range("20240630", periods=29, freq="D")  # period=32
    # dates_july = [datetime.datetime.strftime(item, "%Y%m%d") for item in dates_july]
    # for one_day in dates_july:
    #     df_one_day_site1, df_one_day_site2, df_one_day_site3 = main_debug(one_day)
    #     df_july_site1 = df_july_site1.combine_first(df_one_day_site1)
    #     df_july_site2 = df_july_site2.combine_first(df_one_day_site2)
    #     df_july_site3 = df_july_site3.combine_first(df_one_day_site3)

    # df_july_site1.reset_index(inplace=True)
    # df_july_site1.rename(columns={"index": "timestamp"}, inplace=True)
    # df_july_site2.reset_index(inplace=True)
    # df_july_site2.rename(columns={"index": "timestamp"}, inplace=True)
    # df_july_site3.reset_index(inplace=True)
    # df_july_site3.rename(columns={"index": "timestamp"}, inplace=True)

    # df_july_site1.to_csv("./df_aionly_july_incheon.csv", index=True)
    # df_july_site2.to_csv("./df_aionly_july_janghang.csv", index=True)
    # df_july_site3.to_csv("./df_aionly_july_tongyeong.csv", index=True)

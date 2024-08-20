from utils import logger
from omegaconf import OmegaConf
from Step0_data_prepare.management import drop_table1, drop_table2, generate_all_data
from Step0_data_prepare.load_from_db import load_from_db
from Step1_preprocess_and_predict.get_TWH_via_predAndRep import run_step1_allPort
from Step2_calcSHAP.pipeline_SHAP import shap_to_db
from sqlalchemy import create_engine, text, REAL

import datetime
import sys
import os
import pathlib
import psycopg2
import numpy as np
import pandas as pd


def get_value_from_db(pgdb, kwd: str, kwd2: str, post_id: str) -> pd.DataFrame:
    output = pd.read_sql(
        f"select timestamp, value from {kwd} where {kwd2} and obs_post_id='{post_id}'",
        pgdb,
    )
    output.set_index("timestamp", inplace=True)  # 과거~현재 자료
    return output


def main(date: str):

    # date_yesterday = input_date[:-2]
    """deploy main code
    지정된 date 기준으로 과거자료 api로 수집, ai모델 예측, shap 계산, 결과 저장

    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB
    """
    print(f"Processing for : {date}")
    date_today = pd.Timedelta(1, unit="D") + pd.Timestamp(date[:-2])

    # date_now_hh = pd.Timedelta(24, unit="H") + pd.Timestamp(date_yesterday[:-2])
    # date_now_hh = pd.Timedelta(1, unit="D") + datetime.datetime.strptime(date_yesterday, "%Y%m%d%H")
    # date_now_hh_str = date_now_hh.strftime("%Y%m%d%H")

    root_dir = pathlib.Path(os.path.abspath(".")).parent  # deploy path

    date_yesterday = pd.Timestamp(date[:-2]) - pd.Timedelta(1, unit="D")
    date_yesterday_str = date_yesterday.strftime("%Y%m%d")

    cfg = OmegaConf.load(f"{root_dir}/HTY_deploy/conf/config.yaml")
    cfg.str_yesterday = date_yesterday_str
    cfg.str_date_ymd = date[:-2]
    cfg.str_date_ymdh = date
    cfg.root_dir = root_dir

    # ==========================================================================

    # get input data from Step0

    # """
    # 전날 input, output table 초기화
    drop_table1()  # input table 초기화
    drop_table2()  # output table 초기화

    # api, 수치모델 자료 --> input table ========================================
    generate_all_data(cfg)  # 어제날짜를 입력
    # load_from_db(f"{date_today_str}00")  # 오늘날짜 입력 ======================

    load_from_db(f"{date}")  # 지금날짜,시간 입력 ======================
    # """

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

    # """
    # get TWH prediction results from Step1
    run_step1_allPort(cfg)  # 시간에 오늘날짜 넣어야함 ==========================

    # get SHAP results from Step2 and save to the DB ===========================
    # shap_to_db(cfg)

    # # TODO:FIXME:
    # # load_from_DB에서 .replace 부분을 살펴보면, 수치모델있으면 대체하고, 없으면 -99로 채워넣음
    # # FIXME: shap_rain을 계산에서 뺐음. 올해는 다시 집어넣기

    pgdb = psycopg2.connect(
        database=cfg.dbname,
        user=cfg.user,
        password=cfg.password,
        host=cfg.host,
        port=cfg.port,
    )

    for st in cfg.stations:
        if st == "incheon":
            post_id = "DT_0001"
        elif st == "janghang":
            post_id = "DT_0024"
        elif st == "tongyeong":
            post_id = "DT_0014"

        datetime = pd.to_datetime(date, format="%Y%m%d%H")
        idx_time_future = pd.date_range(
            datetime, periods=25, freq="H", inclusive="right"
        )

        datetime_past = datetime - pd.Timedelta(1, unit="D")
        idx_time_past = pd.date_range(
            datetime_past, periods=25, freq="H", inclusive="right"
        )

        # SELECT * FROM public.twh_outputs WHERE obs_post_id='DT_0001' AND item_code='TWH'
        # ORDER BY obs_post_id ASC, item_code ASC, "timestamp" ASC

        # 과거 실측조위
        tide_obs = get_value_from_db(pgdb, "twh_input", "source='khoa_tide'", post_id)
        tide_obs.loc[idx_time_past].drop_duplicates()  # 과거~현재 자료
        tide_obs = tide_obs.loc[~tide_obs.index.duplicated(keep="last")]
        # !!! keep last해야지 마지막에 제대로 수정한 값을 가져올 수 있음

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

        df_output = pd.DataFrame()
        df_output["tide_obs"] = tide_obs["value"]
        df_output = pd.concat([df_output, tide_AI], axis=1)
        df_output = pd.concat([df_output, tide_astro], axis=1)

        if not os.path.exists(f"save/output"):
            os.makedirs(f"save/output")

        # csv update (덮어쓰기)
        # if os.path.exists(f"save/output/{st}.csv"):
        #     df_origin = pd.read_csv(f"save/output/{st}.csv", index_col="timestamp")
        #     df_origin.index = pd.to_datetime(df_origin.index)

        #     for idx in df_output.index:
        #         if idx in df_origin.index:
        #             for col in df_output.columns:
        #                 if not pd.isna(df_output.loc[idx, col]):
        #                     df_origin.loc[idx, col] = df_output.loc[idx, col]
        #         else:
        #             df_origin.loc[idx] = df_output.loc[idx]
        # else:
        #     df_origin = df_output.copy(deep=True)

        df_origin = df_output.copy(deep=True)
        if not os.path.exists(f"save/output/{date}"):
            os.makedirs(f"save/output/{date}")
        
        df_origin.sort_index(inplace=True)
        df_origin.reset_index(inplace=True)
        df_origin.rename(columns={"index": "timestamp"}, inplace=True)
        df_origin.to_csv(f"save/output/{date}/{st}.csv", index=False)

        # ========== 복합재난 db에 총해수위 예측 결과 저장 ========== 
        user = "postgres"
        password = "Aq123456p"
        host_product = "192.168.10.23"
        dbname = "cdms"
        port = "50103"
        table_name = "songdo_aitide_hour"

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

        df_db = pd.DataFrame()
        df_db["obs_time"] = pd.to_datetime(df_origin["timestamp"])
        # df_db["obs_post_id"] = post_id
        df_db["ai_tide"] = df_origin["tide_AI"]
        df_db.replace(np.nan, -99, inplace=True)

        for index, row in df_db.iterrows():
            upsert_query = text(
                f"""
                INSERT INTO {table_name} (obs_time, ai_tide)
                VALUES (:obs_time, :ai_tide)
            """
                # ON CONFLICT (obs_time)
                # DO UPDATE SET ai_tide = EXCLUDED.ai_tide
                # WHERE EXCLUDED.ai_tide != -99;
            )

            dbConnection.execute(
                upsert_query,
                {
                    "obs_time": row["obs_time"],
                    # "obs_post_id": row["obs_post_id"],
                    "ai_tide": row["ai_tide"],
                },
            )
        dbConnection.commit()


if __name__ == "__main__":
    # yesterday = datetime.datetime.today() - datetime.timedelta(days=1)
    # yesterday = datetime.datetime.strftime(yesterday, "%Y%m%d")
    # main(yesterday)
    current_time = datetime.datetime.today()
    current_time_str = datetime.datetime.strftime(current_time, "%Y%m%d%H")
    main(current_time_str)

    """
    # print("python main.py <yyyymmddHH> 형태로 입력")

    if len(sys.argv) == 2:
        one_day = sys.argv[1]
        try:
            one_day = one_day[:10]
        except:
            print("시간이 yyyymmddHH 형식이 아닌 것 같습니다")
            exit()
    else:
        print("ERROR: 하나의 인자가 필요합니다")
        exit()
        # one_day = "2024081209"  # 기본값

    main(one_day)
    """

from utils import logger
from omegaconf import OmegaConf
from Step0_data_prepare_ML.management import (
    drop_table1_ML,
    drop_table2_ML,
    generate_all_data_ML,
)
from Step0_data_prepare_ML.load_from_db import load_from_db_ML

from Step0_2_data_prepare_DL.management import drop_table_DL, generate_all_data_DL
from Step0_2_data_prepare_DL.load_from_db import load_from_db_DL

from Step1_preprocess_and_predict_ML.get_TWH_via_predAndRep import run_step1_allPort_ML
from Step1_2_preprocess_and_predict_DL.get_TWH_DL import run_step1_allPort_DL
from Step2_2_calcSHAP_DL.pipeline_SHAP import shap_to_db_DL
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


def main(cfg: OmegaConf) -> None:

    # date_yesterday = input_date[:-2]
    """deploy main code
    지정된 date 기준으로 과거자료 api로 수집, ai모델 예측, shap 계산, 결과 저장
    하루치에 대해서 모든 항 한번에 수집하고 모델 예측함.
    """

    if cfg.run_DL:
        # 전날 input, output table 초기화
        new_connection = f"dbname={cfg.dbname} user={cfg.user} host={cfg.host} password={cfg.password} port={cfg.port}"
        cfg.new_connection = new_connection
        save_prefix = ""  # "_DL"
        err_log = []

        if cfg.remove_input_table:
            drop_table_DL(new_connection, cfg.input_table_name)  # input table 초기화
        if cfg.remove_output_table:
            drop_table_DL(new_connection, cfg.output_table_name)  # output table 초기화

        alchemyEngine = create_engine(
            f"postgresql+psycopg2://{cfg.user}:{cfg.password}@{cfg.host}:{cfg.port}/{cfg.dbname}"
        )
        try:
            # conn1 = psycopg2.connect(new_connection)
            # cur1 = conn1.cursor()
            dbConnection = alchemyEngine.connect()  # config파일에는 저장 못하는듯
        except:
            print("db connection failed")
            print("Program crashed!!!!")
            # logger(date, f"khoa_buoyNtide.py_db connection failed")
            return

        # api, 수치모델 자료 --> input table
        if cfg.do_api_download:
            # 한 번 원하는 기간 db로 받으면 off시킴
            e_l = generate_all_data_DL(cfg, dbConnection)
            err_log.extend(e_l)

        # make model input from db
        """설계노트 (240906)
            위 generate_all_data_DL 함수가 실행되서 모든자료가 db에 있다는 가정하에 
            도는 happy path만 가정한 코드. 그러나 긴 시간을 range로 잡아서 돌릴 때 
            매번 자료를 받아야하니깐 불편함. 받았던 자료를 다시 받을 필요는 없으니깐.
            그래서 다시 돌릴때는 위 코드 한줄을 주석처리하면 되는데, 
            그것보단 좀 더 정확히 원하는 자료가 db에있는지 검사**하고, 없으면
            비로소 api로 request하는게 올바른 동작이라고 봄.
            그러나 laod_from_db_DL에서 그런 검사를 안하고 있음. 항별로 for loop 돌기때문에
            load_from_db_DL을 분리하기도 조금 어려움.
            (load_from_db_DL에서 항별로 도는걸 포기하거나, generate_all_data_DL에서 항
            별로 각각 다운받도록 다시 구현하거나 둘 중 하나는 수정해야지 두 과정을
            합쳐서 위에서 말한 검사를 연계할 수 있을것 같음)

        ** 자료 검사의 의미
          - 맨 앞시간만 검사하는건 모든 시간이 존재하는지 검사하는 것 보다 빠르지만 부정확함
        뒤에 필요한 시간이 없을수도 있으니깐. 
          - 그렇다고 무조건 모든 시간을 검사하게되면 api로 애초에 안받아지는 자료가 
          있어서 그런건지, api request를 안해서 그런건지 알 방법이 지금은없음. 
          별도로 request history를 남겨서 log.txt같이 저장을 할 것인가?
        """

        e_l = load_from_db_DL(cfg)
        err_log.extend(e_l)

        # get TWH prediction results from Step1
        e_l = run_step1_allPort_DL(cfg, dbConnection)
        err_log.extend(e_l)

        # TODO:: dl 기반, 특히 MM기법을 사용하는 모델 shap 계산
        # FIXME: MM을 사용하면 내가 안만든 모듈의 코드를 하나 고쳐야 함.
        # get SHAP results from Step2 and save to the D
        # e_l = shap_to_db(cfg, dbConnection)
        # err_log.extend(e_l)

    else:
        err_log = []
        save_prefix = "_ML"

        # 전날 input, output table 초기화
        if cfg.remove_input_table:
            drop_table1_ML()  # input table 초기화

        if cfg.remove_output_table:
            drop_table2_ML()  # output table 초기화

        # api, 수치모델 자료 --> input table
        if cfg.do_api_download:
            generate_all_data_ML(cfg)

        # make model input from db
        load_from_db_ML(cfg)

        # get TWH prediction results from Step1
        run_step1_allPort_ML(cfg)

        # get SHAP results from Step2 and save to the D
        # shap_to_db(cfg)

    pgdb = psycopg2.connect(
        database=cfg.dbname,
        user=cfg.user,
        password=cfg.password,
        host=cfg.host,
        port=cfg.port,
    )

    for st in cfg.stations:
        post_id = cfg.data_resources[st]["tide_station"]
        datetime = pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M")

        if cfg.run_DL:
            pred_horizontal = cfg.deeplearning_predHorizontal_date
            lagging_points = cfg.deeplearning_lagging_date * 24  # FIXME:
        else:
            pred_horizontal = 1
            lagging_points = 6

        idx_time_future = pd.date_range(
            datetime,
            periods=(24 * pred_horizontal + 1),  # FIXME: 24 hardcoding
            freq=cfg.granularity,
            inclusive="right",
        )

        datetime_past = datetime - pd.Timedelta(cfg.granularity) * lagging_points
        idx_time_past2future = pd.date_range(
            datetime_past,
            cfg.dates_pred[pred_horizontal - 1],
            freq=cfg.granularity,
            inclusive="both",
        )

        # SELECT * FROM public.twh_outputs WHERE obs_post_id='DT_0001' AND item_code='TWH'
        # ORDER BY obs_post_id ASC, item_code ASC, "timestamp" ASC

        # 실측조위
        tide_obs = get_value_from_db(pgdb, "twh_input", "source='khoa_tide'", post_id)
        tide_obs = tide_obs.reindex(idx_time_past2future)
        tide_obs = tide_obs.loc[idx_time_past2future].drop_duplicates()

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

        err_log_str = "///".join(err_log)

        df_new = pd.DataFrame()
        df_new["tide_obs"] = tide_obs["value"]
        df_new = pd.concat([df_new, tide_AI], axis=1)
        df_new = pd.concat([df_new, tide_astro], axis=1)
        df_new.loc[cfg.str_date_ymdhm, "err_log"] = err_log_str

        if not os.path.exists(f"save/output"):
            os.makedirs(f"save/output")

        if not cfg.is_fieldWork:
            # csv update (덮어쓰기)
            if os.path.exists(f"save/output/{st}{save_prefix}.csv"):
                df_origin = pd.read_csv(
                    f"save/output/{st}{save_prefix}.csv", index_col="timestamp"
                )
                df_origin.index = pd.to_datetime(df_origin.index)

                for idx in df_new.index:
                    if idx in df_origin.index:
                        for col in df_new.columns:
                            if not pd.isna(df_new.loc[idx, col]):
                                df_origin.loc[idx, col] = df_new.loc[idx, col]
                    else:
                        df_origin.loc[idx] = df_new.loc[idx]
            else:
                df_origin = df_new.copy(deep=True)

            df_origin.tide_AI = df_origin.tide_AI.round(1)
            df_origin.tide_astro = df_origin.tide_astro.round(1)
            dir_path = f"save/output"
        else:
            df_origin = df_new.copy(deep=True)
            df_origin.tide_AI = df_origin.tide_AI.round(0)
            df_origin.tide_AI = df_origin.tide_AI.astype(pd.Int32Dtype())
            dir_path = f"save/output/{cfg.str_date_ymdhm}"

        if not os.path.exists(dir_path):
            os.makedirs(dir_path)

        df_origin.sort_index(inplace=True)
        df_origin.reset_index(inplace=True)
        df_origin.rename(columns={"index": "timestamp"}, inplace=True)
        df_origin.to_csv(f"{dir_path}/{st}{save_prefix}.csv", index=False)

        # 25년도에 안쓰면 지우기
        # # ========== 복합재난 db에 총해수위 예측 결과 저장 ==========
        # if cfg.is_fieldWork:
        #     # FIXME 여기서 예외처리 flag받아서, 반환한 뒤에, main함수 다시 실행하도록 수정
        #     user = "postgres"
        #     password = "Aq123456p"
        #     host_product = "192.168.10.23"
        #     dbname = "cdms"
        #     port = "50103"
        #     table_name = "songdo_aitide_hour"

        #     alchemyEngine = create_engine(
        #         "postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}".format(
        #             dbname=dbname,
        #             user=user,
        #             host=host_product,
        #             password=password,
        #             port=port,
        #             table_nm=table_name,
        #         )
        #     )
        #     dbConnection = alchemyEngine.connect()

        #     df_origin_future = df_origin.loc[df_origin["timestamp"] > datetime]

        #     df_db = pd.DataFrame()
        #     df_db["PK"] = pd.to_datetime(df_origin_future["timestamp"])
        #     # df_db["obs_post_id"] = post_id
        #     df_db["ai_tide"] = df_origin_future["tide_AI"]
        #     df_db.replace(np.nan, -99, inplace=True)

        #     for index, row in df_db.iterrows():
        #         upsert_query = text(
        #             f"""
        #             INSERT INTO {table_name} (PK, ai_tide)
        #             VALUES (:PK, :ai_tide)
        #         """
        #             # ON CONFLICT (PK)
        #             # DO UPDATE SET ai_tide = EXCLUDED.ai_tide
        #             # WHERE EXCLUDED.ai_tide != -99;
        #         )

        #         dbConnection.execute(
        #             upsert_query,
        #             {
        #                 "PK": row["PK"],
        #                 # "obs_post_id": row["obs_post_id"],
        #                 "ai_tide": row["ai_tide"],
        #             },
        #         )
        #     dbConnection.commit()


if __name__ == "__main__":
    root_dir = pathlib.Path(os.path.abspath(".")).parent  # deploy path
    cfg = OmegaConf.load(f"{root_dir}/HTY_deploy/conf/config.yaml")
    cfg.root_dir = root_dir

    times_to_process = []

    cfg.pred_horizon = (
        cfg.pred_horizon["ML"] if not cfg.run_DL else cfg.pred_horizon["DL"]
    )

    if cfg.is_fieldWork:
        # 현재시간 직접 구하기
        current_time = datetime.datetime.today()
        current_time_str = datetime.datetime.strftime(current_time, "%Y%m%d%H%M")
        times_to_process.append(current_time_str)
        cfg.stations = cfg.station_list["fieldWork"]
    else:
        cfg.stations = cfg.station_list["non_fieldWork"]

        # input argument로 직접 날짜 제공받기
        # print("python main.py <yyyymmddHH> 형태로 입력")
        if len(sys.argv) == 2:
            current_time_str = sys.argv[1]
            try:
                current_time_str = current_time_str[:12]
                times_to_process.append(current_time_str)
            except:
                print("시간이 yyyymmddHHMM 형식이 아닌 것 같습니다")
                exit()
        else:
            if cfg.toi is None:
                print("ERROR: 하나의 인자가 필요합니다")
                exit()

            if isinstance(cfg.toi, str) and "range" in cfg.toi:
                assert len(cfg.toi.split(",")) == 3, "start, end, interval로 나눠야함"
                assert len(cfg.toi.split()) == 1, "blank가 있으면 안됨!"

                # decode range into list
                start_time = pd.to_datetime(
                    cfg.toi.split(",")[0].split("(")[1], format="%Y%m%d%H%M"
                )
                end_time = pd.to_datetime(cfg.toi.split(",")[1], format="%Y%m%d%H%M")
                interval = cfg.toi.split(",")[2][:-1]
                times_decoded = pd.date_range(start_time, end_time, freq=interval)

                for time in times_decoded:
                    times_to_process.append(time.strftime("%Y%m%d%H%M"))

            else:
                times_to_process.append(str(cfg.toi))

    for current_time_str in times_to_process:
        print(f"\nProcessing for : {current_time_str}")

        current_time = pd.to_datetime(current_time_str, format="%Y%m%d%H%M")
        # 아무리 분단위라도,데이터 수집 시점은 1일단위로 하는게 맞는거 같음.
        # FIXME: 그렇게되면, 데이터수집 기준시간이랑, 모델 예측기준 시간이랑의 괴리가 생김
        # 따라서 변수를 따로 세팅해야함

        if cfg.run_DL:
            dates_lagging = []
            for i in range(1, cfg.deeplearning_lagging_date + 1):
                _date = current_time - pd.Timedelta(i, unit="D")
                dates_lagging.append(_date.strftime("%Y%m%d%H%M"))
            cfg.dates_lagging = dates_lagging

            pred_horizontal = cfg.deeplearning_predHorizontal_date
            dates_pred = []
            for j in range(1, pred_horizontal + 1):
                _date = current_time + pd.Timedelta(j, unit="D")
                dates_pred.append(_date.strftime("%Y%m%d%H%M"))
            cfg.dates_pred = dates_pred
        else:
            cfg.dates_pred = [
                (current_time + pd.Timedelta(1, unit="D")).strftime("%Y%m%d%H%M")
            ]

        date_yesterday = current_time - pd.Timedelta(1, unit="D")
        cfg.str_yesterday = date_yesterday.strftime("%Y%m%d%H%M")
        cfg.str_date_ymd = current_time_str[:-4]
        cfg.str_date_ymdh = current_time_str[:-2]
        cfg.str_date_ymdhm = current_time_str

        main(cfg)

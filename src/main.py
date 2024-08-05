from utils import logger
from omegaconf import OmegaConf
from sqlalchemy import create_engine
from Step0_data_prepare.management import drop_table1, generate
from Step1_preprocess_and_predict.get_TWH_via_predAndRep import run_step1_allPort
from Step2_calcSHAP.pipeline_SHAP import output_db

import os
import joblib
import pathlib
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
    tomorrow = datetime.datetime.strptime(today, "%y%m%d") + datetime.timedelta(days=1)
    tomorrow = datetime.datetime.strftime(tomorrow, "%y%m%d")
    tomorrow2 = datetime.datetime.strptime(today, "%y%m%d") + datetime.timedelta(days=2)
    tomorrow2 = datetime.datetime.strftime(tomorrow2, "%y%m%d")
    index = pd.date_range(f"20{tomorrow} 010000", f"20{tomorrow2} 000000", freq="1H")

    # dummy data of TWH, SHAP FIXME:
    for station in ["incheon", "janghang", "tongyeong"]:
        twh_path = f"{pathlib.Path(os.path.abspath('.'))}/save/meta/{cfg.str_time_ymd}/{station}_24pred_TWH.pkl"
        # twh_path = f"{pathlib.Path(os.path.abspath('.')).parent}/save/meta/{cfg.str_time_ymd}/{station}_24pred_TWH.pkl"

        clf = joblib.load(twh_path)
        twh = clf.values.tolist()[0]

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


def main(date: str):
    """deploy main code
    새벽 00시 10분에 모델 돌리기 시작하기로 함.

    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB
    """
    root_dir = pathlib.Path(os.path.abspath("."))  #.parent  # deploy path
    # root_dir = pathlib.Path(os.path.abspath(".")).parent  # deploy path
        
    cfg_base = OmegaConf.load(f"{root_dir}/conf/config.yaml")

    cfg_base.str_time_ymd = f"{date[2:8]}"
    cfg_base.root_dir = root_dir

    # ==========================================================================
    # get input data from Step0

    # 전날 input, output table 초기화
    drop_table1()  # input table 초기화

    # drop_table2() # output table 초기화

    # api, 수치모델 자료 --> input table
    generate(date)

    # input table --> meta
    try:
        subprocess.run(
            [
                "python",
                f"{cfg_base.root_dir}/src/Step0_data_prepare/load_from_db.py",
                f"{date}00",
            ],
            stderr=subprocess.STDOUT,
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError(
            "command '{}' return with error (code {}): {}".format(
                e.cmd, e.returncode, e.output
            )
        )

    # get TWH prediction results from Step1
    run_step1_allPort(cfg_base)

    # upload some results to outputDB
    save_to_outputDB(cfg_base)

    # get SHAP results from Step2
    output_db(date)


if __name__ == "__main__":
    yesterday = datetime.datetime.today() - datetime.timedelta(days=1)
    yesterday = datetime.datetime.strftime(yesterday, "%Y%m%d")
    main(yesterday)

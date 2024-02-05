import psycopg2
import pandas as pd

from Step1_preprocess_and_predict.get_TWH_via_predAndRep import run_step1_allPort
from sqlalchemy import create_engine
from utils import logger

import argparse
from omegaconf import OmegaConf
from datetime import datetime
import joblib


def save_to_outputDB(cfg: OmegaConf):
    # USER = "cmk"
    # PW = "ust21"
    # IP_HOST = "192.168.121.234"
    # NAME_DB = "tWH"
    # PORT = "5432"
    # NAME_TABLE = "twh_outputs"

    new_connection1 = (
        f"dbname={cfg.dbname} user={cfg.user} host={cfg.host_product} "
        + f"password={cfg.password} port={cfg.port}"
    )
    alchemyEngine = create_engine(
        f"postgresql+psycopg2://{cfg.user}:{cfg.password}@{cfg.host_product}:{cfg.port}/{cfg.dbname}"
    )
    try:
        dbConnection = alchemyEngine.connect()
    except:
        logger("20240122", "main.py -> output DB connection failed!")

    # save result to db
    # TODO: timestamp 가 00시10분 ~ 다음날 00시 00분까지
    # TODO: post_id 코드명으로

    # FIXME: removeit
    index = pd.date_range("20240130", "20240131", freq="60T", inclusive="left")

    # dummy data of TWH, SHAP FIXME:
    data_twh = [["DT_0014", "TWH", i, index[i]] for i in range(24)]
    # data_shap = [["incheon", "SHAP", i * 0.01, index[i]] for i in range(24)]

    df_twh = pd.DataFrame(
        index=index,
        data=data_twh,
        columns=["obs_post_id", "item_code", "value", "timestamp"],
    )

    # df_total = pd.concat([df_twh, df_shap], axis=0)
    df_twh.to_sql("twh_outputs", dbConnection, if_exists="append", index=False)

    # # print result from db
    # df_from_db = psycopg2.connect(
    #     database="tWH", user="cmk", password="ust21", host="192.168.121.234", port=5432,
    # )
    # df = pd.read_sql(
    #     f"select * from {cfg.dbname}",
    #     df_from_db,
    # )
    # # df = pd.read_sql(
    # #     "select * from type1 where type=1 and site='DT_0001' and tide_khoa_astro != 'NaN'",
    # #     df_from_db,
    # # )


def main():
    """deploy main code
    새벽 00시 10분에 모델 돌리기 시작하기로 함.

    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB
    """

    cols = [f"future{i}" for i in range(1, 25)]
    cols2 = [f"future{i}" for i in range(1, 25) if i % 2 == 0]
    cols2 = [f"future{i}-{j}" for i in range(1, 25) for j in (range(10))]

    parser = argparse.ArgumentParser(description="HTY main configure file")
    parser.add_argument(
        "--config_name",
        type=str,
        default=f"config.yaml",
        help="config for an experiment",
    )
    args = parser.parse_args()

    cfg_base = OmegaConf.load(f"./conf/{args.config_name}")

    time_now = datetime.now()
    cfg_base.str_time_ymd = datetime.strftime(time_now, "%y%m%d")
    # FIXME: removeit (hard coding)
    cfg_base.str_time_ymd = "240204"

    # ==========================================================================
    # TODO get input data from Step0
    ...

    # get TWH prediction results from Step1
    run_step1_allPort(cfg_base)

    # TODO get SHAP results from Step2
    ...

    # FIXME upload some results to outputDB
    save_to_outputDB(cfg_base)


if __name__ == "__main__":
    main()

import psycopg2
import pandas as pd


from Step0_data_prepare.management import *
from Step0_data_prepare.load_from_db import load, load_astro
from Step1_preprocess_and_predict.get_TWH_via_predAndRep import run_step1_allPort
from Step2_calcSHAP.pipeline_SHAP import output_db
from sqlalchemy import create_engine
from utils import logger

import argparse
from omegaconf import OmegaConf
import datetime
import joblib

import sys
import pathlib
import os
import subprocess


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
        
    # 날짜 설정
    today=cfg.str_time_ymd
    tomorrow=datetime.datetime.strptime(today,'%y%m%d')+datetime.timedelta(days=1)
    tomorrow=datetime.datetime.strftime(tomorrow, '%y%m%d')
    tomorrow2=datetime.datetime.strptime(today,'%y%m%d')+datetime.timedelta(days=2)
    tomorrow2=datetime.datetime.strftime(tomorrow2, '%y%m%d')
    index = pd.date_range(f"20{tomorrow} 010000", f"20{tomorrow2} 000000", freq="1H")
    
    # dummy data of TWH, SHAP FIXME:
    for station in ['incheon', 'janghang', 'tongyeong']:
        twh_path=f'{pathlib.Path(os.path.abspath(".")).parent}/save/meta/{cfg.str_time_ymd}/{station}_24pred_TWH.pkl'
        clf=joblib.load(twh_path)
        twh=clf.values.tolist()[0]
    
        if station=='incheon': st='DT_0001'
        elif station=='janghang': st='DT_0024'
        elif station=='tongyeong': st='DT_0014'

        data_twh = [[st, "TWH", twh[i], index[i]] for i in range(24)]
        # data_shap = [["incheon", "SHAP", i * 0.01, index[i]] for i in range(24)]

        df_twh = pd.DataFrame(
            index=index, data=data_twh, columns=["obs_post_id", "item_code", "value", "timestamp"]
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


def main(date):
    """deploy main code
    새벽 00시 10분에 모델 돌리기 시작하기로 함.

    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB
    """
    # parser = argparse.ArgumentParser(description="HTY main configure file")
    # parser.add_argument(
    #     "--config_name",
    #     type=str,
    #     default=f"config.yaml",
    #     help="config for an experiment",
    # )
    # args = parser.parse_args()

    root_dir=pathlib.Path(os.path.abspath('.')).parent # deploy path

    #cfg_base = OmegaConf.load(f"./conf/{args.config_name}")
    cfg_base = OmegaConf.load(f"{root_dir}/conf/config.yaml")

    # time_now = datetime.now()
    # cfg_base.str_time_ymd = datetime.strftime(time_now, "%y%m%d")
    # FIXME: removeit (hard coding)
    cfg_base.str_time_ymd = f"{date[2:8]}"
    cfg_base.root_dir=root_dir

    # ==========================================================================
    # TODO get input data from Step0
    
    # 전날 input, output table 초기화
    drop_table1() # input table 초기화
    
    # drop_table2() # output table 초기화
    
    # api, 수치모델 자료 --> input table
    generate(date)

    # input table --> meta
    try:
        subprocess.run(
            ["python", f"{cfg_base.root_dir}/src/Step0_data_prepare/load_from_db.py", f"{date}00"]
            ,stderr=subprocess.STDOUT
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError("command '{}' return with error (code {}): {}".format(e.cmd, e.returncode, e.output))

    # get TWH prediction results from Step1
    run_step1_allPort(cfg_base)

    # FIXME upload some results to outputDB
    save_to_outputDB(cfg_base)

    # get SHAP results from Step2
    output_db(date)


if __name__ == "__main__":
    # main(sys.argv[1]) # python main.py 20240204
    
    yesterday=datetime.datetime.today()-datetime.timedelta(days=1)
    yesterday=datetime.datetime.strftime(yesterday, '%Y%m%d')
    main(yesterday)

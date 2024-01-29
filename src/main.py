import psycopg2
import pandas as pd

from Step1_preprocess_and_predict.get_TWH_via_predAndRep import run_step1_allPort
from sqlalchemy import create_engine
from utils import logger


def save_to_outputDB():
    USER = "cmk"
    PW = "ust21"
    IP_HOST = "192.168.121.234"
    NAME_DB = "tWH"
    PORT = "5432"
    NAME_TABLE = "twh_outputs"

    new_connection1 = (
        f"dbname={NAME_DB} user={USER} host={IP_HOST} password={PW} port={PORT}"
    )
    alchemyEngine = create_engine(
        f"postgresql+psycopg2://{USER}:{PW}@{IP_HOST}:{PORT}/{NAME_DB}"
    )
    try:
        dbConnection = alchemyEngine.connect()
    except:
        logger("20240122", "main.py -> output DB connection failed!")

    # save result to db
    index = pd.date_range("20240122", "20240123", freq="60T", inclusive="left")

    # dummy data of TWH, SHAP
    data_twh = [["incheon", "twh", i] for i in range(24)]
    data_shap = [["incheon", "shap", i * 0.01] for i in range(24)]

    df_twh = pd.DataFrame(
        index=index, data=data_twh, columns=["obs_post_id", "item_code", "value"]
    )
    df_shap = pd.DataFrame(
        index=index, data=data_shap, columns=["obs_post_id", "item_code", "value"]
    )

    df_total = pd.concat([df_twh, df_shap], axis=0)
    df_total.to_sql(NAME_TABLE, dbConnection, if_exists="replace", index=False)

    # print result from db
    df_from_db = psycopg2.connect(
        database="tWH", user="cmk", password="ust21", host="192.168.121.234", port=5432
    )

    # TODO: df결과 index가 timestamp로 나오진 않음
    # TODO: SQLAlchmey connectable만 지원한다는 UserWarning도 뜨는 중
    df = pd.read_sql(
        f"select * from {NAME_TABLE}",
        df_from_db,
    )
    # df = pd.read_sql(
    #     "select * from type1 where type=1 and site='DT_0001' and tide_khoa_astro != 'NaN'",
    #     df_from_db,
    # )

    print(df)


def main():
    """deploy main code
    새벽 00시 10분에 모델 돌리기 시작하기로 함.

    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB

    # TODO:
    ymd를 모든 작업에서 통일되게 쓰도록 cfg파일 활용하기 ?
    
    """

    # TODO: get data from Step0
    ...

    # get results from Step1
    run_step1_allPort()

    # TODO: get results from Step2
    ...

    # FIXME: upload some results to outputDB
    save_to_outputDB()


if __name__ == "__main__":
    main()

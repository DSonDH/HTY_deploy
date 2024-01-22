import psycopg2
import pandas as pd

from sqlalchemy import create_engine
from utils import logger


def main():
    """deploy main code
    1. get data from Step0
    2. get results from Step1
    3. get results from Step2
    4. upload some results to outputDB
    """
    # TODO: get data from Step0

    # TODO: get results from Step1

    # TODO: get results from Step2

    # FIXME: upload some results to outputDB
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
    data = [i for i in range(24)]
    df_to_db = pd.DataFrame(index=index, data=data)
    df_to_db.to_sql("twh_input", dbConnection, if_exists="append", index=False)

    # print result from db
    df_from_db = psycopg2.connect(
        database="tWH", user="cmk", password="ust21", host="192.168.121.234", port=5432
    )
    df = pd.read_sql(
        "select * from type1 where type=1 and site='DT_0001' and tide_khoa_astro != 'NaN'",
        df_from_db,
    )

    print(df)


if __name__ == "__main__":
    main()

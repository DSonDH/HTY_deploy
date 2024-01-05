import os
import datetime

import psycopg2
from sqlalchemy import create_engine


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
    user = "cmk"
    password = "ust21"
    host_product = "192.168.121.234"
    dbname = "tWH"
    port = "5432"
    table_name = "type6"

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
    try:
        dbConnection = alchemyEngine.connect()
    except:
        pass  # connection failed

    _df.to_sql(
        "type6", dbConnection, if_exists="replace", index=False
    )  # 기존 테이블에 값이 있을 경우: replace = 기존 테이블 교체, #append = 기존 테이블에 추가, failed = 삽입x
    # index = True (df의 인덱스를 컬럼 추가해 삽입), index = False (df의 인덱스 빼고 삽입)

    # DB -> dataframe

    import pandas as pd
    import psycopg2

    pgdb = psycopg2.connect(
        database="tWH", user="cmk", password="ust21", host="192.168.121.234", port=5432
    )
    df = pd.read_sql(
        "select * from type1 where type=1 and site='DT_0001' and tide_khoa_astro != 'NaN'",
        pgdb,
    )

    print(df)


if __name__ == "__main__":
    main()

import psycopg2
import sqlalchemy

from omegaconf import DictConfig, OmegaConf
from Step0_2_data_prepare_DL.khoa_buoyNtide import generate_csv_khoa_buoyNtide_DL
from Step0_2_data_prepare_DL.kma_buoy import generate_csv_kma_buoy_DL
from Step0_2_data_prepare_DL.kma_asos import generate_csv_kma_asos_DL
from Step0_2_data_prepare_DL.hrfco_river import generate_csv_hrfco_river_DL
from Step0_2_data_prepare_DL.kma_typhoon import generate_kma_typhoon_DL

# from Step0_data_prepare.wrf_wsap import add_wrf
# from Step0_data_prepare.cww3_wh import add_cww3

"""
tide (type1)

khoa (type2)

부이 (type3)
덕적도(22101), 외연도(22108), 칠발도(22102), 거제도(22104), 거문도(22103)

강수 (type4)
강화(201), 인천(112), 부안(243), 정읍(245), 거제(294), 통영(162)

"""


def drop_table_DL(new_connection: str, table_name: str) -> None:
    try:
        conn = psycopg2.connect(new_connection)
    except:
        print("We tried to drop table, but connection failed !!")
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {table_name}")
    conn.commit()
    cur.close()
    conn.close()


def generate_all_data_DL(
    cfg: OmegaConf, dbConnection: sqlalchemy.engine.base.Connection
) -> None:
    err_log = []

    # 조사원 부이, 조사원 조위관측소 (조위, 예측조위) 수집
    # TODO: 하나의 데이터가 있는지 검사해서 없으면 아래 실행하도록 하기 ?
    e_l = generate_csv_khoa_buoyNtide_DL(cfg, dbConnection)
    err_log.extend(e_l)

    # 해양기상부이 수집
    e_l = generate_csv_kma_buoy_DL(cfg, dbConnection)
    err_log.extend(e_l)

    # 기상청 ASOS 수집
    e_l = generate_csv_kma_asos_DL(cfg, dbConnection)
    err_log.extend(e_l)

    # 홍수통제소 하천 수위 수집
    e_l = generate_csv_hrfco_river_DL(cfg, dbConnection)
    err_log.extend(e_l)

    # 기상청 태풍정보 수집
    # TODO: 태풍정보는 딱히 nan을 만들지는 않음. 다른 error 처리를 넣을까?
    # 다른 자료들도 nan말고는 더 볼걸 없나?
    e_l = generate_kma_typhoon_DL(cfg, dbConnection)
    err_log.extend(e_l)

    return err_log


if __name__ == "__main__":
    ...

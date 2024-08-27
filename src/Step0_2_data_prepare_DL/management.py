import sys
import psycopg2
import subprocess

from omegaconf import DictConfig, OmegaConf

# from utils import logger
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
        print("connection failed")
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {table_name}")
    conn.commit()
    cur.close()
    conn.close()


def generate_all_data_DL(cfg: OmegaConf) -> None:
    # logger(date, f'실행시각: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    generate_csv_khoa_buoyNtide_DL(cfg)

    for buoy_code in cfg.buoy_codes:
        generate_csv_kma_buoy_DL(cfg.str_yesterday, buoy_code)

    for rain_code in cfg.rain_codes:
        generate_csv_kma_asos_DL(cfg.str_yesterday, rain_code)

    generate_csv_hrfco_river_DL(cfg.str_yesterday)
    generate_kma_typhoon_DL(cfg.str_yesterday)
    generate_csv_khoa_buoyNtide_DL(cfg)

    for buoy_code in cfg.buoy_codes:
        generate_csv_kma_buoy_DL(cfg.str_date_ymddate, buoy_code)

    for rain_code in cfg.rain_codes:
        generate_csv_kma_asos_DL(cfg.str_date_ymd, rain_code)

    generate_csv_hrfco_river_DL(cfg.str_date_ymd)
    generate_kma_typhoon_DL(cfg.str_date_ymd)


if __name__ == "__main__":
    ...

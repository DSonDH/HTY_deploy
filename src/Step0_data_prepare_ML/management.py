import sys
import psycopg2
import subprocess

from omegaconf import DictConfig, OmegaConf

# from utils import logger
from Step0_data_prepare_ML.khoa_buoyNtide import generate_csv_khoa_buoyNtide
from Step0_data_prepare_ML.kma_buoy import generate_csv_kma_buoy
from Step0_data_prepare_ML.kma_asos import generate_csv_kma_asos
from Step0_data_prepare_ML.hrfco_river import generate_csv_hrfco_river
from Step0_data_prepare_ML.kma_typhoon import generate_kma_typhoon

# from Step0_data_prepare.wrf_wsap import add_wrf
# from Step0_data_prepare.cww3_wh import add_cww3


user = "cmk"
password = "ust21"
host_product = "localhost"
dbname = "tWH"
port = "5432"
input_table_name = "twh_input"
output_table_name = "twh_outputs"

new_connection = (
    "dbname={dbname} user={user} host={host} password={password} port={port}".format(
        dbname=dbname, user=user, host=host_product, password=password, port=port
    )
)

"""
tide (type1)

khoa (type2)

부이 (type3)
덕적도(22101), 외연도(22108), 칠발도(22102), 거제도(22104), 거문도(22103)

강수 (type4)
강화(201), 인천(112), 부안(243), 정읍(245), 거제(294), 통영(162)

"""


def drop_table1_ML():
    try:
        conn = psycopg2.connect(new_connection)
    except:
        print("connection failed")
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {input_table_name}")
    conn.commit()
    cur.close()
    conn.close()


def drop_table2_ML():
    try:
        conn = psycopg2.connect(new_connection)
    except:
        print("connection failed")
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {output_table_name}")
    conn.commit()
    cur.close()
    conn.close()


def generate_all_data_ML(cfg: OmegaConf) -> None:
    assert len(cfg.str_yesterday) >= 8, "cfg.str_yesterday is not valid"
    
    date_past = cfg.str_yesterday[:8]
    date = cfg.str_date_ymd[:8]

    # date='20231111'
    buoy_codes = ["22101", "22108", "22102", "22104", "22103"]
    rain_codes = ["201", "112", "243", "245", "294", "162"]

    # logger(date, f'실행시각: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')

    generate_csv_khoa_buoyNtide(cfg, date_past)
    for buoy_code in buoy_codes:
        generate_csv_kma_buoy(cfg, date_past, buoy_code)
    for rain_code in rain_codes:
        generate_csv_kma_asos(cfg, date_past, rain_code)
    generate_csv_hrfco_river(cfg, date_past)
    generate_kma_typhoon(cfg, date_past)

    generate_csv_khoa_buoyNtide(cfg, date)
    for buoy_code in buoy_codes:
        generate_csv_kma_buoy(cfg, date, buoy_code)
    for rain_code in rain_codes:
        generate_csv_kma_asos(cfg, date, rain_code)
    generate_csv_hrfco_river(cfg, date)
    generate_kma_typhoon(cfg, date)


if __name__ == "__main__":
    if sys.argv[1] == "0":
        generate_all_data_ML(sys.argv[2])
    elif sys.argv[1] == "1":
        drop_table1_ML()
    elif sys.argv[1] == "2":
        drop_table2_ML()

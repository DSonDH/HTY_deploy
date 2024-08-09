import sys
import psycopg2
import subprocess

from omegaconf import DictConfig, OmegaConf
# from utils import logger
from Step0_data_prepare.khoa_buoyNtide import generate_csv_khoa_buoyNtide
from Step0_data_prepare.kma_buoy import generate_csv_kma_buoy
from Step0_data_prepare.kma_asos import generate_csv_kma_asos
from Step0_data_prepare.hrfco_river import generate_csv_hrfco_river
from Step0_data_prepare.kma_typhoon import generate_kma_typhoon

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


def drop_table1():
    try:
        conn = psycopg2.connect(new_connection)
    except:
        print("connection failed")
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {input_table_name}")
    conn.commit()
    cur.close()
    conn.close()


def drop_table2():
    try:
        conn = psycopg2.connect(new_connection)
    except:
        print("connection failed")
    cur = conn.cursor()
    cur.execute(f"DELETE FROM {output_table_name}")
    conn.commit()
    cur.close()
    conn.close()


def generate_all_data(cfg: OmegaConf) -> None:
    date = cfg.str_yesterday
    
    err_lst = []
    # date='20231111'
    buoy_codes = ["22101", "22108", "22102", "22104", "22103"]
    rain_codes = ["201", "112", "243", "245", "294", "162"]

    # logger(date, f'실행시각: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')

    generate_csv_khoa_buoyNtide(date)
    # try:
    #     # logger(
    #         # date,
    #     subprocess.run(
    #         ["python", "khoa_buoyNtide.py", f"{date}"],
    #         check=True,
    #         #capture_output=True,
    #         #text=True,
    #     ) # .stdout,
    #     # )  # tide (type1), khoa (type2)
    # except subprocess.CalledProcessError:
    #     err_lst.append(["khoa_buoyNtide.py", f"{date}"])

    for buoy_code in buoy_codes:
        generate_csv_kma_buoy(date, buoy_code)
        # try:
        #     # logger(
        #     #     date,
        #     subprocess.run(
        #         ["python", "kma_buoy.py", f"{date}", f"{buoy_code}"],
        #         check=True,
        #         #capture_output=True,
        #         #text=True,
        #     )#.stdout,
        #     # )  # 부이 (type3)
        # except subprocess.CalledProcessError:
        #     err_lst.append(["kma_buoy.py", f"{date}", f"{buoy_code}"])

    for rain_code in rain_codes:
        generate_csv_kma_asos(date, rain_code)
        # try:
        #     # logger(
        #     #     date,
        #         subprocess.run(
        #             ["python", "kma_asos.py", f"{date}", f"{rain_code}"],
        #             check=True,
        #             #capture_output=True,
        #             #text=True,
        #         )# .stdout,
        #     # )  # 비 (type4)
        # except subprocess.CalledProcessError:
        #     err_lst.append(["kma_asos.py", f"{date}", f"{rain_code}"])

    generate_csv_hrfco_river(date)
    # try:
    #     # logger(
    #     #     date,
    #         subprocess.run(
    #             ["python", "hrfco_river.py", f"{date}"],
    #             check=True,
    #             #capture_output=True,
    #             #text=True,
    #         )# .stdout,
    #     # )  # 강수위 (type5)
    # except subprocess.CalledProcessError:
    #     err_lst.append(["hrfco_river.py", f"{date}"])

    generate_kma_typhoon(date)
    # try:
    #     # logger(
    #     #     date,
    #         subprocess.run(
    #             ["python", "kma_typhoon.py", f"{date}"],
    #             check=True,
    #             #capture_output=True,
    #             #text=True,
    #         )#.stdout,
    #     # )  # 태풍 (type6)
    # except subprocess.CalledProcessError:
    #     err_lst.append(["kma_typhoon.py", f"{date}"])

    # add_wrf(date)
    # try:
    #     logger(
    #         date,
    #         subprocess.run(
    #             ["python", "./Step0_data_prepare/wrf_wsap.py", f"{date}"],
    #             check=True,
    #             capture_output=True,
    #             text=True,
    #         ).stdout,
    #     )  # wrf
    # except subprocess.CalledProcessError:
    #     err_lst.append(["wrf_wsap.py", f"{date}"])

    # add_cww3(date)
    # try:
    #     logger(
    #         date,
    #         subprocess.run(
    #             ["python", "./Step0_data_prepare/cww3_wh.py", f"{date}"],
    #             check=True,
    #             capture_output=True,
    #             text=True,
    #         ).stdout,
    #     )  # cww3
    # except subprocess.CalledProcessError:
    #     err_lst.append(["cww3_wh.py", f"{date}"])

    # logger(date, f'종료시각: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')


if __name__ == "__main__":
    if sys.argv[1] == "0":
        generate_all_data(sys.argv[2])
    elif sys.argv[1] == "1":
        drop_table1()
    elif sys.argv[1] == "2":
        drop_table2()

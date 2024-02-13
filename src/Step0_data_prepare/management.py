import os
import sys
import psycopg2
import subprocess
import pathlib
import datetime

user = "cmk"
password = "ust21"
host_product = "192.168.121.234"
dbname = "tWH"
port = "5432"
input_table_name = 'twh_input'
output_table_name = 'twh_outputs'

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


def log(date, text):
    log_path = str(pathlib.Path(os.path.abspath(".")).parent) + "/save/log" # deploy/log
    if os.path.isdir(log_path) == False:
        os.mkdir(log_path)
    open(f"{log_path}/r{date[2:]}.txt", "a").write(f"{text}\n")


def generate(date):
    err_lst = []
    # date='20231111'
    buoy = ["22101", "22108", "22102", "22104", "22103"]
    rain = ["201", "112", "243", "245", "294", "162"]
    log(date, f'실행시각: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')

    try:
        log(
            date,
            subprocess.run(
                ["python", "./Step0_data_prepare/khoa_buoyNtide.py", f"{date}"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout,
        )  # tide (type1), khoa (type2)
    except:
        subprocess.CalledProcessError: err_lst.append(["khoa_buoyNtide.py", f"{date}"])
    for b in buoy:
        try:
            log(
                date,
                subprocess.run(
                    ["python", "./Step0_data_prepare/kma_buoy.py", f"{date}", b],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout,
            )  # 부이 (type3)
        except:
            subprocess.CalledProcessError: err_lst.append(["kma_buoy.py", f"{date}", b])

    for r in rain:
        try:
            log(
                date,
                subprocess.run(
                    ["python", "./Step0_data_prepare/kma_asos.py", f"{date}", r],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout,
            )  # 비 (type4)
        except:
            subprocess.CalledProcessError: err_lst.append(["kma_asos.py", f"{date}", r])

    try:
        log(
            date,
            subprocess.run(
                ["python", "./Step0_data_prepare/hrfco_river.py", f"{date}"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout,
        )  # 강수위 (type5)
    except:
        subprocess.CalledProcessError: err_lst.append(["hrfco_river.py", f"{date}"])

    try:
        log(
            date,
            subprocess.run(
                ["python", "./Step0_data_prepare/kma_typhoon.py", f"{date}"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout,
        )  # 태풍 (type6)
    except:
        subprocess.CalledProcessError: err_lst.append(["kma_typhoon.py", f"{date}"])

    try:
        log(
            date,
            subprocess.run(
                ["python", "./Step0_data_prepare/wrf_wsap.py", f"{date}"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout,
        )  # wrf
    except:
        subprocess.CalledProcessError: err_lst.append(["wrf_wsap.py", f"{date}"])

    try:
        log(
            date,
            subprocess.run(
                ["python", "./Step0_data_prepare/cww3_wh.py", f"{date}"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout,
        )  # cww3
    except:
        subprocess.CalledProcessError: err_lst.append(["cww3_wh.py", f"{date}"])
    log(date, f'종료시각: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')


def drop_table1():
    try:
        conn=psycopg2.connect(new_connection)
    except:
        print("connection failed")
    cur=conn.cursor()
    cur.execute(f"DELETE FROM {input_table_name}")
    conn.commit()
    cur.close()
    conn.close()

def drop_table2():
    try:
        conn=psycopg2.connect(new_connection)
    except:
        print("connection failed")
    cur=conn.cursor()
    cur.execute(f"DELETE FROM {output_table_name}")
    conn.commit()
    cur.close()
    conn.close()


if __name__ == "__main__":
    if sys.argv[1] == '0':
        generate(sys.argv[2])
    elif sys.argv[1] == '1':
        drop_table1()
    elif sys.argv[1] == '2':
        drop_table2()

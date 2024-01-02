import os
import sys
import psycopg2
import subprocess

user = 'cmk'
password = 'ust21'
host_product = '192.168.121.234'
dbname = 'tWH'
port='5432'
#table_name = 'type4'

new_connection = "dbname={dbname} user={user} host={host} password={password} port={port}".format(dbname=dbname,
                                                                                                user=user,
                                                                                                host=host_product,
                                                                                                password=password,
                                                                                                port=port) 


'''
tide (type1)

khoa (type2)

부이 (type3)
덕적도(22101), 외연도(22108), 칠발도(22102), 거제도(22104), 거문도(22103)

강수 (type4)
강화(201), 인천(112), 부안(243), 정읍(245), 거제(294), 통영(162)

'''

def generate(date):
    err_lst = []
    # date='20231111'
    buoy = ['22101', '22108', '22102', '22104', '22103']
    rain = ['201', '112', '243', '245', '294', '162']

    try: subprocess.run(['python', 'khoa_buoyNtide.py', f'{date}'],check=True)              # tide (type1), khoa (type2)
    except: subprocess.CalledProcessError: err_lst.append(['khoa_buoyNtide.py', f'{date}'])

    for b in buoy:
        try: subprocess.run(['python','kma_buoy.py',f'{date}',b],check=True)     # 부이 (type3)
        except: subprocess.CalledProcessError: err_lst.append(['kma_buoy.py', f'{date}', b])

    for r in rain:
        try: subprocess.run(['python','kma_asos.py',f'{date}',r],check=True)     # 비 (type4)
        except: subprocess.CalledProcessError: err_lst.append(['kma_asos.py', f'{date}', r])

    try: subprocess.run(['python','hrfco_river.py',f'{date}'],check=True)            # 강수위 (type5)
    except: subprocess.CalledProcessError: err_lst.append(['hrfco_river.py', f'{date}'])

    try: subprocess.run(['python','kma_typhoon.py',f'{date}'],check=True)            # 태풍 (type6)
    except: subprocess.CalledProcessError: err_lst.append(['kma_typhoon.py', f'{date}'])

    print(err_lst)

def drop_table():
    try:
        conn=psycopg2.connect(new_connection)
    except:
        print("connection failed")
    cur=conn.cursor()
    cur.execute("DELETE FROM twh_inputs")
    conn.commit()
    cur.close()
    conn.close()

if __name__ == '__main__':
    if sys.argv[1] == '0':
        generate(sys.argv[2])
    elif sys.argv[1] == '1':
        drop_table()
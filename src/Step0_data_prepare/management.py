import os
import sys
import psycopg2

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
    # date='20231111'
    buoy = ['22101', '22108', '22102', '22104', '22103']
    rain = ['201', '112', '243', '245', '294', '162']

    os.system(f'python khoa_buoyNtide.py {date}')              # tide (type1), khoa (type2)

    for b in buoy:
        os.system(f'python kma_buoy.py {date} {b}')     # 부이 (type3)

    for r in rain:
        os.system(f'python kma_asos.py {date} {r}')     # 비 (type4)

    os.system(f'python hrfco_river.py {date}')            # 강수위 (type5)

    os.system(f'python kma_typhoon.py {date}')            # 태풍 (type6)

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
'''
수치모델 경로 지정
날짜 자동화
데이터베이스 인풋
'''

import pandas as pd
import numpy as np
import datetime
import psycopg2
from sqlalchemy import create_engine
import os
import pathlib
import sys

lat_lon_dict = {
    "east_namhae":(34.222,128.419), #제주
    "incheon":(37.24,126.02), #대전
    "janghang":(36.25,125.75), #대전
    "tongyeong":(34.77,128.9), #부산
}

user = 'cmk'
password = 'ust21'
host_product = '192.168.121.234'
dbname = 'tWH'
port='5432'
table_name = 'twh_input'

alchemyEngine = create_engine('postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}'.format(dbname=dbname,
                                        user=user,
                                        host=host_product,
                                        password=password,
                                        port=port,
                                        table_nm = table_name))
    

def log(date,text):
    log_path = str(pathlib.Path(os.path.abspath('.')).parent.parent)+'/log'
    if os.path.isdir(log_path) == False: os.mkdir(log_path)
    open(f'{log_path}/{date[2:]}.txt','a').write(f'{text}\n')

def add_cww3(date):
    try:
        dbConnection=alchemyEngine.connect()
    except:
        print(f"cww3_wh.py_db connection failed")
        log(date,f"cww3_wh.py_db connection failed")
        exit()

    today=datetime.datetime.strptime(date,"%Y%m%d")
    yesterday=datetime.datetime.strftime(today-datetime.timedelta(days=1),"%Y%m%d")
    tomorrow=datetime.datetime.strftime(today+datetime.timedelta(days=1),"%Y-%m-%d")
    today=datetime.datetime.strftime(today,"%Y-%m-%d")
    observatory_lst = ['jeju', 'dajn','dajn','busn']
    # yesterday = '20240118'
    # today = '2024-01-19'
    # tomorrow = '2024-01-20'

    ob_count = 0
    for loc in observatory_lst:
        try:
            path=f'/home/cmk/share/waterlevel/suchi/cww3/cww3_wavhgt_{loc}.{yesterday}12'
            file = open(path)
        except:
            log(date,f'wrf_{path}_수치모델 데이터 없음')
        print(path)
        contents = file.read()
        file.close() # 파일을 닫아주는 라인
        map_lst=[]
        fin_lst=[]
        map_lst=contents.replace('\n', ' ')
        map_lst=map_lst.split(' ')
        map_lst = ' '.join(map_lst).split()
        l=int(map_lst[5])*int(map_lst[8])
        count=0
        while count<25:
            fin_lst.append(map_lst[16*(1+count)+l*count:l*(1+count)+16*(1+count)])
            count=count+1
        arr=np.array(fin_lst).reshape(25,int(map_lst[8]),int(map_lst[5]))
        if loc == 'jeju':
            lat=round(float(map_lst[8])-float(map_lst[8])*(34.222-float(map_lst[6]))/(float(map_lst[7])-float(map_lst[6])))
            lon=round(float(map_lst[5])*(128.419-float(map_lst[3]))/(float(map_lst[4])-float(map_lst[3])))
        elif loc == 'dajn' and ob_count==0:
            lat=round(float(map_lst[8])-float(map_lst[8])*(37.24-float(map_lst[6]))/(float(map_lst[7])-float(map_lst[6])))
            lon=round(float(map_lst[5])*(126.02-float(map_lst[3]))/(float(map_lst[4])-float(map_lst[3])))
        elif loc == 'dajn' and ob_count==1:
            lat=round(float(map_lst[8])-float(map_lst[8])*(36.25-float(map_lst[6]))/(float(map_lst[7])-float(map_lst[6])))
            lon=round(float(map_lst[5])*(125.75-float(map_lst[3]))/(float(map_lst[4])-float(map_lst[3])))
        elif loc == 'busn':
            lat=round(float(map_lst[8])-float(map_lst[8])*(34.77-float(map_lst[6]))/(float(map_lst[7])-float(map_lst[6])))
            lon=round(float(map_lst[5])*(128.9-float(map_lst[3]))/(float(map_lst[4])-float(map_lst[3])))
        arr=arr[4-3:13-3,lat-30:lat+30,lon-30:lon+30] #UTC+9 기준 +3, 위경도 각 지점+-0.25도
        arr=np.where(arr=='-999','0',arr)
        arr=arr.reshape(9,3600).astype('float')
        avg=arr.mean(axis=1)

        df = pd.DataFrame(pd.date_range(start=today+' 01:00:00', end=tomorrow+' 00:00:00', freq='H'))
        df.columns=['timestamp']

        df['source']='cww3_wh'
        if loc == 'jeju': 
            df['obs_post_id']='KG_0025'
        elif loc == 'dajn' and ob_count==0:
            df['obs_post_id']='DT_0001'
            ob_count+=1
        elif loc == 'dajn' and ob_count==1:
            df['obs_post_id']='DT_0024'
        elif loc == 'busn':
            df['obs_post_id']='DT_0014'
        df['item_code']='wh'
        df.set_index(keys='timestamp',inplace=True)
        avg=pd.DataFrame(avg)
        avg['timestamp']=pd.DataFrame(pd.date_range(start=today+' 00:00:00', end=tomorrow+' 00:00:00', periods=9))
        avg.set_index(keys='timestamp',inplace=True)
        avg=avg.resample(rule='H').last()
        avg=avg.astype('float')
        avg=avg.interpolate()
        avg.columns=['value']
        avg['value']=avg['value']/100
        avg['value']=round(avg['value'],3)
        df=pd.concat([df,avg],axis=1)
        df.dropna(inplace=True)
        print(df)
        df.to_sql('twh_input', dbConnection, if_exists="append", index=True)

if __name__ == '__main__':
    add_cww3(sys.argv[1])
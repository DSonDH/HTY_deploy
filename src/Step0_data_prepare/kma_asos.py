# -*- coding: utf-8 -*-
"""
Created on Thu Apr  6 08:45:59 2023

@author: jh
@modified: cmk
"""

'''
기상청 ASOS API조회
기상청 API 허브는 1시간 간격으로 조회됨
하루에 2000회 조회가능함(제한적임)
ASOS 목록은 지도에서 조회가능
(https://data.kma.go.kr/data/grnd/selectAsosRltmList.do?pgmNo=36)

강화(201), 인천(112), 부안(243), 정읍(245), 거제(294), 통영(162)
'''

#라이브러리
import sys
import psycopg2
import warnings
import requests 
import pandas as pd 
# from utils import logger
from datetime import datetime, timedelta
warnings.simplefilter(action='ignore', category=FutureWarning) # FutureWarning 제거

from sqlalchemy import create_engine, text, REAL

def upsert_dataframe_to_db(dataframe, table_name, db_connection):
    """
    데이터프레임을 한 행씩 처리하여 UPSERT(INSERT ON CONFLICT) 작업을 수행하는 함수.

    Parameters:
    - dataframe: pandas DataFrame, 데이터베이스에 삽입할 데이터프레임.
    - table_name: str, 데이터베이스의 테이블 이름.
    - db_connection: sqlalchemy.engine.base.Connection, 데이터베이스 연결 객체.
    """
    for index, row in dataframe.iterrows():
        upsert_query = text(f"""
            INSERT INTO {table_name} (timestamp, source, obs_post_id, item_code, value)
            VALUES (:timestamp, :source, :obs_post_id, :item_code, :value)
            ON CONFLICT (timestamp, obs_post_id, item_code)
            DO UPDATE SET value = EXCLUDED.value
            WHERE EXCLUDED.value != -99;
        """)

        db_connection.execute(upsert_query, {
            'timestamp': row['timestamp'],
            'source': row['source'],
            'obs_post_id': row['obs_post_id'],
            'item_code': row['item_code'],
            'value': row['value']
        })
    db_connection.commit()

def generate_csv_kma_asos(date_start:str, id:int):
    user = 'cmk'
    password = 'ust21'
    host_product = 'localhost'
    dbname = 'tWH'
    port='5432'
    table_name = 'twh_input'

    new_connection = "dbname={dbname} user={user} host={host} password={password} port={port}".format(dbname=dbname,
                                                                                                    user=user,
                                                                                                    host=host_product,
                                                                                                    password=password,
                                                                                                    port=port) 
    alchemyEngine = create_engine('postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}'.format(dbname=dbname,
                                        user=user,
                                        host=host_product,
                                        password=password,
                                        port=port,
                                        table_nm = table_name))
    try:
        conn=psycopg2.connect(new_connection)
        cur = conn.cursor()
        dbConnection=alchemyEngine.connect()
    except:
        print(f"kma_asos.py_db connection failed")
        # logger(date_start,f"kma_asos.py_db connection failed")
        exit()
     
    
    
    #서비스키
    service_key = 'JXrtTyHMTAC67U8hzGwASA' #6SpYfhh7Ta-qWH4Yew2v4g,  wsbZx5nlQ9SG2ceZ5fPU0g,  TrZt_XjXSwi2bf141wsICw,  JXrtTyHMTAC67U8hzGwASA

    #지역번호
    #id = '112'

    #시작날짜
    #start = "20231011"

    #종료날짜
    #end = "20231012"


    start_date = datetime(int(date_start[:4]),int(date_start[4:6]),int(date_start[6:8])).strftime("%Y%m%d")+'0100'
    end_start=datetime.strptime(date_start,'%Y%m%d')+timedelta(days=1)
    end_start=datetime.strftime(end_start,'%Y%m%d')
    end_date = datetime(int(end_start[:4]),int(end_start[4:6]),int(end_start[6:8])).strftime("%Y%m%d")+'0000'

    url = f'https://apihub.kma.go.kr/api/typ01/url/kma_sfctm3.php?tm1={start_date}&tm2={end_date}&stn={id}&disp=0&help=0&authKey={service_key}'    
    try:
        response = requests.get(url, timeout=60)
        text_ = response.text
        text = text_.split('\n')[4:-2]
        column = text_.split('\n')[2].split()[1:]
        df = pd.DataFrame(text)[0].str.split(expand=True)
        df.columns = column
        df = df.iloc[:,[0,1,16]] #누적강수량으로 계산하자.. 시간당 강수량이 겨울은 3개월마다 한번씩 업데이트라니까..
        df['RN']=df['RN'].astype('float').replace(-9,0)
        df['new_RN']=0
        for i in range(1,len(df)):
            if df.loc[i,['RN']].values[0]-df.loc[i-1,['RN']].values[0] >= 0:
                df.loc[i,['new_RN']]=df.loc[i,['RN']].values[0]-df.loc[i-1,['RN']].values[0]
            else:
                if i!=1:
                    print(f"누적 강수량 결측 발생:{start_date} {i}")
                    # logger(date_start,f"{start_date} {i} 누적 강수량 결측 발생")
        df.drop(columns='RN',inplace=True)
        df.rename(columns={'new_RN':'RN'},inplace=True)
    except:
        print(f"kma_asos.py_{id} {date_start} api 호출 에러")
        # logger(date_start,f"kma_asos.py_{id} {date_start} api 호출 에러")
        df = pd.DataFrame({'YYMMDDHHMI':[datetime.strptime(start_date, "%Y%m%d%H%M"), datetime.strptime(end_date, "%Y%m%d%H%M")]})
        df.set_index('YYMMDDHHMI',inplace=True)
        df=df.resample(rule='H').last()
        df['STN']=id
        df['RN']=-99
        df=df.reset_index().rename(columns={"index": "YYMMDDHHMI"})
    df['source']='4'
    df.rename(columns={'STN':'site'},inplace=True)
    df['YYMMDDHHMI'] = pd.to_datetime(df['YYMMDDHHMI'])
    df.rename(columns={'YYMMDDHHMI':'timestamp'},inplace=True)
    if id=='112' or id=='245' or id == '162':
        df.rename(columns={'RN':'rain2'},inplace=True)
        df=df[['timestamp','source','site','rain2']]
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp')
        df=df.resample(rule='H').last()
        df['rain2']=df['rain2'].astype('float')
        df['rain2']=df['rain2'].interpolate()
        df=df.reset_index().rename(columns={"index": "timestamp"})
    else:
        df.rename(columns={'RN':'rain1'},inplace=True)
        df=df[['timestamp','source','site','rain1']]
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp')
        df=df.resample(rule='H').last()
        df['rain1']=df['rain1'].astype('float')
        df['rain1']=df['rain1'].interpolate()
        df=df.reset_index().rename(columns={"index": "timestamp"})
    if df.loc[0,['timestamp']].values[0].strftime('%H')!='01':
        df=pd.concat([df,pd.DataFrame({'timestamp':[datetime.strptime(start_date+'00','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    if df.loc[len(df)-1,['timestamp']].values[0].strftime('%H')!='00':
        df=pd.concat([df,pd.DataFrame({'timestamp':[datetime.strptime(end_date+'00','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    df.sort_values('timestamp',inplace=True)
    df = df.set_index('timestamp')
    df=df.resample(rule='H').last()
    df.rename(columns={'rain1':'asos_rain1'},inplace=True)
    df.rename(columns={'rain2':'asos_rain2'},inplace=True)
    df=df.reset_index().rename(columns={"index": "timestamp"})
    df['source']='kma_asos'
    df['site']=id
    if df.isnull().values.any():
        print(f"kma_asos.py_{id}_{date_start} 일부 결측")
        # logger(date_start,f"kma_asos.py_{id}_{date_start} 일부 결측")
        df=df.fillna(-99)
    input_df=pd.DataFrame()
    input_df['timestamp'] = df['timestamp']
    input_df['source']=df['source']
    input_df['obs_post_id']=id
    if id=='112' or id=='245' or id == '162':
        input_df['item_code']='asos_rain2'
        input_df['value']=df['asos_rain2']
    else:
        input_df['item_code']='asos_rain1'
        input_df['value']=df['asos_rain1']
    # input_df.to_sql('twh_input',dbConnection,if_exists="append",index=False)
    upsert_dataframe_to_db(input_df, "twh_input", dbConnection)
    # print(input_df)


if __name__ == '__main__':
    generate_csv_kma_asos(sys.argv[1], sys.argv[2])

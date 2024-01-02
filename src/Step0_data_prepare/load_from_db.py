import pandas as pd
from functools import reduce
import psycopg2
import warnings
warnings.filterwarnings(action='ignore')
import datetime
import numpy as np
import sys
import pickle

'''
type1   (khoa_tide)     인천(DT_0001)   장항(DT_0024)   통영(DT_0014)
type2   (khoa_buoy)     통영(KG_0025)
type3   (kma_buoy)      덕적도(22101)   외연도(22108)   칠발도(22102)   거제도(22104)   거문도(22103)
type4   (kma_asos)      강화(201)       인천(112)       부안(243)       정읍(245)       거제(294)       통영(162)
type5   (hrfco_river)   장항(3014670_3012662)
type6   (kma_typhoon)

기존 데이터 순서: kma_buoy  kma_asos    (통영 khoa_buoy)    khoa_tide   (장항 hrfco_river)  kma_typhoon
'''

import os
import pathlib

def log(date,text):
    log_path = str(pathlib.Path(os.path.abspath('.')).parent.parent)+'/log'
    print(log_path)
    if os.path.isdir(log_path) == False: os.mkdir(log_path)
    open(f'{log_path}/{date[2:]}.txt','a').write(f'{text}')

def load(date, station):

    # station = 'incheon' 
    # station = 'janghang' 
    # station = 'tongyeong' 

    pgdb = psycopg2.connect(database='tWH',
                            user='cmk',
                            password='ust21',
                            host='192.168.121.234',
                            port=5432)
    #인천
    if station == 'incheon':
        kma_buoy    =pd.read_sql("select timestamp, kma_ws, kma_ap, kma_wh from twh_inputs where source='kma_buoy' and site='22101'",pgdb)
        kma_buoy2   =pd.read_sql("select timestamp, kma_ws, kma_ap, kma_wh from twh_inputs where source='kma_buoy' and site='22108'",pgdb)
        kma_asos    =pd.read_sql("select timestamp, asos_rain1 from twh_inputs where source='kma_asos' and site='201'",pgdb)
        kma_asos2   =pd.read_sql("select timestamp, asos_rain2 from twh_inputs where source='kma_asos' and site='112'",pgdb)
        khoa_tide   =pd.read_sql("select timestamp, khoa_tide from twh_inputs where source='khoa_tide' and site='DT_0001' and khoa_tide!='NaN'",pgdb)
        khoa_tide_astro =pd.read_sql("select timestamp, khoa_tide_astro from twh_inputs where source='khoa_tide_astro' and site='DT_0001' and khoa_tide_astro!='NaN'",pgdb)
    elif station == 'janghang':
        kma_buoy    =pd.read_sql("select timestamp, kma_ws, kma_ap, kma_wh from twh_inputs where source='kma_buoy' and site='22108'",pgdb)
        kma_buoy2   =pd.read_sql("select timestamp, kma_ws, kma_ap, kma_wh from twh_inputs where source='kma_buoy' and site='22102'",pgdb)
        kma_asos    =pd.read_sql("select timestamp, asos_rain1 from twh_inputs where source='kma_asos' and site='243'",pgdb)
        kma_asos2   =pd.read_sql("select timestamp, asos_rain2 from twh_inputs where source='kma_asos' and site='245'",pgdb)
        khoa_tide   =pd.read_sql("select timestamp, khoa_tide from twh_inputs where source='khoa_tide' and site='DT_0024' and khoa_tide!='NaN'",pgdb)
        khoa_tide_astro =pd.read_sql("select timestamp, khoa_tide_astro from twh_inputs where source='khoa_tide_astro' and site='DT_0024' and khoa_tide_astro!='NaN'",pgdb)
    elif station == 'tongyeong':
        kma_buoy    =pd.read_sql("select timestamp, kma_ws, kma_ap, kma_wh from twh_inputs where source='kma_buoy' and site='22104'",pgdb)
        kma_buoy2   =pd.read_sql("select timestamp, kma_ws, kma_ap, kma_wh from twh_inputs where source='kma_buoy' and site='22103'",pgdb)
        kma_asos    =pd.read_sql("select timestamp, asos_rain1 from twh_inputs where source='kma_asos' and site='294'",pgdb)
        kma_asos2   =pd.read_sql("select timestamp, asos_rain2 from twh_inputs where source='kma_asos' and site='162'",pgdb)
        khoa_tide   =pd.read_sql("select timestamp, khoa_tide from twh_inputs where source='khoa_tide' and site='DT_0014' and khoa_tide!='NaN'",pgdb)
        khoa_tide_astro =pd.read_sql("select timestamp, khoa_tide_astro from twh_inputs where source='khoa_tide_astro' and site='DT_0014' and khoa_tide_astro!='NaN'",pgdb)
    kma_buoy.columns = ['timestamp','ws1', 'ap1', 'wh1']
    kma_buoy2.columns = ['timestamp','ws2', 'ap2', 'wh2']
    kma_asos['solar1']=0
    kma_asos2['solar2']=0
    kma_asos.columns =  ['timestamp','rain1','solar1']
    kma_asos2.columns =  ['timestamp','rain2','solar2']

    print(kma_buoy)
    print(kma_buoy2)
    print(kma_asos)
    print(kma_asos2)
    print(khoa_tide)
    print(khoa_tide_astro)

    #khoa_buoy
    residual = pd.merge(khoa_tide, khoa_tide_astro, on='timestamp')
    residual['residual']=(residual['khoa_tide']-residual['khoa_tide_astro'])/100
    residual.drop(['khoa_tide','khoa_tide_astro'],axis=1,inplace=True)
    print(residual)
    #hrfco_river
    kma_typhoon =pd.read_sql(f"select timestamp, typhoon_ws_0, typhoon_ws_12, typhoon_ws_24, typhoon_ap_0, typhoon_ap_12, typhoon_ap_24 from twh_inputs where source='kma_typhoon' and site='{station}'",pgdb)
    print(kma_typhoon)
    df     =reduce(lambda left, right: pd.merge(left, right, on='timestamp'), [kma_buoy, kma_buoy2, kma_asos, kma_asos2, residual, kma_typhoon])
    
    if station == 'incheon': 
        df['river1']=0
        df=df[['timestamp', 'ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2', 'river1', 'residual', 
            'typhoon_ws_0', 'typhoon_ws_12', 'typhoon_ws_24', 'typhoon_ap_0', 'typhoon_ap_12', 'typhoon_ap_24']]
    elif station == 'janghang':
        river1   =pd.read_sql("select timestamp, hrfco_river1 from twh_inputs where source='hrfco_river'",pgdb)
        river2   =pd.read_sql("select timestamp, hrfco_river2 from twh_inputs where source='hrfco_river'",pgdb)
        df=reduce(lambda left, right: pd.merge(left, right, on='timestamp'), [df, river1, river2])
        df.rename(columns={'hrfco_river1':'river1', 'hrfco_river2':'river2'},inplace=True)
        df=df[['timestamp', 'ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2', 'river1', 'river2', 'residual', 
            'typhoon_ws_0', 'typhoon_ws_12', 'typhoon_ws_24', 'typhoon_ap_0', 'typhoon_ap_12', 'typhoon_ap_24']]
        #
    elif station == 'tongyeong': 
        df['river1']=0
        ap_khoa =pd.read_sql("select timestamp, khoa_ap from twh_inputs where source='khoa_ap' and khoa_ap!='NaN'",pgdb)
        wh_khoa =pd.read_sql("select timestamp, khoa_wh from twh_inputs where source='khoa_wh' and khoa_wh!='NaN'",pgdb)
        ws_khoa =pd.read_sql("select timestamp, khoa_ws from twh_inputs where source='khoa_ws' and khoa_ws!='NaN'",pgdb)
        df=reduce(lambda left, right: pd.merge(left, right, on='timestamp'), [df, ap_khoa, wh_khoa, ws_khoa])

        df=df[['timestamp', 'ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2', 'khoa_ap', 'khoa_wh', 'khoa_ws', 'river1', 'residual', 
            'typhoon_ws_0', 'typhoon_ws_12', 'typhoon_ws_24', 'typhoon_ap_0', 'typhoon_ap_12', 'typhoon_ap_24']]
    df['ws1']=df['ws1'].replace(-99,np.NaN)
    df['ws2']=df['ws2'].replace(-99,np.NaN)
    df['ws1']=df['ws1'].rolling(window=6, min_periods=1, closed='right').mean()
    df['ws2']=df['ws2'].rolling(window=6, min_periods=1, closed='right').mean()
    df['ws1']=df['ws1'].replace(np.NaN,-99)
    df['ws2']=df['ws2'].replace(np.NaN,-99)
    df.sort_values('timestamp',inplace=True,ignore_index=True)
    df.dropna(axis=0, inplace=True)

    index   =df.index[(datetime.datetime.strptime(date, '%Y%m%d%H') == df['timestamp'])].values[0]
    if station == 'incheon':
        result_0 = df.loc[index-6,['timestamp', 'ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1']]
        result_1 = df.loc[index-5,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1']]
        result_2 = df.loc[index-4,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1']]
        result_3 = df.loc[index-3,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1']]
        result_4 = df.loc[index-2,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1']]
        result_5 = df.loc[index-1,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1']]
        result_6 = df.loc[index,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1']]
        result  =pd.concat([result_0, result_1, result_2, result_3, result_4, result_5, result_6],axis=1)
        result_residual =pd.concat([df.loc[index-6,['residual']],
                                    df.loc[index-5,['residual']],
                                    df.loc[index-4,['residual']],
                                    df.loc[index-3,['residual']],
                                    df.loc[index-2,['residual']],
                                    df.loc[index-1,['residual']],
                                    df.loc[index,['residual']]],axis=0,ignore_index=True)
        result_typhoon  =df.loc[index,['typhoon_ap_0', 'typhoon_ap_12', 'typhoon_ap_24', 'typhoon_ws_0', 'typhoon_ws_12', 'typhoon_ws_24']]
        result  =pd.concat([result_0, result_1, result_2, result_3, result_4, result_5, result_6, result_residual, result_typhoon])
        result=pd.DataFrame(result).transpose()
        result.columns=["timestamp",	"ws-buoyKMA1_lag06",	"ap-buoyKMA1_lag06",	"wh-buoyKMA1_lag06",	"ws-buoyKMA2_lag06",	"ap-buoyKMA2_lag06",	"wh-buoyKMA2_lag06",	"rain1_lag06",	"solarRadiation1_lag06",	"rain2_lag06",	"solarRadiation2_lag06",	"riverHeight_lag06",	"ws-buoyKMA1_lag05",	"ap-buoyKMA1_lag05",	"wh-buoyKMA1_lag05",	"ws-buoyKMA2_lag05",	"ap-buoyKMA2_lag05",	"wh-buoyKMA2_lag05",	"rain1_lag05",	"solarRadiation1_lag05",	"rain2_lag05",	"solarRadiation2_lag05",	"riverHeight_lag05",	"ws-buoyKMA1_lag04",	"ap-buoyKMA1_lag04",	"wh-buoyKMA1_lag04",	"ws-buoyKMA2_lag04",	"ap-buoyKMA2_lag04",	"wh-buoyKMA2_lag04",	"rain1_lag04",	"solarRadiation1_lag04",	"rain2_lag04",	"solarRadiation2_lag04",	"riverHeight_lag04",	"ws-buoyKMA1_lag03",	"ap-buoyKMA1_lag03",	"wh-buoyKMA1_lag03",	"ws-buoyKMA2_lag03",	"ap-buoyKMA2_lag03",	"wh-buoyKMA2_lag03",	"rain1_lag03",	"solarRadiation1_lag03",	"rain2_lag03",	"solarRadiation2_lag03",	"riverHeight_lag03",	"ws-buoyKMA1_lag02",	"ap-buoyKMA1_lag02",	"wh-buoyKMA1_lag02",	"ws-buoyKMA2_lag02",	"ap-buoyKMA2_lag02",	"wh-buoyKMA2_lag02",	"rain1_lag02",	"solarRadiation1_lag02",	"rain2_lag02",	"solarRadiation2_lag02",	"riverHeight_lag02",	"ws-buoyKMA1_lag01",	"ap-buoyKMA1_lag01",	"wh-buoyKMA1_lag01",	"ws-buoyKMA2_lag01",	"ap-buoyKMA2_lag01",	"wh-buoyKMA2_lag01",	"rain1_lag01",	"solarRadiation1_lag01",	"rain2_lag01",	"solarRadiation2_lag01",	"riverHeight_lag01",	"ws-buoyKMA1_lag00",	"ap-buoyKMA1_lag00",	"wh-buoyKMA1_lag00",	"ws-buoyKMA2_lag00",	"ap-buoyKMA2_lag00",	"wh-buoyKMA2_lag00",	"rain1_lag00",	"solarRadiation1_lag00",	"rain2_lag00",	"solarRadiation2_lag00",	"riverHeight_lag00",	"residual_lag06",	"residual_lag05",	"residual_lag04",	"residual_lag03",	"residual_lag02",	"residual_lag01",	"residual_lag00",	"typhoonAP-00",	"typhoonAP-12",	"typhoonAP-24",	"typhoonWS-00",	"typhoonWS-12",	"typhoonWS-24"]
        result['timestamp']=result['timestamp']+datetime.timedelta(hours=6)
        result=result.set_index('timestamp')
        return result
    elif station == 'janghang':
        result_0 = df.loc[index-6,['timestamp', 'ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1','river2']]
        result_1 = df.loc[index-5,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1','river2']]
        result_2 = df.loc[index-4,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1','river2']]
        result_3 = df.loc[index-3,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1','river2']]
        result_4 = df.loc[index-2,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1','river2']]
        result_5 = df.loc[index-1,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1','river2']]
        result_6 = df.loc[index,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','river1','river2']]
        result  =pd.concat([result_0, result_1, result_2, result_3, result_4, result_5, result_6])
        result_residual =pd.concat([df.loc[index-6,['residual']],
                                    df.loc[index-5,['residual']],
                                    df.loc[index-4,['residual']],
                                    df.loc[index-3,['residual']],
                                    df.loc[index-2,['residual']],
                                    df.loc[index-1,['residual']],
                                    df.loc[index,['residual']]],axis=0,ignore_index=True)
        result_typhoon  =df.loc[index,['typhoon_ap_0', 'typhoon_ap_12', 'typhoon_ap_24', 'typhoon_ws_0', 'typhoon_ws_12', 'typhoon_ws_24']]
        result  =pd.concat([result_0, result_1, result_2, result_3, result_4, result_5, result_6, result_residual, result_typhoon])
        result=pd.DataFrame(result).transpose()
        result.columns=["timestamp",	"ws-buoyKMA1_lag06",	"ap-buoyKMA1_lag06",	"wh-buoyKMA1_lag06",	"ws-buoyKMA2_lag06",	"ap-buoyKMA2_lag06",	"wh-buoyKMA2_lag06",	"rain1_lag06",	"solarRadiation1_lag06",	"rain2_lag06",	"solarRadiation2_lag06",	"riverHeight1_lag06",	"riverHeight2_lag06",	"ws-buoyKMA1_lag05",	"ap-buoyKMA1_lag05",	"wh-buoyKMA1_lag05",	"ws-buoyKMA2_lag05",	"ap-buoyKMA2_lag05",	"wh-buoyKMA2_lag05",	"rain1_lag05",	"solarRadiation1_lag05",	"rain2_lag05",	"solarRadiation2_lag05",	"riverHeight1_lag05",	"riverHeight2_lag05",	"ws-buoyKMA1_lag04",	"ap-buoyKMA1_lag04",	"wh-buoyKMA1_lag04",	"ws-buoyKMA2_lag04",	"ap-buoyKMA2_lag04",	"wh-buoyKMA2_lag04",	"rain1_lag04",	"solarRadiation1_lag04",	"rain2_lag04",	"solarRadiation2_lag04",	"riverHeight1_lag04",	"riverHeight2_lag04",	"ws-buoyKMA1_lag03",	"ap-buoyKMA1_lag03",	"wh-buoyKMA1_lag03",	"ws-buoyKMA2_lag03",	"ap-buoyKMA2_lag03",	"wh-buoyKMA2_lag03",	"rain1_lag03",	"solarRadiation1_lag03",	"rain2_lag03",	"solarRadiation2_lag03",	"riverHeight1_lag03",	"riverHeight2_lag03",	"ws-buoyKMA1_lag02",	"ap-buoyKMA1_lag02",	"wh-buoyKMA1_lag02",	"ws-buoyKMA2_lag02",	"ap-buoyKMA2_lag02",	"wh-buoyKMA2_lag02",	"rain1_lag02",	"solarRadiation1_lag02",	"rain2_lag02",	"solarRadiation2_lag02",	"riverHeight1_lag02",	"riverHeight2_lag02",	"ws-buoyKMA1_lag01",	"ap-buoyKMA1_lag01",	"wh-buoyKMA1_lag01",	"ws-buoyKMA2_lag01",	"ap-buoyKMA2_lag01",	"wh-buoyKMA2_lag01",	"rain1_lag01",	"solarRadiation1_lag01",	"rain2_lag01",	"solarRadiation2_lag01",	"riverHeight1_lag01",	"riverHeight2_lag01",	"ws-buoyKMA1_lag00",	"ap-buoyKMA1_lag00",	"wh-buoyKMA1_lag00",	"ws-buoyKMA2_lag00",	"ap-buoyKMA2_lag00",	"wh-buoyKMA2_lag00",	"rain1_lag00",	"solarRadiation1_lag00",	"rain2_lag00",	"solarRadiation2_lag00",	"riverHeight1_lag00",	"riverHeight2_lag00",	"residual_lag06",	"residual_lag05",	"residual_lag04",	"residual_lag03",	"residual_lag02",	"residual_lag01",	"residual_lag00",	"typhoonAP-00",	"typhoonAP-12",	"typhoonAP-24",	"typhoonWS-00",	"typhoonWS-12",	"typhoonWS-24"]
        result['timestamp']=result['timestamp']+datetime.timedelta(hours=6)
        result=result.set_index('timestamp')
        return result
    elif station == 'tongyeong':
        result_0 = df.loc[index-6,['timestamp', 'ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','khoa_ap', 'khoa_wh', 'khoa_ws','river1']]
        result_1 = df.loc[index-5,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','khoa_ap', 'khoa_wh', 'khoa_ws','river1']]
        result_2 = df.loc[index-4,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','khoa_ap', 'khoa_wh', 'khoa_ws','river1']]
        result_3 = df.loc[index-3,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','khoa_ap', 'khoa_wh', 'khoa_ws','river1']]
        result_4 = df.loc[index-2,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','khoa_ap', 'khoa_wh', 'khoa_ws','river1']]
        result_5 = df.loc[index-1,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','khoa_ap', 'khoa_wh', 'khoa_ws','river1']]
        result_6 = df.loc[index,['ws1', 'ap1', 'wh1', 'ws2', 'ap2', 'wh2', 'rain1', 'solar1', 'rain2', 'solar2','khoa_ap', 'khoa_wh', 'khoa_ws','river1']]
        result  =pd.concat([result_0, result_1, result_2, result_3, result_4, result_5, result_6])
        result_residual =pd.concat([df.loc[index-6,['residual']],
                                    df.loc[index-5,['residual']],
                                    df.loc[index-4,['residual']],
                                    df.loc[index-3,['residual']],
                                    df.loc[index-2,['residual']],
                                    df.loc[index-1,['residual']],
                                    df.loc[index,['residual']]],axis=0,ignore_index=True)
        result_typhoon  =df.loc[index,['typhoon_ap_0', 'typhoon_ap_12', 'typhoon_ap_24', 'typhoon_ws_0', 'typhoon_ws_12', 'typhoon_ws_24']]
        result  =pd.concat([result_0, result_1, result_2, result_3, result_4, result_5, result_6, result_residual, result_typhoon])
        result=pd.DataFrame(result).transpose()
        result.columns=["timestamp",	"ws-buoyKMA1_lag06",	"ap-buoyKMA1_lag06",	"wh-buoyKMA1_lag06",	"ws-buoyKMA2_lag06",	"ap-buoyKMA2_lag06",	"wh-buoyKMA2_lag06",	"rain1_lag06",	"solarRadiation1_lag06",	"rain2_lag06",	"solarRadiation2_lag06",	"ap-buoyKHOA_lag06",	"wh-buoyKHOA_lag06",	"ws-buoyKHOA_lag06",	"riverHeight_lag06",	"ws-buoyKMA1_lag05",	"ap-buoyKMA1_lag05",	"wh-buoyKMA1_lag05",	"ws-buoyKMA2_lag05",	"ap-buoyKMA2_lag05",	"wh-buoyKMA2_lag05",	"rain1_lag05",	"solarRadiation1_lag05",	"rain2_lag05",	"solarRadiation2_lag05",	"ap-buoyKHOA_lag05",	"wh-buoyKHOA_lag05",	"ws-buoyKHOA_lag05",	"riverHeight_lag05",	"ws-buoyKMA1_lag04",	"ap-buoyKMA1_lag04",	"wh-buoyKMA1_lag04",	"ws-buoyKMA2_lag04",	"ap-buoyKMA2_lag04",	"wh-buoyKMA2_lag04",	"rain1_lag04",	"solarRadiation1_lag04",	"rain2_lag04",	"solarRadiation2_lag04",	"ap-buoyKHOA_lag04",	"wh-buoyKHOA_lag04",	"ws-buoyKHOA_lag04",	"riverHeight_lag04",	"ws-buoyKMA1_lag03",	"ap-buoyKMA1_lag03",	"wh-buoyKMA1_lag03",	"ws-buoyKMA2_lag03",	"ap-buoyKMA2_lag03",	"wh-buoyKMA2_lag03",	"rain1_lag03",	"solarRadiation1_lag03",	"rain2_lag03",	"solarRadiation2_lag03",	"ap-buoyKHOA_lag03",	"wh-buoyKHOA_lag03",	"ws-buoyKHOA_lag03",	"riverHeight_lag03",	"ws-buoyKMA1_lag02",	"ap-buoyKMA1_lag02",	"wh-buoyKMA1_lag02",	"ws-buoyKMA2_lag02",	"ap-buoyKMA2_lag02",	"wh-buoyKMA2_lag02",	"rain1_lag02",	"solarRadiation1_lag02",	"rain2_lag02",	"solarRadiation2_lag02",	"ap-buoyKHOA_lag02",	"wh-buoyKHOA_lag02",	"ws-buoyKHOA_lag02",	"riverHeight_lag02",	"ws-buoyKMA1_lag01",	"ap-buoyKMA1_lag01",	"wh-buoyKMA1_lag01",	"ws-buoyKMA2_lag01",	"ap-buoyKMA2_lag01",	"wh-buoyKMA2_lag01",	"rain1_lag01",	"solarRadiation1_lag01",	"rain2_lag01",	"solarRadiation2_lag01",	"ap-buoyKHOA_lag01",	"wh-buoyKHOA_lag01",	"ws-buoyKHOA_lag01",	"riverHeight_lag01",	"ws-buoyKMA1_lag00",	"ap-buoyKMA1_lag00",	"wh-buoyKMA1_lag00",	"ws-buoyKMA2_lag00",	"ap-buoyKMA2_lag00",	"wh-buoyKMA2_lag00",	"rain1_lag00",	"solarRadiation1_lag00",	"rain2_lag00",	"solarRadiation2_lag00",	"ap-buoyKHOA_lag00",	"wh-buoyKHOA_lag00",	"ws-buoyKHOA_lag00",	"riverHeight_lag00",	"residual_lag06",	"residual_lag05",	"residual_lag04",	"residual_lag03",	"residual_lag02",	"residual_lag01",	"residual_lag00",	"typhoonAP-00",	"typhoonAP-12",	"typhoonAP-24",	"typhoonWS-00",	"typhoonWS-12",	"typhoonWS-24"]
        result['timestamp']=result['timestamp']+datetime.timedelta(hours=6)
        result=result.set_index('timestamp')
        return result

import os
import pathlib
cur_dir=pathlib.Path(os.path.abspath('.'))
def log(date,text):
    log_path = str(pathlib.Path(os.path.abspath('.')).parent.parent)+'/log'
    print(log_path)
    if os.path.isdir(log_path) == False: os.mkdir(log_path)
    open(f'{log_path}/{date[2:]}.txt','a').write(f'{text}\n')

if __name__ == '__main__':
    try:
        r=load(sys.argv[1], sys.argv[2])
        with open(f'{cur_dir.parent.parent}/meta/{sys.argv[2]}_{sys.argv[1]}.pkl', 'wb') as f:
            pickle.dump(r, f)
    except KeyError:
        print(f'{sys.argv[2]}_failed to load dataframe')
        log(sys.argv[1][2:8],f'{sys.argv[2]}_failed to load dataframe')
    except IndexError:
        print(f'{sys.argv[2]}_입력시간 데이터 없음')
        log(sys.argv[1][2:8],f'{sys.argv[2]}_입력시간 데이터 없음')
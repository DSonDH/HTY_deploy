'''
수치모델 경로 지정
날짜 자동화
데이터베이스 인풋
'''

from netCDF4 import Dataset as NetCDFFile
import datetime
from datetime import timedelta
import numpy as np
import os
import pandas as pd
import psycopg2
from sqlalchemy import create_engine
import pathlib
import sys

lat_lon_dict = {
    "east_namhae":(34.222,128.419),
    "incheon":(37.24,126.02),
    "janghang":(36.25,125.75),
    "tongyeong":(34.77,128.9),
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

def read_wrf(cnt_file):
    nc=NetCDFFile(cnt_file)
    # for i in nc.variables:
    #     print(nc.variables[i])
    nc_lat=nc.variables['lat_rho'][:]
    nc_lon=nc.variables['lon_rho'][:]
    nc_u=nc.variables['Uwind'][:]
    nc_v=nc.variables['Vwind'][:]
    nc_p=nc.variables['Pair'][:]
    nc_time=nc.variables['ocean_time'][:]
    nc.close()
    #c_time2=[round((datetime(1968,5,23)+timedelta(seconds=int(i))-datetime(1900,1,1)).total_seconds()/60/60) for i in c_time]
    return nc_lat,nc_lon,nc_u,nc_v,nc_p,nc_time

def add_wrf(date):
    try:
        dbConnection=alchemyEngine.connect()
    except:
        print(f"wrf_wsap.py_db connection failed")
        log(date,f"wrf_wsap.py_db connection failed")
        exit()
    today=datetime.datetime.strptime(date,"%Y%m%d")
    yesterday=datetime.datetime.strftime(today-datetime.timedelta(days=1),"%Y%m%d")
    tomorrow=datetime.datetime.strftime(today+datetime.timedelta(days=1),"%Y-%m-%d")
    today=datetime.datetime.strftime(today,"%Y-%m-%d")
    # day_ago_2 = '20231228'
    # today = '20231230'    

    fol_path=f'/home/cmk/share/waterlevel/suchi/wrf/'
    target_path=''
    file_lst=os.listdir(fol_path)
    for file in file_lst:
        if 'wrfdm2_'+yesterday in file:
            target_path=fol_path+file

    wrf = read_wrf(target_path)
    print(datetime.datetime(1968,5,23,00,00,00)+datetime.timedelta(seconds=wrf[5][0]))
    # print(wrf[0])
    ws_lst=[]
    ap_lst=[]
    count=0
    for i in lat_lon_dict.keys():
        lat_bool = np.abs(np.array(wrf[0])-lat_lon_dict[i][0])<0.5
        lon_bool = np.abs(np.array(wrf[1])-lat_lon_dict[i][1])<0.5
        latlon_bool = lat_bool & lon_bool
        ws_lst_t=[]
        ap_lst_t=[]
        for j in range(len(wrf[2])):
            ws=np.power(np.power(wrf[2][j][latlon_bool],2)+np.power(wrf[3][j][latlon_bool],2),0.5).mean()
            ap=wrf[4][j][latlon_bool].mean()
            ws_lst_t.append(ws)
            ap_lst_t.append(ap)
            #print(ws, ap)
        ws_lst_t=ws_lst_t[10:34]
        ap_lst_t=ap_lst_t[10:34]
        ws_lst.append(ws_lst_t)
        ap_lst.append(ap_lst_t)

    obs_lst = ['KG_0025', 'DT_0001', 'DT_0024', 'DT_0014']
    for i in range(4):
        df_ws = pd.DataFrame(pd.date_range(start=today+' 01:00:00', end=tomorrow+' 00:00:00', freq='H'))
        df_ap = pd.DataFrame(pd.date_range(start=today+' 01:00:00', end=tomorrow+' 00:00:00', freq='H'))
        df_ws.columns=['timestamp']
        df_ap.columns=['timestamp']

        df_ws['source']='wrf_ws'
        df_ws['obs_post_id']=obs_lst[i]
        df_ws['item_code']='ws'
        df_ws['value']=ws_lst[i]
        df_ws['value']=round(df_ws['value'],3)
        df_ws.dropna(inplace=True)

        df_ap['source']='wrf_ap'
        df_ap['obs_post_id']=obs_lst[i]
        df_ap['item_code']='ap'
        df_ap['value']=ap_lst[i]
        df_ap['value']=round(df_ap['value'],3)
        df_ap.dropna(inplace=True)

        print(df_ws)
        print(df_ap)
        df_ws.to_sql('twh_input', dbConnection, if_exists="append", index=False)
        df_ap.to_sql('twh_input', dbConnection, if_exists="append", index=False)

if __name__ == "__main__":
    add_wrf(sys.argv[1])
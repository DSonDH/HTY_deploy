import cx_Oracle
import pandas as pd
import os
import datetime
from sqlalchemy import create_engine
import psycopg2
import sys

LOCATION=r'C:\instantclient_21_12'
os.environ["PATH"]=LOCATION+';'+os.environ["PATH"]


ocean_db_user = 'ocean'
ocean_db_password = 'ocean'
ocean_db_host_product = '192.168.120.251'
ocean_db_dbname = 'docker'
ocean_db_port='1524'

user = 'cmk'
password = 'ust21'
host_product = '192.168.121.234'
dbname = 'tWH'
port='5432'
table_name = 'twh_input'

oracleConnect=cx_Oracle.connect(ocean_db_user, ocean_db_password, f"{ocean_db_host_product}:{ocean_db_port}/EE.oracle.docker")
oracleCursor=oracleConnect.cursor

alchemyEngine1 = create_engine('postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}'.format(dbname=dbname,
                                        user=user,
                                        host=host_product,
                                        password=password,
                                        port=port,
                                        table_nm = table_name))
try:
    dbConnection1=alchemyEngine1.connect()
except:
    exit()

def khoa(date, id):
    tomorrow2=datetime.datetime.strptime(date,'%Y%m%d')+datetime.timedelta(days=1)
    tomorrow2=datetime.datetime.strftime(tomorrow2,'%Y%m%d')
    
    oracleSql=f"SELECT OBS_TIME, MOSE_HF_SIGNIFI_WAVE_HEIGHT, AIR_PRES, AIR_PRES2, WIND_SPEED FROM GD_OBS_VBU WHERE OBS_POST_ID = '{id}'"
    khoa=pd.read_sql(sql=oracleSql, con=oracleConnect)
    
    khoa=khoa[khoa['OBS_TIME'].between(f'{date} 01:00:00',f'{tomorrow2} 00:00:00')].sort_values('OBS_TIME').reset_index(drop=True)
    if khoa.loc[0,['OBS_TIME']].values[0].strftime('%H%M%S')!='010000':
        khoa=pd.concat([khoa,pd.DataFrame({'OBS_TIME':[datetime.datetime.strptime(date+'010000','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    if khoa.loc[len(khoa)-1,['OBS_TIME']].values[0].strftime('%H%M%S')!='000000':
        khoa=pd.concat([khoa,pd.DataFrame({'OBS_TIME':[datetime.datetime.strptime(tomorrow2+'000000','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    
    khoa.sort_values('OBS_TIME',inplace=True)
    khoa['MOSE_HF_SIGNIFI_WAVE_HEIGHT']=khoa['MOSE_HF_SIGNIFI_WAVE_HEIGHT'].interpolate()
    khoa['AIR_PRES']=khoa['AIR_PRES'].interpolate()
    khoa['AIR_PRES2']=khoa['AIR_PRES2'].interpolate()
    khoa['WIND_SPEED']=khoa['WIND_SPEED'].interpolate()
    khoa=khoa.set_index('OBS_TIME')
    khoa=khoa.resample(rule='H').last()
    khoa=khoa.reset_index(drop=False)
    khoa.ffill(inplace=True)
    khoa.bfill(inplace=True)

    khoa['AIR_PRESS']=(khoa['AIR_PRES']+khoa['AIR_PRES2'])/2
    khoa.rename(columns={'OBS_TIME':'timestamp'},inplace=True)
    tide.rename(columns={'MOSE_HF_SIGNIFI_WAVE_HEIGHT':'khoa_wh'},inplace=True)
    tide.rename(columns={'AIR_PRESS':'khoa_ap'},inplace=True)
    tide.rename(columns={'WIND_SPEED':'khoa_ws'},inplace=True)

    tide['obs_post_id']=id

    khoa_ws=tide['timestamp', 'khoa_ws', 'obs_post_id'].copy()
    khoa_ws['source']='khoa_ws'
    khoa_ws['item_code']='khoa_ws'
    khoa_ws.to_sql('twh_input',dbConnection1,if_exists="append",index=False)
    print(khoa_ws)

    khoa_ap=tide['timestamp', 'khoa_ap', 'obs_post_id'].copy()
    khoa_ap['source']='khoa_ap'
    khoa_ap['item_code']='khoa_ap'
    khoa_ap.to_sql('twh_input',dbConnection1,if_exists="append",index=False)
    print(khoa_ap)

    khoa_wh=tide['timestamp', 'khoa_wh', 'obs_post_id'].copy()
    khoa_wh['source']='khoa_wh'
    khoa_wh['item_code']='khoa_wh'
    khoa_wh.to_sql('twh_input',dbConnection1,if_exists="append",index=False)
    print(khoa_wh)

def tide(date, id):
    tomorrow2=datetime.datetime.strptime(date,'%Y%m%d')+datetime.timedelta(days=1)
    tomorrow2=datetime.datetime.strftime(tomorrow2,'%Y%m%d')
    
    oracleSql=f"SELECT OBS_TIME, TIDE_VAL FROM GO_TIDE_DATA WHERE OBS_POST_ID = '{id}'"
    tide=pd.read_sql(sql=oracleSql, con=oracleConnect)
    
    tide=tide[tide['OBS_TIME'].between(f'{date} 01:00:00',f'{tomorrow2} 00:00:00')].sort_values('OBS_TIME').reset_index(drop=True)
    if tide.loc[0,['OBS_TIME']].values[0].strftime('%H%M%S')!='010000':
        tide=pd.concat([tide,pd.DataFrame({'OBS_TIME':[datetime.datetime.strptime(date+'010000','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    if tide.loc[len(tide)-1,['OBS_TIME']].values[0].strftime('%H%M%S')!='000000':
        tide=pd.concat([tide,pd.DataFrame({'OBS_TIME':[datetime.datetime.strptime(tomorrow2+'000000','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    
    tide.sort_values('OBS_TIME',inplace=True)
    tide['TIDE_VAL']=tide['TIDE_VAL'].interpolate()
    tide=tide.set_index('OBS_TIME')
    tide=tide.resample(rule='H').last()
    tide=tide.reset_index(drop=False)
    tide.ffill(inplace=True)
    tide.bfill(inplace=True)

    tide.rename(columns={'OBS_TIME':'timestamp'},inplace=True)
    tide['source']='khoa_tide'
    tide['obs_post_id']=id
    tide['item_code']='khoa_tide'
    tide.rename(columns={'TIDE_VAL':'value'},inplace=True)
    tide.to_sql('twh_input',dbConnection1,if_exists="append",index=False)

    print(tide)

def tide_pre(date, id):
    tomorrow2=datetime.datetime.strptime(date,'%Y%m%d')+datetime.timedelta(days=2)
    tomorrow2=datetime.datetime.strftime(tomorrow2,'%Y%m%d')
    
    oracleSql=f"SELECT OBS_TIME, TIDE_PRE_VAL FROM GO_TIDE_PRE_DATA WHERE OBS_POST_ID = '{id}'"
    tide_pre=pd.read_sql(sql=oracleSql, con=oracleConnect)
    
    tide_pre=tide_pre[tide_pre['OBS_TIME'].between(f'{date} 01:00:00',f'{tomorrow2} 00:00:00')].sort_values('OBS_TIME').reset_index(drop=True)
    if tide_pre.loc[0,['OBS_TIME']].values[0].strftime('%H%M%S')!='010000':
        tide_pre=pd.concat([tide_pre,pd.DataFrame({'OBS_TIME':[datetime.datetime.strptime(date+'010000','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    if tide_pre.loc[len(tide_pre)-1,['OBS_TIME']].values[0].strftime('%H')!='00':
        tide_pre=pd.concat([tide_pre,pd.DataFrame({'OBS_TIME':[datetime.datetime.strptime(tomorrow2+'000000','%Y%m%d%H%M%S')]})],axis=0,ignore_index=True)
    
    tide_pre.sort_values('OBS_TIME',inplace=True)
    tide_pre['TIDE_PRE_VAL']=tide_pre['TIDE_PRE_VAL'].interpolate()
    tide_pre=tide_pre.set_index('OBS_TIME')
    tide_pre=tide_pre.resample(rule='H').last()
    tide_pre=tide_pre.reset_index(drop=False)
    tide_pre.ffill(inplace=True)
    tide_pre.bfill(inplace=True)

    tide_pre.rename(columns={'OBS_TIME':'timestamp'},inplace=True)
    tide_pre['source']='khoa_tide_astro'
    tide_pre['obs_post_id']=id
    tide_pre['item_code']='khoa_tide_astro'
    tide_pre.rename(columns={'TIDE_PRE_VAL':'value'},inplace=True)
    tide_pre.to_sql('twh_input',dbConnection1,if_exists="append",index=False)

    print(tide_pre)

if __name__ == '__main__':
    khoa(sys.argv[1], 'KG_0025')
    for station in ['DT_0001', 'DT_0024', 'DT_0014']:
        tide(sys.argv[1], station)
        tide_pre(sys.argv[1], station)
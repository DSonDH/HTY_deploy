import numpy as np
import pandas as pd
import datetime
import netCDF4 as nc
import datetime

wrfpath = "D:/2024/HTY/Data/data_numerical_model_sample/wrfout_d02_2024070106.nc"
swanpath = "D:/2024/HTY/Data/data_numerical_model_sample/L4_WA_2024070112.nc"
mohidpath = "D:/2024/HTY/Data/data_numerical_model_sample/Mohid2k_2024070112.nc"

data_m = nc.Dataset(mohidpath)
data_w = nc.Dataset(wrfpath)
data_s = nc.Dataset(swanpath)

# FIXME 한글 경로이름은 못읽음 !!!
data_mlon = data_m["lon_rho"][0, :]
data_mlat = data_m["lat_rho"][:, 0]
data_mtime = data_m["ocean_time"][:]
data_mtimeaaa = np.round(data_mtime)
data_mtime2 = [
    datetime.datetime(1968, 5, 23, 0, 0) + datetime.timedelta(seconds=hour)
    for hour in data_mtimeaaa
]
print(data_mtime2)  # 72 + 1시간


data_wlon = data_w["XLON"][0, :, :]
data_wlat = data_w["XLAT"][0, :, :]
data_wtime = data_w["TIME"][:]  # [33:79]
print(data_wtime)

data_wu = data_w["U10"][33:79, :, :]  # 바람 u
data_wv = data_w["V10"][33:79, :, :]  # 바람 v
data_wpress = data_w["PSFC"][33:79, :, :]  # 기압


data_stime = data_s["tim"][:]  # data_s["tim"][27:73]
data_stime = [
    datetime.datetime(1, 1, 1, 9, 0) + datetime.timedelta(days=data_stime[i] - 1)
    for i in range(len(data_stime))
]
data_slon = data_s["lon"][:]
data_slat = data_s["lat"][:]
data_sswh = data_s["Hs"][27:73, :, :]
# FIXME: Tm이랑 이전 시간의 nc에서 읽은 다른 변수가 가리키는 값이 유사해서 그냥 씀
if "Tm" not in data_s.variables:
    data_stpk = data_s["Tp"][27:73, :, :]
else:
    data_stpk = data_s["Tm"][27:73, :, :]
data_svdir = data_s["wdir"][27:73, :, :]

print(data_stime)  # 72 + 1시간

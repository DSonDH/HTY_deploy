#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Mon Jun 19 11:24:35 2023

@author: opr
"""

import numpy as np
import pandas as pd
import datetime

# from ttide.t_tide import t_tide
# from matplotlib import dates
# import matplotlib.ticker as ticker
# import matplotlib.dates as mdates
# import re
# import matplotlib.pyplot as plt
import os

# import glob
import netCDF4 as nc
import datetime

# from matplotlib import dates
# import matplotlib.ticker as ticker
# import matplotlib.dates as mdates
# import sys
# from scipy.interpolate import InterpolatedUnivariateSpline
# from sklearn.metrics import r2_score
# from sklearn.metrics import mean_squared_error
# from sklearn.metrics import mean_squared_log_error
# import math
# from pyinterpolate import kriging
# from pyinterpolate import idw
# from scipy.interpolate import griddata
# from mpl_toolkits.basemap import Basemap
# import h5py


""" 코드 돌리는데 필요한 자료
mohidpath + 'Mohid2k_'+in_date+'12.nc'
wrfpath + 'wrfout_d02_'+in_date+'06.nc'
swanpath + 'L4_WA_'+in_date+'12.nc'

손두환 코멘트: 시간 변환하게 뭔가 파일명이랑 딱 안맞아떨어지는 느낌이 있음.. 일단 그냥 씀
근데 코드 수정해야함 ㅠ nc파일 설명이랑 코드 구현이랑 매치가 안됬음.
근데 swan data는 그래도 파일명이랑 안맞는 느낌? 

그리고 코드 변수명 최악임.
"""

wrfpath = "D:/2024/HTY/Data/data_numerical_model/"
swanpath = "D:/2024/HTY/Data/data_numerical_model/"
mohidpath = "D:/2024/HTY/Data/data_numerical_model/"
ocode = "save/miscellaneous/"
output_path = "save/miscellaneous/output_all4land/"

code = pd.read_csv(
    ocode + "threshold_input_v6.csv", sep=",", header=1, encoding="utf-8"
)


# Generate dates from 20240701 to 20240930
start_date = datetime.datetime.strptime("20240820", "%Y%m%d")  # FIXME
end_date = datetime.datetime.strptime("20240930", "%Y%m%d")
date_generated = [
    start_date + datetime.timedelta(days=x)
    for x in range(0, (end_date - start_date).days + 1)
]

# Iterate over each date and process the data
for date in date_generated:
    print(f"Processing data for {date.strftime('%Y%m%d')}")
    in_date = date.strftime("%Y%m%d")

    mname = mohidpath + "Mohid2k_" + in_date + "12.nc"
    wname = wrfpath + "wrfout_d02_" + in_date + "06.nc"
    sname = swanpath + "L4_WA_" + in_date + "12.nc"

    data_m = nc.Dataset(mname)
    data_w = nc.Dataset(wname)
    data_s = nc.Dataset(sname)

    # FIXME 한글 경로이름은 못읽음 !!!
    data_mlon = data_m["lon_rho"][0, :]
    data_mlat = data_m["lat_rho"][:, 0]
    data_mtime = data_m["ocean_time"][:]
    data_mtimeaaa = np.round(data_mtime)
    data_mtime2 = [
        # datetime.datetime(1968, 5, 23, 9, 0) + datetime.timedelta(seconds=hour) # TODO:FIXME: 손두환 수정
        datetime.datetime(1968, 5, 23, 0, 0) + datetime.timedelta(seconds=hour)
        for hour in data_mtimeaaa
    ]
    # data_m_time = data_mtime2[3:51]
    # # data_m_time2 = [data_m_time[i].isoformat(timespec='seconds') for i in range(len(data_m_time))]
    # data_motemp = data_m['temp'][3:51,:,:].filled(np.nan)
    # data_mzeta = data_m['zeta'][3:51,:,:].filled(np.nan)

    # data_wlon = data_w['XLON'][0,:,:]
    # data_wlat = data_w['XLAT'][0,:,:]
    # data_wtime = data_w['TIME'][9:57]
    # data_wu = data_w['U10'][9:57,:,:]
    # data_wv = data_w['V10'][9:57,:,:]
    # data_wpress = data_w['PSFC'][9:57,:,:]
    # data_wdir = np.mod(180+np.rad2deg(np.arctan2(data_wu,data_wv)),360)

    # aaa = data_wu**2
    # bbb = data_wv**2
    # ccc = aaa + bbb
    # ddd = ccc**0.5
    # data_wspd = ddd
    # del aaa,bbb,ccc,ddd

    # data_slon = data_s['lon'][0,:]
    # data_slat = data_s['lat'][:,0]
    # data_stime = data_s['tim'][3:51]
    # aaa = [datetime.datetime(1,1,1,9,0)+datetime.timedelta(days=data_stime[i]-1) for i in range(len(data_stime))]
    # data_sswh = data_s['Hs'][3:51,:,:]
    # data_stpk = data_s['Tm'][3:51,:,:]
    # data_svdir = data_s['wdir'][3:51,:,:]

    data_m_time = data_mtime2[27:73]
    # data_m_time2 = [data_m_time[i].isoformat(timespec='seconds') for i in range(len(data_m_time))]
    data_motemp = data_m["temp"][27:73, :, :].filled(np.nan)
    data_mzeta = data_m["zeta"][27:73, :, :].filled(np.nan)

    data_wlon = data_w["XLON"][0, :, :]
    data_wlat = data_w["XLAT"][0, :, :]
    data_wtime = data_w["TIME"][33:79]
    data_wu = data_w["U10"][33:79, :, :]
    data_wv = data_w["V10"][33:79, :, :]
    data_wpress = data_w["PSFC"][33:79, :, :]
    data_wdir = np.mod(180 + np.rad2deg(np.arctan2(data_wu, data_wv)), 360)

    aaa = data_wu**2
    bbb = data_wv**2
    ccc = aaa + bbb
    ddd = ccc**0.5
    data_wspd = ddd
    del aaa, bbb, ccc, ddd

    data_slon = data_s["lon"][0, :]
    data_slat = data_s["lat"][:, 0]
    data_stime = data_s["tim"][27:73]
    aaa = [
        datetime.datetime(1, 1, 1, 9, 0) + datetime.timedelta(days=data_stime[i] - 1)
        for i in range(len(data_stime))
    ]

    data_sswh = data_s["Hs"][27:73, :, :]
    # FIXME: Tm이랑 이전 시간의 nc에서 읽은 다른 변수가 가리키는 값이 유사해서 그냥 씀
    if "Tm" not in data_s.variables:
        print(f"Using Tp instead of Tm for {in_date}")
        data_stpk = data_s["Tp"][27:73, :, :]
    else:
        data_stpk = data_s["Tm"][27:73, :, :]
    data_svdir = data_s["wdir"][27:73, :, :]

    op_1 = np.zeros((len(code), 46))
    op_name = pd.DataFrame(index=range(len(code)), columns=["varsname"])
    for i in range(len(code)):

        if code.obstype[i] == 1:
            # print("tide")
            vn = "zeta"
            m_vars = data_mzeta
            m_lat = data_mlat
            m_lon = data_mlon

            olat = code.lat[i]
            olon = code.lon[i]
            bbb = np.array(abs(m_lat - olat))
            ccc = np.array(abs(m_lon - olon))
            bbb2 = np.where(bbb == min(bbb))
            ccc2 = np.where(ccc == min(ccc))
            m_vars2 = m_vars[
                :, bbb2[0][0] - 4 : bbb2[0][0] + 5, ccc2[0][0] - 4 : ccc2[0][0] + 5
            ]
            m_vars3 = np.zeros(len(m_vars2[:, 0, 0]))
            m_vars3[:] = np.nan
            for t in range(len(m_vars2[:, 0, 0])):
                aa = np.concatenate(m_vars2[t, :, :])
                bb = np.where(aa < -10000)
                cc = bb[0]
                dd = aa
                dd[cc] = np.nan
                m_vars3[t] = np.nanmean(dd)

            m_vars4 = m_vars3 * 100
            m_vars5 = m_vars4 + abs(np.nanmin(m_vars4))
            m_vars3 = m_vars4 + np.nanmean(m_vars5)
            m_vars3 = np.round(m_vars3, 1)

        elif code.obstype[i] == 2:
            # print("press")
            vn = "PSFC"
            m_vars = data_wpress
            m_lat = data_wlat
            m_lon = data_wlon
            olat = code.lat[i]
            olon = code.lon[i]
            aaa = np.concatenate(m_lat)
            bbb = np.array(abs(aaa - olat))
            aaa2 = np.concatenate(m_lon)
            bbb2 = np.array(abs(aaa2 - olon))
            ab = (bbb**2 + bbb2**2) ** 0.5
            ccc = np.where(ab == min(ab))
            ddd = ccc[0][0] // 360
            eee = ccc[0][0] % 360
            m_vars2 = m_vars[:, ddd - 4 : ddd + 5, eee - 4 : eee + 5]
            m_vars3 = np.zeros(len(m_vars2[:, 0, 0]))
            m_vars3[:] = np.nan
            for t in range(len(m_vars2[:, 0, 0])):
                aa = np.concatenate(m_vars2[t, :, :])
                bb = np.where(aa > 10000000)
                cc = bb[0]
                dd = aa
                dd[cc] = np.nan
                m_vars3[t] = np.nanmean(dd) * 0.01
            m_vars3 = np.round(m_vars3, 1)

        elif code.obstype[i] == 3:
            # print("tpk")
            vn = "tp"
            m_vars = data_stpk
            m_lat = data_slat
            m_lon = data_slon

            olat = code.lat[i]
            olon = code.lon[i]
            bbb = np.array(abs(m_lat - olat))
            ccc = np.array(abs(m_lon - olon))
            bbb2 = np.where(bbb == min(bbb))
            ccc2 = np.where(ccc == min(ccc))
            m_vars2 = m_vars[
                :, bbb2[0][0] - 4 : bbb2[0][0] + 5, ccc2[0][0] - 4 : ccc2[0][0] + 5
            ]
            m_vars3 = np.zeros(len(m_vars2[:, 0, 0]))
            m_vars3[:] = np.nan
            for t in range(len(m_vars2[:, 0, 0])):
                aa = np.concatenate(m_vars2[t, :, :])
                bb = np.where(aa == 0)
                cc = bb[0]
                dd = aa
                dd[cc] = np.nan
                m_vars3[t] = np.nanmean(dd)
            m_vars3 = np.round(m_vars3, 1)

        elif code.obstype[i] == 4:
            # print("swh")
            vn = "Hm"
            m_vars = data_sswh
            m_lat = data_slat
            m_lon = data_slon

            olat = code.lat[i]
            olon = code.lon[i]
            bbb = np.array(abs(m_lat - olat))
            ccc = np.array(abs(m_lon - olon))
            bbb2 = np.where(bbb == min(bbb))
            ccc2 = np.where(ccc == min(ccc))
            m_vars2 = m_vars[
                :, bbb2[0][0] - 4 : bbb2[0][0] + 5, ccc2[0][0] - 4 : ccc2[0][0] + 5
            ]
            m_vars3 = np.zeros(len(m_vars2[:, 0, 0]))
            m_vars3[:] = np.nan
            for t in range(len(m_vars2[:, 0, 0])):
                aa = np.concatenate(m_vars2[t, :, :])
                bb = np.where(aa == 0)
                cc = bb[0]
                dd = aa
                dd[cc] = np.nan
                m_vars3[t] = np.nanmean(dd)
            m_vars3 = np.round(m_vars3, 1)

        elif code.obstype[i] == 5:
            # print("wspd")
            vn = "U10V10"
            m_vars = data_wspd
            m_lat = data_wlat
            m_lon = data_wlon
            olat = code.lat[i]
            olon = code.lon[i]
            aaa = np.concatenate(m_lat)
            bbb = np.array(abs(aaa - olat))
            aaa2 = np.concatenate(m_lon)
            bbb2 = np.array(abs(aaa2 - olon))
            ab = (bbb**2 + bbb2**2) ** 0.5
            ccc = np.where(ab == min(ab))
            ddd = ccc[0][0] // 360
            eee = ccc[0][0] % 360
            m_vars2 = m_vars[:, ddd - 4 : ddd + 5, eee - 4 : eee + 5]
            m_vars3 = np.zeros(len(m_vars2[:, 0, 0]))
            m_vars3[:] = np.nan
            for t in range(len(m_vars2[:, 0, 0])):
                aa = np.concatenate(m_vars2[t, :, :])
                bb = np.where(aa > 10000000)
                cc = bb[0]
                dd = aa
                dd[cc] = np.nan
                m_vars3[t] = np.nanmean(dd)
            m_vars3 = np.round(m_vars3, 1)

        elif code.obstype[i] == 6:
            # print("wdir")
            vn = "U10V10"
            m_vars = data_wdir
            m_lat = data_wlat
            m_lon = data_wlon
            olat = code.lat[i]
            olon = code.lon[i]
            aaa = np.concatenate(m_lat)
            bbb = np.array(abs(aaa - olat))
            aaa2 = np.concatenate(m_lon)
            bbb2 = np.array(abs(aaa2 - olon))
            ab = (bbb**2 + bbb2**2) ** 0.5
            ccc = np.where(ab == min(ab))
            ddd = ccc[0][0] // 360
            eee = ccc[0][0] % 360
            m_vars2 = m_vars[:, ddd - 4 : ddd + 5, eee - 4 : eee + 5]
            m_vars3 = np.zeros(len(m_vars2[:, 0, 0]))
            m_vars3[:] = np.nan
            for t in range(len(m_vars2[:, 0, 0])):
                aa = np.concatenate(m_vars2[t, :, :])
                bb = np.where(aa > 10000000)
                cc = bb[0]
                dd = aa
                dd[cc] = np.nan
                m_vars3[t] = np.nanmean(dd)
            m_vars3 = np.round(m_vars3, 1)

        elif code.obstype[i] == 7:
            # print("otemp")
            vn = "temp"
            m_vars = data_motemp
            m_lat = data_mlat
            m_lon = data_mlon

            olat = code.lat[i]
            olon = code.lon[i]
            bbb = np.array(abs(m_lat - olat))
            ccc = np.array(abs(m_lon - olon))
            bbb2 = np.where(bbb == min(bbb))
            ccc2 = np.where(ccc == min(ccc))
            m_vars2 = m_vars[
                :, bbb2[0][0] - 4 : bbb2[0][0] + 5, ccc2[0][0] - 4 : ccc2[0][0] + 5
            ]
            m_vars3 = np.zeros(len(m_vars2[:, 0, 0]))
            m_vars3[:] = np.nan
            for t in range(len(m_vars2[:, 0, 0])):
                aa = np.concatenate(m_vars2[t, :, :])
                bb = np.where(aa < -10000)
                cc = bb[0]
                dd = aa
                dd[cc] = np.nan
                m_vars3[t] = np.nanmean(dd)
            m_vars3 = np.round(m_vars3, 1)

        else:
            print("error")

        op_1[i] = m_vars3
        op_name.varsname[i] = vn

    aaaa = pd.DataFrame(op_1)
    op_2 = pd.concat([code, op_name, aaaa], axis=1)
    op_2.to_csv(
        output_path + "model_timeseries_" + in_date + "_for_alarm_v6.csv",
        encoding="euc-kr",
    )

    dp_table = pd.DataFrame(
        index=range(26 * 7),
        columns=["areanum", "obscode", "st_name", "varscode", "varsname"],
    )
    dp_ts = [
        "DT-0032",
        "DT-0001",
        "DT-0067",
        "DT-0051",
        "DT-0018",
        "DT-0068",
        "DT-0003",
        "DT-0007",
        "DT-0028",
        "DT-0027",
        "DT-0026",
        "DT-0014",
        "DT-0062",
        "DT-0063",
        "DT-0063",
        "DT-0020",
        "DT-0091",
        "DT-0011",
        "DT-0006",
        "DT-0012",
        "DT-0012",
        "DT-0013",
        "DT-0004",
        "DT-0023",
        "DT-0010",
        "DT-0022",
    ]
    dp_vars = ["tide", "press", "Tp", "swh", "wspd", "wdir", "temp"]
    dp_vars_code = [1, 2, 3, 4, 5, 6, 7]

    dp_vars_data = np.zeros((26 * 7, 46))

    for i in range(26):
        i1 = i * 7

        tsts = np.zeros((7, 46))
        aaaa = code[code.code == dp_ts[i]]
        aaaa.reset_index(inplace=True)
        tsname = aaaa.tsname[0]
        tslat = aaaa.lat[0]
        tslon = aaaa.lon[0]

        # find mohid lat lon index
        m_lat = data_mlat
        m_lon = data_mlon
        bbb = np.array(abs(m_lat - tslat))
        ccc = np.array(abs(m_lon - tslon))
        bbb2 = np.where(bbb == min(bbb))
        ccc2 = np.where(ccc == min(ccc))
        dp_mlatind = bbb2[0][0]
        dp_mlonind = ccc2[0][0]
        del m_lat, m_lon, bbb, bbb2, ccc, ccc2

        # find wrf lat lon index
        m_lat = data_wlat
        m_lon = data_wlon
        aaa = np.concatenate(m_lat)
        aaa2 = np.concatenate(m_lon)
        bbb = np.array(abs(aaa - tslat))
        bbb2 = np.array(abs(aaa2 - tslon))
        ab = (bbb**2 + bbb2**2) ** 0.5
        ccc = np.where(ab == min(ab))
        dp_wlatind = ccc[0][0] // 360
        dp_wlonind = ccc[0][0] % 360
        del m_lat, m_lon, aaa, aaa2, bbb, bbb2, ab, ccc

        # find swan lat lon index
        m_lat = data_slat
        m_lon = data_slon
        bbb = np.array(abs(m_lat - tslat))
        ccc = np.array(abs(m_lon - tslon))
        bbb2 = np.where(bbb == min(bbb))
        ccc2 = np.where(ccc == min(ccc))
        dp_slatind = bbb2[0][0]
        dp_slonind = ccc2[0][0]

        #### make tide ####
        z1 = data_mzeta[
            :, dp_mlatind - 4 : dp_mlatind + 5, dp_mlonind - 4 : dp_mlonind + 5
        ]
        z2 = np.zeros(len(z1[:, 0, 0]))
        for k in range(len(z1[:, 0, 0])):
            aa = np.concatenate(z1[k, :, :])
            bb = np.where(aa < -10000)
            cc = bb[0]
            dd = aa
            dd[cc] = np.nan
            z2[k] = np.nanmean(dd)
            del aa, bb, cc, dd
        z3 = z2 * 100
        z4 = z3 + abs(np.nanmin(z3))
        z5 = z3 + np.nanmean(z4)
        dp_zeta = np.round(z5, 1)
        del z1, z2, z3, z4, z5

        #### make temp
        z1 = data_motemp[
            :, dp_mlatind - 4 : dp_mlatind + 5, dp_mlonind - 4 : dp_mlonind + 5
        ]
        z2 = np.zeros(len(z1[:, 0, 0]))
        for k in range(len(z1[:, 0, 0])):
            aa = np.concatenate(z1[k, :, :])
            bb = np.where(aa < -10000)
            cc = bb[0]
            dd = aa
            dd[cc] = np.nan
            z2[k] = np.nanmean(dd)
            del aa, bb, cc, dd
        dp_temp = np.round(z2, 1)
        del z1, z2

        #### make wspeed, wdir, press
        z1 = data_wpress[
            :, dp_wlatind - 2 : dp_wlatind + 3, dp_wlonind - 2 : dp_wlonind + 3
        ]
        x1 = data_wspd[
            :, dp_wlatind - 2 : dp_wlatind + 3, dp_wlonind - 2 : dp_wlonind + 3
        ]
        z2 = np.zeros(len(z1[:, 0, 0]))
        x2 = np.zeros(len(z1[:, 0, 0]))

        for t in range(len(z1[:, 0, 0])):
            aa = np.concatenate(z1[t, :, :])
            aa2 = np.concatenate(x1[t, :, :])
            bb = np.where(aa > 10000000)
            bb2 = np.where(aa > 10000000)
            cc = bb[0]
            cc2 = bb2[0]
            dd = aa
            dd2 = aa2
            dd[cc] = np.nan
            dd2[cc2] = np.nan
            z2[t] = np.nanmean(dd) * 0.01
            x2[t] = np.nanmean(dd2)
            del t, aa, aa2, bb, bb2, cc, cc2, dd, dd2
        dp_wpress = np.round(z2, 1)
        dp_wspd = np.round(x2, 1)
        dpdp = data_wdir[:, dp_wlatind, dp_wlonind].data
        # dp_wdir = np.round(dpdp,1)
        dp_wdir = [int(dpdp[kk]) for kk in range(len(dpdp))]
        del z1, z2, x1, x2, dpdp

        #### make tpk, swh
        z1 = data_sswh[
            :, dp_slatind - 9 : dp_slatind + 10, dp_slonind - 9 : dp_slonind + 10
        ]
        x1 = data_stpk[
            :, dp_slatind - 9 : dp_slatind + 10, dp_slonind - 9 : dp_slonind + 10
        ]
        z2 = np.zeros(len(z1[:, 0, 0]))
        x2 = np.zeros(len(z1[:, 0, 0]))

        for t in range(len(z1[:, 0, 0])):
            aa = np.concatenate(z1[t, :, :])
            aa2 = np.concatenate(x1[t, :, :])
            bb = np.where(aa == 0)
            bb2 = np.where(aa == 0)
            cc = bb[0]
            cc2 = bb2[0]
            dd = aa
            dd2 = aa2
            dd[cc] = np.nan
            dd2[cc2] = np.nan
            z2[t] = np.nanmean(dd)  # FIXME: RuntimeWarning: Mean of empty slice
            x2[t] = np.nanmean(dd2)  # TODO: RuntimeWarning: Mean of empty slice
            del t, aa, aa2, bb, bb2, cc, cc2, dd, dd2
        dp_swh = np.round(z2, 1)
        dp_tpk = np.round(x2, 1)
        del z1, z2, x1, x2

        #####
        dp_varsdata = np.zeros((7, 46))
        dp_varsdata[0] = dp_zeta
        dp_varsdata[1] = dp_wpress
        dp_varsdata[2] = dp_tpk
        dp_varsdata[3] = dp_swh
        dp_varsdata[4] = dp_wspd
        dp_varsdata[5] = dp_wdir
        dp_varsdata[6] = dp_temp

        ## swh error broke
        #####

        for t in range(i1, i1 + 7):
            # print(t)
            dp_table.areanum[t] = i + 1
            dp_table.obscode[t] = dp_ts[i]
            dp_table.varscode[t] = dp_vars_code[t % 7]
            dp_table.varsname[t] = dp_vars[t % 7]
            dp_table.st_name[t] = tsname
            # dp_vars_data[i1+t] = dp_varsdata[t]

        for aa in range(len(dp_varsdata)):
            dp_vars_data[i1 + aa] = dp_varsdata[aa]

    bbbb = pd.DataFrame(dp_vars_data)
    op_3 = pd.concat([dp_table, bbbb], axis=1)
    op_3.to_csv(
        output_path + "model_timeseries_" + in_date + "_for_area_v6.csv",
        encoding="euc-kr",
    )

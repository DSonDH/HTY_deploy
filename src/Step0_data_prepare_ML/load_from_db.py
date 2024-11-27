import sys
import psycopg2
import warnings

warnings.filterwarnings(action="ignore")
import datetime
import numpy as np
import pandas as pd
import pickle

from functools import reduce
from omegaconf import OmegaConf

"""
type1   (khoa_tide)     인천(DT_0001)   장항(DT_0024)   통영(DT_0014)
type2   (khoa_buoy)     통영(KG_0025)
type3   (kma_buoy)      덕적도(22101)   외연도(22108)   칠발도(22102)   거제도(22104)   거문도(22103)
type4   (kma_asos)      강화(201)       인천(112)       부안(243)       정읍(245)       거제(294)       통영(162)
type5   (hrfco_river)   장항(3014670_3012662)
type6   (kma_typhoon)

기존 데이터 순서: kma_buoy  kma_asos    (통영 khoa_buoy)    khoa_tide   (장항 hrfco_river)  kma_typhoon
"""

import os
import pathlib


def load_features(cfg: OmegaConf, station: str):
    pgdb = psycopg2.connect(
        database="tWH", user="cmk", password="ust21", host="localhost", port=5432
    )

    date = cfg.str_date_ymdhm

    # 인천
    if station == "Incheon":
        kma_asos = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_asos' and obs_post_id='201'",
            pgdb,
        )
        kma_asos2 = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_asos' and obs_post_id='112'",
            pgdb,
        )
        kma_asos.columns = ["timestamp", "asos_rain1"]
        kma_asos2.columns = ["timestamp", "asos_rain2"]
        khoa_tide = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide' and obs_post_id='DT_0001'",
            pgdb,
        )
        khoa_tide_astro = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id='DT_0001'",
            pgdb,
        )
        khoa_tide.columns = ["timestamp", "khoa_tide"]
        khoa_tide_astro.columns = ["timestamp", "khoa_tide_astro"]
        kma_buoy_22101_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ws' and obs_post_id='22101'",
            pgdb,
        )
        kma_buoy_22101_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ap' and obs_post_id='22101'",
            pgdb,
        )
        kma_buoy_22101_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_wh' and obs_post_id='22101'",
            pgdb,
        )
        kma_buoy_22108_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ws' and obs_post_id='22108'",
            pgdb,
        )
        kma_buoy_22108_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ap' and obs_post_id='22108'",
            pgdb,
        )
        kma_buoy_22108_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_wh' and obs_post_id='22108'",
            pgdb,
        )

        # 수치모델결측대체
        kma_buoy_DT0001_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ws' and obs_post_id='DT_0001'",
            pgdb,
        )
        kma_buoy_DT0001_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ap' and obs_post_id='DT_0001'",
            pgdb,
        )
        kma_buoy_DT0001_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='cww3_wh' and obs_post_id='DT_0001'",
            pgdb,
        )

        # Timestamp 고정
        kma_buoy_22101_ws = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22101_ws, kma_buoy_DT0001_ws],
        )
        kma_buoy_22101_ap = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22101_ap, kma_buoy_DT0001_ap],
        )
        kma_buoy_22101_wh = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22101_wh, kma_buoy_DT0001_wh],
        )
        kma_buoy_22108_ws = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_ws, kma_buoy_DT0001_ws],
        )
        kma_buoy_22108_ap = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_ap, kma_buoy_DT0001_ap],
        )
        kma_buoy_22108_wh = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_wh, kma_buoy_DT0001_wh],
        )

        # 결측치 replace to nan
        kma_buoy_22101_ws = kma_buoy_22101_ws.replace(-99, np.nan)
        kma_buoy_22101_ap = kma_buoy_22101_ap.replace(-99, np.nan)
        kma_buoy_22101_wh = kma_buoy_22101_wh.replace(-99, np.nan)
        kma_buoy_22108_ws = kma_buoy_22108_ws.replace(-99, np.nan)
        kma_buoy_22108_ap = kma_buoy_22108_ap.replace(-99, np.nan)
        kma_buoy_22108_wh = kma_buoy_22108_wh.replace(-99, np.nan)

        # nan부분 수치모델 df로 대체
        kma_buoy_22101_ws["value_x"] = np.where(
            pd.notnull(kma_buoy_22101_ws["value_x"]) == True,
            kma_buoy_22101_ws["value_x"],
            kma_buoy_22101_ws["value_y"],
        )
        kma_buoy_22101_ap["value_x"] = np.where(
            pd.notnull(kma_buoy_22101_ap["value_x"]) == True,
            kma_buoy_22101_ap["value_x"],
            kma_buoy_22101_ap["value_y"],
        )
        kma_buoy_22101_wh["value_x"] = np.where(
            pd.notnull(kma_buoy_22101_wh["value_x"]) == True,
            kma_buoy_22101_wh["value_x"],
            kma_buoy_22101_wh["value_y"],
        )
        kma_buoy_22108_ws["value_x"] = np.where(
            pd.notnull(kma_buoy_22108_ws["value_x"]) == True,
            kma_buoy_22108_ws["value_x"],
            kma_buoy_22108_ws["value_y"],
        )
        kma_buoy_22108_ap["value_x"] = np.where(
            pd.notnull(kma_buoy_22108_ap["value_x"]) == True,
            kma_buoy_22108_ap["value_x"],
            kma_buoy_22108_ap["value_y"],
        )
        kma_buoy_22108_wh["value_x"] = np.where(
            pd.notnull(kma_buoy_22108_wh["value_x"]) == True,
            kma_buoy_22108_wh["value_x"],
            kma_buoy_22108_wh["value_y"],
        )
        kma_buoy_22101_ws.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22101_ap.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22101_wh.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22108_ws.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22108_ap.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22108_wh.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22101_ws.columns = ["timestamp", "value"]
        kma_buoy_22101_ap.columns = ["timestamp", "value"]
        kma_buoy_22101_wh.columns = ["timestamp", "value"]
        kma_buoy_22108_ws.columns = ["timestamp", "value"]
        kma_buoy_22108_ap.columns = ["timestamp", "value"]
        kma_buoy_22108_wh.columns = ["timestamp", "value"]

        kma_buoy = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22101_ws, kma_buoy_22101_ap, kma_buoy_22101_wh],
        )
        kma_buoy2 = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_ws, kma_buoy_22108_ap, kma_buoy_22108_wh],
        )
        # print(kma_buoy2)
    elif station == "Janghang":
        kma_asos = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_asos' and obs_post_id='243'",
            pgdb,
        )
        kma_asos2 = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_asos' and obs_post_id='245'",
            pgdb,
        )
        kma_asos.columns = ["timestamp", "asos_rain1"]
        kma_asos2.columns = ["timestamp", "asos_rain2"]
        khoa_tide = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide' and obs_post_id='DT_0024'",
            pgdb,
        )
        khoa_tide_astro = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id='DT_0024'",
            pgdb,
        )
        khoa_tide.columns = ["timestamp", "khoa_tide"]
        khoa_tide_astro.columns = ["timestamp", "khoa_tide_astro"]
        kma_buoy_22108_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ws' and obs_post_id='22108'",
            pgdb,
        )
        kma_buoy_22108_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ap' and obs_post_id='22108'",
            pgdb,
        )
        kma_buoy_22108_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_wh' and obs_post_id='22108'",
            pgdb,
        )
        kma_buoy_22102_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ws' and obs_post_id='22102'",
            pgdb,
        )
        kma_buoy_22102_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ap' and obs_post_id='22102'",
            pgdb,
        )
        kma_buoy_22102_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_wh' and obs_post_id='22102'",
            pgdb,
        )

        # 수치모델결측대체
        kma_buoy_DT0024_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ws' and obs_post_id='DT_0024'",
            pgdb,
        )
        kma_buoy_DT0024_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ap' and obs_post_id='DT_0024'",
            pgdb,
        )
        kma_buoy_DT0024_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='cww3_wh' and obs_post_id='DT_0024'",
            pgdb,
        )
        # Timestamp 고정
        kma_buoy_22108_ws = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_ws, kma_buoy_DT0024_ws],
        )
        kma_buoy_22108_ap = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_ap, kma_buoy_DT0024_ap],
        )
        kma_buoy_22108_wh = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_wh, kma_buoy_DT0024_wh],
        )
        kma_buoy_22102_ws = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22102_ws, kma_buoy_DT0024_ws],
        )
        kma_buoy_22102_ap = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22102_ap, kma_buoy_DT0024_ap],
        )
        kma_buoy_22102_wh = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22102_wh, kma_buoy_DT0024_wh],
        )

        # 결측치 replace to nan
        kma_buoy_22108_ws = kma_buoy_22108_ws.replace(-99, np.nan)
        kma_buoy_22108_ap = kma_buoy_22108_ap.replace(-99, np.nan)
        kma_buoy_22108_wh = kma_buoy_22108_wh.replace(-99, np.nan)
        kma_buoy_22102_ws = kma_buoy_22102_ws.replace(-99, np.nan)
        kma_buoy_22102_ap = kma_buoy_22102_ap.replace(-99, np.nan)
        kma_buoy_22102_wh = kma_buoy_22102_wh.replace(-99, np.nan)

        # nan부분 수치모델 df로 대체
        kma_buoy_22108_ws["value_x"] = np.where(
            pd.notnull(kma_buoy_22108_ws["value_x"]) == True,
            kma_buoy_22108_ws["value_x"],
            kma_buoy_22108_ws["value_y"],
        )
        kma_buoy_22108_ap["value_x"] = np.where(
            pd.notnull(kma_buoy_22108_ap["value_x"]) == True,
            kma_buoy_22108_ap["value_x"],
            kma_buoy_22108_ap["value_y"],
        )
        kma_buoy_22108_wh["value_x"] = np.where(
            pd.notnull(kma_buoy_22108_wh["value_x"]) == True,
            kma_buoy_22108_wh["value_x"],
            kma_buoy_22108_wh["value_y"],
        )
        kma_buoy_22102_ws["value_x"] = np.where(
            pd.notnull(kma_buoy_22102_ws["value_x"]) == True,
            kma_buoy_22102_ws["value_x"],
            kma_buoy_22102_ws["value_y"],
        )
        kma_buoy_22102_ap["value_x"] = np.where(
            pd.notnull(kma_buoy_22102_ap["value_x"]) == True,
            kma_buoy_22102_ap["value_x"],
            kma_buoy_22102_ap["value_y"],
        )
        kma_buoy_22102_wh["value_x"] = np.where(
            pd.notnull(kma_buoy_22102_wh["value_x"]) == True,
            kma_buoy_22102_wh["value_x"],
            kma_buoy_22102_wh["value_y"],
        )
        kma_buoy_22108_ws.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22108_ap.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22108_wh.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22102_ws.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22102_ap.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22102_wh.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22108_ws.columns = ["timestamp", "value"]
        kma_buoy_22108_ap.columns = ["timestamp", "value"]
        kma_buoy_22108_wh.columns = ["timestamp", "value"]
        kma_buoy_22102_ws.columns = ["timestamp", "value"]
        kma_buoy_22102_ap.columns = ["timestamp", "value"]
        kma_buoy_22102_wh.columns = ["timestamp", "value"]

        kma_buoy = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22108_ws, kma_buoy_22108_ap, kma_buoy_22108_wh],
        )
        kma_buoy2 = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22102_ws, kma_buoy_22102_ap, kma_buoy_22102_wh],
        )
    elif station == "Tongyeong":
        kma_asos = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_asos' and obs_post_id='294'",
            pgdb,
        )
        kma_asos2 = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_asos' and obs_post_id='162'",
            pgdb,
        )
        kma_asos.columns = ["timestamp", "asos_rain1"]
        kma_asos2.columns = ["timestamp", "asos_rain2"]
        khoa_tide = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide' and obs_post_id='DT_0014'",
            pgdb,
        )
        khoa_tide_astro = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id='DT_0014'",
            pgdb,
        )
        khoa_tide.columns = ["timestamp", "khoa_tide"]
        khoa_tide_astro.columns = ["timestamp", "khoa_tide_astro"]
        kma_buoy_22104_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ws' and obs_post_id='22104'",
            pgdb,
        )
        kma_buoy_22104_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ap' and obs_post_id='22104'",
            pgdb,
        )
        kma_buoy_22104_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_wh' and obs_post_id='22104'",
            pgdb,
        )
        kma_buoy_22103_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ws' and obs_post_id='22103'",
            pgdb,
        )
        kma_buoy_22103_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_ap' and obs_post_id='22103'",
            pgdb,
        )
        kma_buoy_22103_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='kma_buoy_wh' and obs_post_id='22103'",
            pgdb,
        )

        # 수치모델결측대체
        kma_buoy_DT0014_ws = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ws' and obs_post_id='DT_0014'",
            pgdb,
        )
        kma_buoy_DT0014_ap = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ap' and obs_post_id='DT_0014'",
            pgdb,
        )
        kma_buoy_DT0014_wh = pd.read_sql(
            "select timestamp, value from twh_input where source='cww3_wh' and obs_post_id='DT_0014'",
            pgdb,
        )
        # Timestamp 고정
        kma_buoy_22104_ws = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22104_ws, kma_buoy_DT0014_ws],
        )
        kma_buoy_22104_ap = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22104_ap, kma_buoy_DT0014_ap],
        )
        kma_buoy_22104_wh = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22104_wh, kma_buoy_DT0014_wh],
        )
        kma_buoy_22103_ws = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22103_ws, kma_buoy_DT0014_ws],
        )
        kma_buoy_22103_ap = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22103_ap, kma_buoy_DT0014_ap],
        )
        kma_buoy_22103_wh = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22103_wh, kma_buoy_DT0014_wh],
        )

        # 결측치 replace to nan
        kma_buoy_22104_ws = kma_buoy_22104_ws.replace(-99, np.nan)
        kma_buoy_22104_ap = kma_buoy_22104_ap.replace(-99, np.nan)
        kma_buoy_22104_wh = kma_buoy_22104_wh.replace(-99, np.nan)
        kma_buoy_22103_ws = kma_buoy_22103_ws.replace(-99, np.nan)
        kma_buoy_22103_ap = kma_buoy_22103_ap.replace(-99, np.nan)
        kma_buoy_22103_wh = kma_buoy_22103_wh.replace(-99, np.nan)

        # nan부분 수치모델 df로 대체
        kma_buoy_22104_ws["value_x"] = np.where(
            pd.notnull(kma_buoy_22104_ws["value_x"]) == True,
            kma_buoy_22104_ws["value_x"],
            kma_buoy_22104_ws["value_y"],
        )
        kma_buoy_22104_ap["value_x"] = np.where(
            pd.notnull(kma_buoy_22104_ap["value_x"]) == True,
            kma_buoy_22104_ap["value_x"],
            kma_buoy_22104_ap["value_y"],
        )
        kma_buoy_22104_wh["value_x"] = np.where(
            pd.notnull(kma_buoy_22104_wh["value_x"]) == True,
            kma_buoy_22104_wh["value_x"],
            kma_buoy_22104_wh["value_y"],
        )
        kma_buoy_22103_ws["value_x"] = np.where(
            pd.notnull(kma_buoy_22103_ws["value_x"]) == True,
            kma_buoy_22103_ws["value_x"],
            kma_buoy_22103_ws["value_y"],
        )
        kma_buoy_22103_ap["value_x"] = np.where(
            pd.notnull(kma_buoy_22103_ap["value_x"]) == True,
            kma_buoy_22103_ap["value_x"],
            kma_buoy_22103_ap["value_y"],
        )
        kma_buoy_22103_wh["value_x"] = np.where(
            pd.notnull(kma_buoy_22103_wh["value_x"]) == True,
            kma_buoy_22103_wh["value_x"],
            kma_buoy_22103_wh["value_y"],
        )
        kma_buoy_22104_ws.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22104_ap.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22104_wh.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22103_ws.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22103_ap.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22103_wh.drop(labels="value_y", axis=1, inplace=True)
        kma_buoy_22104_ws.columns = ["timestamp", "value"]
        kma_buoy_22104_ap.columns = ["timestamp", "value"]
        kma_buoy_22104_wh.columns = ["timestamp", "value"]
        kma_buoy_22103_ws.columns = ["timestamp", "value"]
        kma_buoy_22103_ap.columns = ["timestamp", "value"]
        kma_buoy_22103_wh.columns = ["timestamp", "value"]

        kma_buoy = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22104_ws, kma_buoy_22104_ap, kma_buoy_22104_wh],
        )
        kma_buoy2 = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [kma_buoy_22103_ws, kma_buoy_22103_ap, kma_buoy_22103_wh],
        )

    kma_buoy = kma_buoy.replace(np.nan, -99)
    kma_buoy2 = kma_buoy2.replace(np.nan, -99)
    kma_buoy.columns = ["timestamp", "ws1", "ap1", "wh1"]
    kma_buoy2.columns = ["timestamp", "ws2", "ap2", "wh2"]
    kma_asos["solar1"] = 0
    kma_asos2["solar2"] = 0
    kma_asos.columns = ["timestamp", "rain1", "solar1"]
    kma_asos2.columns = ["timestamp", "rain2", "solar2"]

    # khoa_buoy
    residual = pd.merge(khoa_tide, khoa_tide_astro, on="timestamp")
    residual["residual"] = (residual["khoa_tide"] - residual["khoa_tide_astro"]) / 100
    residual.drop(["khoa_tide", "khoa_tide_astro"], axis=1, inplace=True)

    # hrfco_river
    # kma_typhoon =pd.read_sql(f"select timestamp, typhoon_ws_0, typhoon_ws_12, typhoon_ws_24, typhoon_ap_0, typhoon_ap_12, typhoon_ap_24 from twh_inputs where source='kma_typhoon' and site='{station}'",pgdb)
    if station == "Incheon":
        post_id = "DT_0001"
    elif station == "Janghang":
        post_id = "DT_0024"
    elif station == "Tongyeong":
        post_id = "DT_0014"

    kma_typhoon_ws_0 = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_typhoon_ws_0' and obs_post_id='{post_id}'",
        pgdb,
    )
    kma_typhoon_ws_12 = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_typhoon_ws_12' and obs_post_id='{post_id}'",
        pgdb,
    )
    kma_typhoon_ws_24 = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_typhoon_ws_24' and obs_post_id='{post_id}'",
        pgdb,
    )
    kma_typhoon_ap_0 = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_typhoon_ap_0' and obs_post_id='{post_id}'",
        pgdb,
    )
    kma_typhoon_ap_12 = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_typhoon_ap_12' and obs_post_id='{post_id}'",
        pgdb,
    )
    kma_typhoon_ap_24 = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_typhoon_ap_24' and obs_post_id='{post_id}'",
        pgdb,
    )
    kma_typhoon_ws_0.columns = ["timestamp", "typhoon_ws_0"]
    kma_typhoon_ws_12.columns = ["timestamp", "typhoon_ws_12"]
    kma_typhoon_ws_24.columns = ["timestamp", "typhoon_ws_24"]
    kma_typhoon_ap_0.columns = ["timestamp", "typhoon_ap_0"]
    kma_typhoon_ap_12.columns = ["timestamp", "typhoon_ap_12"]
    kma_typhoon_ap_24.columns = ["timestamp", "typhoon_ap_24"]
    kma_typhoon = reduce(
        lambda left, right: pd.merge(left, right, on="timestamp"),
        [
            kma_typhoon_ws_0,
            kma_typhoon_ws_12,
            kma_typhoon_ws_24,
            kma_typhoon_ap_0,
            kma_typhoon_ap_12,
            kma_typhoon_ap_24,
        ],
    )

    df = reduce(
        lambda left, right: pd.merge(left, right, on="timestamp"),
        [kma_buoy, kma_buoy2, kma_asos, kma_asos2, residual, kma_typhoon],
    )
    df = df.drop_duplicates(subset="timestamp", keep="first")
    # print(df)

    if station == "Incheon":
        df["river1"] = 0
        df = df[
            [
                "timestamp",
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "residual",
                "typhoon_ws_0",
                "typhoon_ws_12",
                "typhoon_ws_24",
                "typhoon_ap_0",
                "typhoon_ap_12",
                "typhoon_ap_24",
            ]
        ]

    elif station == "Janghang":
        river1 = pd.read_sql(
            "select timestamp, value from twh_input where source='hrfco_river' and obs_post_id='3014670'",
            pgdb,
        )
        river2 = pd.read_sql(
            "select timestamp, value from twh_input where source='hrfco_river' and obs_post_id='3012662'",
            pgdb,
        )
        river1.columns = ["timestamp", "river1"]
        river2.columns = ["timestamp", "river2"]
        df = reduce(
            lambda left, right: pd.merge(left, right, on="timestamp"),
            [df, river1, river2],
        )
        # df.rename(columns={'hrfco_river1':'river1', 'hrfco_river2':'river2'},inplace=True)
        df = df[
            [
                "timestamp",
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
                "residual",
                "typhoon_ws_0",
                "typhoon_ws_12",
                "typhoon_ws_24",
                "typhoon_ap_0",
                "typhoon_ap_12",
                "typhoon_ap_24",
            ]
        ]
        #
    elif station == "Tongyeong":
        df["river1"] = 0
        ap_khoa = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_ap' and obs_post_id='KG_0025'",
            pgdb,
        )
        wh_khoa = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_wh' and obs_post_id='KG_0025'",
            pgdb,
        )
        ws_khoa = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_ws' and obs_post_id='KG_0025'",
            pgdb,
        )

        # 수치모델결측대체
        ap_wrf = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ap' and obs_post_id='KG_0025'",
            pgdb,
        )
        wh_cww3 = pd.read_sql(
            "select timestamp, value from twh_input where source='cww3_wh' and obs_post_id='KG_0025'",
            pgdb,
        )
        ws_wrf = pd.read_sql(
            "select timestamp, value from twh_input where source='wrf_ws' and obs_post_id='KG_0025'",
            pgdb,
        )
        # Timestamp 고정
        ap_khoa = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [ap_khoa, ap_wrf],
        )
        wh_khoa = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [wh_khoa, wh_cww3],
        )
        ws_khoa = reduce(
            lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
            [ws_khoa, ws_wrf],
        )

        # 결측치 replace to nan
        ap_khoa = ap_khoa.replace(-99, np.nan)
        wh_khoa = wh_khoa.replace(-99, np.nan)
        ws_khoa = ws_khoa.replace(-99, np.nan)

        # nan부분 수치모델 df로 대체
        ap_khoa["value_x"] = np.where(
            pd.notnull(ap_khoa["value_x"]) == True,
            ap_khoa["value_x"],
            ap_khoa["value_y"],
        )
        wh_khoa["value_x"] = np.where(
            pd.notnull(wh_khoa["value_x"]) == True,
            wh_khoa["value_x"],
            wh_khoa["value_y"],
        )
        ws_khoa["value_x"] = np.where(
            pd.notnull(ws_khoa["value_x"]) == True,
            ws_khoa["value_x"],
            ws_khoa["value_y"],
        )
        ap_khoa = ap_khoa.replace(np.nan, -99)
        wh_khoa = wh_khoa.replace(np.nan, -99)
        ws_khoa = ws_khoa.replace(np.nan, -99)
        ap_khoa.drop(labels="value_y", axis=1, inplace=True)
        wh_khoa.drop(labels="value_y", axis=1, inplace=True)
        ws_khoa.drop(labels="value_y", axis=1, inplace=True)
        ap_khoa.columns = ["timestamp", "khoa_ap"]
        wh_khoa.columns = ["timestamp", "khoa_wh"]
        ws_khoa.columns = ["timestamp", "khoa_ws"]
        df = reduce(
            lambda left, right: pd.merge(left, right, on="timestamp"),
            [df, ap_khoa, wh_khoa, ws_khoa],
        )

        df = df[
            [
                "timestamp",
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
                "residual",
                "typhoon_ws_0",
                "typhoon_ws_12",
                "typhoon_ws_24",
                "typhoon_ap_0",
                "typhoon_ap_12",
                "typhoon_ap_24",
            ]
        ]

    df["ws1"] = df["ws1"].replace(-99, np.NaN)
    # df['ws1']=df['ws1'].rolling(window=6, min_periods=1, closed='right').mean()
    df["ws1"] = df["ws1"].rolling(window=6, min_periods=1).mean()

    df["ws1"] = df["ws1"].replace(np.NaN, -99)

    df["ws2"] = df["ws2"].replace(-99, np.NaN)
    # df['ws2']=df['ws2'].rolling(window=6, min_periods=1, closed='right').mean()
    df["ws2"] = df["ws2"].rolling(window=6, min_periods=1).mean()
    df["ws2"] = df["ws2"].replace(np.NaN, -99)

    df.sort_values("timestamp", inplace=True, ignore_index=True)
    df.dropna(axis=0, inplace=True)

    df = df.replace(-99, np.NaN)
    df.fillna(method="ffill", inplace=True)
    df.fillna(method="bfill", inplace=True)
    # print(df)

    index = df.index[
        datetime.datetime.strptime(date, "%Y%m%d%H%M") == df["timestamp"]
    ].values[0]

    if "T" in cfg.granularity:
        timeDelta = datetime.timedelta(
            minutes=int(cfg.granularity[:-1]) * 6
        )  # ML모델 입력 lagging은 6이라고 하드코딩
    elif "H" in cfg.granularity:
        timeDelta = datetime.timedelta(hours=int(cfg.granularity[:-1]) * 6)
    else:
        raise ValueError("Invalid granularity")

    if station == "Incheon":
        result_0 = df.loc[
            index - 6,
            [
                "timestamp",
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
            ],
        ]
        result_1 = df.loc[
            index - 5,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
            ],
        ]
        result_2 = df.loc[
            index - 4,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
            ],
        ]
        result_3 = df.loc[
            index - 3,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
            ],
        ]
        result_4 = df.loc[
            index - 2,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
            ],
        ]
        result_5 = df.loc[
            index - 1,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
            ],
        ]
        result_6 = df.loc[
            index,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
            ],
        ]
        result = pd.concat(
            [result_0, result_1, result_2, result_3, result_4, result_5, result_6],
            axis=1,
        )
        result_residual = pd.concat(
            [
                df.loc[index - 6, ["residual"]],
                df.loc[index - 5, ["residual"]],
                df.loc[index - 4, ["residual"]],
                df.loc[index - 3, ["residual"]],
                df.loc[index - 2, ["residual"]],
                df.loc[index - 1, ["residual"]],
                df.loc[index, ["residual"]],
            ],
            axis=0,
            ignore_index=True,
        )
        result_typhoon = df.loc[
            index,
            [
                "typhoon_ap_0",
                "typhoon_ap_12",
                "typhoon_ap_24",
                "typhoon_ws_0",
                "typhoon_ws_12",
                "typhoon_ws_24",
            ],
        ]
        result = pd.concat(
            [
                result_0,
                result_1,
                result_2,
                result_3,
                result_4,
                result_5,
                result_6,
                result_residual,
                result_typhoon,
            ]
        )
        result = pd.DataFrame(result).transpose()
        result.columns = [
            "timestamp",
            "ws-buoyKMA1_lag06",
            "ap-buoyKMA1_lag06",
            "wh-buoyKMA1_lag06",
            "ws-buoyKMA2_lag06",
            "ap-buoyKMA2_lag06",
            "wh-buoyKMA2_lag06",
            "rain1_lag06",
            "solarRadiation1_lag06",
            "rain2_lag06",
            "solarRadiation2_lag06",
            "riverHeight_lag06",
            "ws-buoyKMA1_lag05",
            "ap-buoyKMA1_lag05",
            "wh-buoyKMA1_lag05",
            "ws-buoyKMA2_lag05",
            "ap-buoyKMA2_lag05",
            "wh-buoyKMA2_lag05",
            "rain1_lag05",
            "solarRadiation1_lag05",
            "rain2_lag05",
            "solarRadiation2_lag05",
            "riverHeight_lag05",
            "ws-buoyKMA1_lag04",
            "ap-buoyKMA1_lag04",
            "wh-buoyKMA1_lag04",
            "ws-buoyKMA2_lag04",
            "ap-buoyKMA2_lag04",
            "wh-buoyKMA2_lag04",
            "rain1_lag04",
            "solarRadiation1_lag04",
            "rain2_lag04",
            "solarRadiation2_lag04",
            "riverHeight_lag04",
            "ws-buoyKMA1_lag03",
            "ap-buoyKMA1_lag03",
            "wh-buoyKMA1_lag03",
            "ws-buoyKMA2_lag03",
            "ap-buoyKMA2_lag03",
            "wh-buoyKMA2_lag03",
            "rain1_lag03",
            "solarRadiation1_lag03",
            "rain2_lag03",
            "solarRadiation2_lag03",
            "riverHeight_lag03",
            "ws-buoyKMA1_lag02",
            "ap-buoyKMA1_lag02",
            "wh-buoyKMA1_lag02",
            "ws-buoyKMA2_lag02",
            "ap-buoyKMA2_lag02",
            "wh-buoyKMA2_lag02",
            "rain1_lag02",
            "solarRadiation1_lag02",
            "rain2_lag02",
            "solarRadiation2_lag02",
            "riverHeight_lag02",
            "ws-buoyKMA1_lag01",
            "ap-buoyKMA1_lag01",
            "wh-buoyKMA1_lag01",
            "ws-buoyKMA2_lag01",
            "ap-buoyKMA2_lag01",
            "wh-buoyKMA2_lag01",
            "rain1_lag01",
            "solarRadiation1_lag01",
            "rain2_lag01",
            "solarRadiation2_lag01",
            "riverHeight_lag01",
            "ws-buoyKMA1_lag00",
            "ap-buoyKMA1_lag00",
            "wh-buoyKMA1_lag00",
            "ws-buoyKMA2_lag00",
            "ap-buoyKMA2_lag00",
            "wh-buoyKMA2_lag00",
            "rain1_lag00",
            "solarRadiation1_lag00",
            "rain2_lag00",
            "solarRadiation2_lag00",
            "riverHeight_lag00",
            "residual_lag06",
            "residual_lag05",
            "residual_lag04",
            "residual_lag03",
            "residual_lag02",
            "residual_lag01",
            "residual_lag00",
            "typhoonAP-00",
            "typhoonAP-12",
            "typhoonAP-24",
            "typhoonWS-00",
            "typhoonWS-12",
            "typhoonWS-24",
        ]
        result["timestamp"] = result["timestamp"] + timeDelta
        result = result.set_index("timestamp")
        return result
    elif station == "Janghang":
        result_0 = df.loc[
            index - 6,
            [
                "timestamp",
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
            ],
        ]
        result_1 = df.loc[
            index - 5,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
            ],
        ]
        result_2 = df.loc[
            index - 4,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
            ],
        ]
        result_3 = df.loc[
            index - 3,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
            ],
        ]
        result_4 = df.loc[
            index - 2,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
            ],
        ]
        result_5 = df.loc[
            index - 1,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
            ],
        ]
        result_6 = df.loc[
            index,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "river1",
                "river2",
            ],
        ]
        result = pd.concat(
            [result_0, result_1, result_2, result_3, result_4, result_5, result_6]
        )
        result_residual = pd.concat(
            [
                df.loc[index - 6, ["residual"]],
                df.loc[index - 5, ["residual"]],
                df.loc[index - 4, ["residual"]],
                df.loc[index - 3, ["residual"]],
                df.loc[index - 2, ["residual"]],
                df.loc[index - 1, ["residual"]],
                df.loc[index, ["residual"]],
            ],
            axis=0,
            ignore_index=True,
        )
        result_typhoon = df.loc[
            index,
            [
                "typhoon_ap_0",
                "typhoon_ap_12",
                "typhoon_ap_24",
                "typhoon_ws_0",
                "typhoon_ws_12",
                "typhoon_ws_24",
            ],
        ]
        result = pd.concat(
            [
                result_0,
                result_1,
                result_2,
                result_3,
                result_4,
                result_5,
                result_6,
                result_residual,
                result_typhoon,
            ]
        )
        result = pd.DataFrame(result).transpose()
        result.columns = [
            "timestamp",
            "ws-buoyKMA1_lag06",
            "ap-buoyKMA1_lag06",
            "wh-buoyKMA1_lag06",
            "ws-buoyKMA2_lag06",
            "ap-buoyKMA2_lag06",
            "wh-buoyKMA2_lag06",
            "rain1_lag06",
            "solarRadiation1_lag06",
            "rain2_lag06",
            "solarRadiation2_lag06",
            "riverHeight1_lag06",
            "riverHeight2_lag06",
            "ws-buoyKMA1_lag05",
            "ap-buoyKMA1_lag05",
            "wh-buoyKMA1_lag05",
            "ws-buoyKMA2_lag05",
            "ap-buoyKMA2_lag05",
            "wh-buoyKMA2_lag05",
            "rain1_lag05",
            "solarRadiation1_lag05",
            "rain2_lag05",
            "solarRadiation2_lag05",
            "riverHeight1_lag05",
            "riverHeight2_lag05",
            "ws-buoyKMA1_lag04",
            "ap-buoyKMA1_lag04",
            "wh-buoyKMA1_lag04",
            "ws-buoyKMA2_lag04",
            "ap-buoyKMA2_lag04",
            "wh-buoyKMA2_lag04",
            "rain1_lag04",
            "solarRadiation1_lag04",
            "rain2_lag04",
            "solarRadiation2_lag04",
            "riverHeight1_lag04",
            "riverHeight2_lag04",
            "ws-buoyKMA1_lag03",
            "ap-buoyKMA1_lag03",
            "wh-buoyKMA1_lag03",
            "ws-buoyKMA2_lag03",
            "ap-buoyKMA2_lag03",
            "wh-buoyKMA2_lag03",
            "rain1_lag03",
            "solarRadiation1_lag03",
            "rain2_lag03",
            "solarRadiation2_lag03",
            "riverHeight1_lag03",
            "riverHeight2_lag03",
            "ws-buoyKMA1_lag02",
            "ap-buoyKMA1_lag02",
            "wh-buoyKMA1_lag02",
            "ws-buoyKMA2_lag02",
            "ap-buoyKMA2_lag02",
            "wh-buoyKMA2_lag02",
            "rain1_lag02",
            "solarRadiation1_lag02",
            "rain2_lag02",
            "solarRadiation2_lag02",
            "riverHeight1_lag02",
            "riverHeight2_lag02",
            "ws-buoyKMA1_lag01",
            "ap-buoyKMA1_lag01",
            "wh-buoyKMA1_lag01",
            "ws-buoyKMA2_lag01",
            "ap-buoyKMA2_lag01",
            "wh-buoyKMA2_lag01",
            "rain1_lag01",
            "solarRadiation1_lag01",
            "rain2_lag01",
            "solarRadiation2_lag01",
            "riverHeight1_lag01",
            "riverHeight2_lag01",
            "ws-buoyKMA1_lag00",
            "ap-buoyKMA1_lag00",
            "wh-buoyKMA1_lag00",
            "ws-buoyKMA2_lag00",
            "ap-buoyKMA2_lag00",
            "wh-buoyKMA2_lag00",
            "rain1_lag00",
            "solarRadiation1_lag00",
            "rain2_lag00",
            "solarRadiation2_lag00",
            "riverHeight1_lag00",
            "riverHeight2_lag00",
            "residual_lag06",
            "residual_lag05",
            "residual_lag04",
            "residual_lag03",
            "residual_lag02",
            "residual_lag01",
            "residual_lag00",
            "typhoonAP-00",
            "typhoonAP-12",
            "typhoonAP-24",
            "typhoonWS-00",
            "typhoonWS-12",
            "typhoonWS-24",
        ]
        result["timestamp"] = result["timestamp"] + timeDelta
        result = result.set_index("timestamp")
        return result
    elif station == "Tongyeong":
        result_0 = df.loc[
            index - 6,
            [
                "timestamp",
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
            ],
        ]
        result_1 = df.loc[
            index - 5,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
            ],
        ]
        result_2 = df.loc[
            index - 4,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
            ],
        ]
        result_3 = df.loc[
            index - 3,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
            ],
        ]
        result_4 = df.loc[
            index - 2,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
            ],
        ]
        result_5 = df.loc[
            index - 1,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
            ],
        ]
        result_6 = df.loc[
            index,
            [
                "ws1",
                "ap1",
                "wh1",
                "ws2",
                "ap2",
                "wh2",
                "rain1",
                "solar1",
                "rain2",
                "solar2",
                "khoa_ap",
                "khoa_wh",
                "khoa_ws",
                "river1",
            ],
        ]
        result = pd.concat(
            [result_0, result_1, result_2, result_3, result_4, result_5, result_6]
        )
        result_residual = pd.concat(
            [
                df.loc[index - 6, ["residual"]],
                df.loc[index - 5, ["residual"]],
                df.loc[index - 4, ["residual"]],
                df.loc[index - 3, ["residual"]],
                df.loc[index - 2, ["residual"]],
                df.loc[index - 1, ["residual"]],
                df.loc[index, ["residual"]],
            ],
            axis=0,
            ignore_index=True,
        )
        result_typhoon = df.loc[
            index,
            [
                "typhoon_ap_0",
                "typhoon_ap_12",
                "typhoon_ap_24",
                "typhoon_ws_0",
                "typhoon_ws_12",
                "typhoon_ws_24",
            ],
        ]
        result = pd.concat(
            [
                result_0,
                result_1,
                result_2,
                result_3,
                result_4,
                result_5,
                result_6,
                result_residual,
                result_typhoon,
            ]
        )
        result = pd.DataFrame(result).transpose()
        result.columns = [
            "timestamp",
            "ws-buoyKMA1_lag06",
            "ap-buoyKMA1_lag06",
            "wh-buoyKMA1_lag06",
            "ws-buoyKMA2_lag06",
            "ap-buoyKMA2_lag06",
            "wh-buoyKMA2_lag06",
            "rain1_lag06",
            "solarRadiation1_lag06",
            "rain2_lag06",
            "solarRadiation2_lag06",
            "ap-buoyKHOA_lag06",
            "wh-buoyKHOA_lag06",
            "ws-buoyKHOA_lag06",
            "riverHeight_lag06",
            "ws-buoyKMA1_lag05",
            "ap-buoyKMA1_lag05",
            "wh-buoyKMA1_lag05",
            "ws-buoyKMA2_lag05",
            "ap-buoyKMA2_lag05",
            "wh-buoyKMA2_lag05",
            "rain1_lag05",
            "solarRadiation1_lag05",
            "rain2_lag05",
            "solarRadiation2_lag05",
            "ap-buoyKHOA_lag05",
            "wh-buoyKHOA_lag05",
            "ws-buoyKHOA_lag05",
            "riverHeight_lag05",
            "ws-buoyKMA1_lag04",
            "ap-buoyKMA1_lag04",
            "wh-buoyKMA1_lag04",
            "ws-buoyKMA2_lag04",
            "ap-buoyKMA2_lag04",
            "wh-buoyKMA2_lag04",
            "rain1_lag04",
            "solarRadiation1_lag04",
            "rain2_lag04",
            "solarRadiation2_lag04",
            "ap-buoyKHOA_lag04",
            "wh-buoyKHOA_lag04",
            "ws-buoyKHOA_lag04",
            "riverHeight_lag04",
            "ws-buoyKMA1_lag03",
            "ap-buoyKMA1_lag03",
            "wh-buoyKMA1_lag03",
            "ws-buoyKMA2_lag03",
            "ap-buoyKMA2_lag03",
            "wh-buoyKMA2_lag03",
            "rain1_lag03",
            "solarRadiation1_lag03",
            "rain2_lag03",
            "solarRadiation2_lag03",
            "ap-buoyKHOA_lag03",
            "wh-buoyKHOA_lag03",
            "ws-buoyKHOA_lag03",
            "riverHeight_lag03",
            "ws-buoyKMA1_lag02",
            "ap-buoyKMA1_lag02",
            "wh-buoyKMA1_lag02",
            "ws-buoyKMA2_lag02",
            "ap-buoyKMA2_lag02",
            "wh-buoyKMA2_lag02",
            "rain1_lag02",
            "solarRadiation1_lag02",
            "rain2_lag02",
            "solarRadiation2_lag02",
            "ap-buoyKHOA_lag02",
            "wh-buoyKHOA_lag02",
            "ws-buoyKHOA_lag02",
            "riverHeight_lag02",
            "ws-buoyKMA1_lag01",
            "ap-buoyKMA1_lag01",
            "wh-buoyKMA1_lag01",
            "ws-buoyKMA2_lag01",
            "ap-buoyKMA2_lag01",
            "wh-buoyKMA2_lag01",
            "rain1_lag01",
            "solarRadiation1_lag01",
            "rain2_lag01",
            "solarRadiation2_lag01",
            "ap-buoyKHOA_lag01",
            "wh-buoyKHOA_lag01",
            "ws-buoyKHOA_lag01",
            "riverHeight_lag01",
            "ws-buoyKMA1_lag00",
            "ap-buoyKMA1_lag00",
            "wh-buoyKMA1_lag00",
            "ws-buoyKMA2_lag00",
            "ap-buoyKMA2_lag00",
            "wh-buoyKMA2_lag00",
            "rain1_lag00",
            "solarRadiation1_lag00",
            "rain2_lag00",
            "solarRadiation2_lag00",
            "ap-buoyKHOA_lag00",
            "wh-buoyKHOA_lag00",
            "ws-buoyKHOA_lag00",
            "riverHeight_lag00",
            "residual_lag06",
            "residual_lag05",
            "residual_lag04",
            "residual_lag03",
            "residual_lag02",
            "residual_lag01",
            "residual_lag00",
            "typhoonAP-00",
            "typhoonAP-12",
            "typhoonAP-24",
            "typhoonWS-00",
            "typhoonWS-12",
            "typhoonWS-24",
        ]
        result["timestamp"] = result["timestamp"] + timeDelta
        result = result.set_index("timestamp")
        return result


cur_dir = pathlib.Path(os.path.abspath("."))


def load_astro(cfg: OmegaConf, station):
    pgdb = psycopg2.connect(
        database="tWH", user="cmk", password="ust21", host="localhost", port=5432
    )

    date = cfg.str_date_ymdhm

    if "T" in cfg.granularity:
        timeDelta = datetime.timedelta(minutes=int(cfg.granularity[:-1]) * 6)
        timeDelta_pred = datetime.timedelta(minutes=int(cfg.granularity[:-1]) * 24)
    elif "H" in cfg.granularity:
        timeDelta = datetime.timedelta(hours=int(cfg.granularity[:-1]) * 6)
        timeDelta_pred = datetime.timedelta(hours=int(cfg.granularity[:-1]) * 24)
    else:
        raise ValueError("Invalid granularity")

    start_date = datetime.datetime.strptime(date, "%Y%m%d%H%M") - timeDelta
    start_date = datetime.datetime.strftime(start_date, "%Y-%m-%d %H:%M:%S")
    end_date = datetime.datetime.strptime(date, "%Y%m%d%H%M") + timeDelta_pred
    end_date = datetime.datetime.strftime(end_date, "%Y-%m-%d %H:%M:%S")

    # 인천
    if station == "Incheon":
        astro = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id='DT_0001'",
            pgdb,
        )
        astro = astro.sort_values("timestamp", ignore_index=True)
        astro["timestamp"] = astro["timestamp"].astype("str")
        start_index = astro.index[
            astro["timestamp"].str.startswith(start_date)
        ].tolist()[0]
        end_index = astro.index[astro["timestamp"].str.startswith(end_date)].tolist()[0]
        astro = astro.iloc[start_index : end_index + 1]

    if station == "Janghang":
        astro = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id='DT_0024'",
            pgdb,
        )
        astro = astro.sort_values("timestamp", ignore_index=True)
        astro["timestamp"] = astro["timestamp"].astype("str")
        start_index = astro.index[
            astro["timestamp"].str.startswith(start_date)
        ].tolist()[0]
        end_index = astro.index[astro["timestamp"].str.startswith(end_date)].tolist()[0]
        astro = astro.iloc[start_index : end_index + 1]

    if station == "Tongyeong":
        astro = pd.read_sql(
            "select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id='DT_0014'",
            pgdb,
        )
        astro = astro.sort_values("timestamp", ignore_index=True)
        astro["timestamp"] = astro["timestamp"].astype("str")
        start_index = astro.index[
            astro["timestamp"].str.startswith(start_date)
        ].tolist()[0]
        end_index = astro.index[astro["timestamp"].str.startswith(end_date)].tolist()[0]
        astro = astro.iloc[start_index : end_index + 1]
    astro = astro.reset_index(drop=True)
    # print(astro)

    return astro


def load_from_db_ML(cfg: OmegaConf):
    date_today = cfg.str_date_ymdhm

    meta_path = str(pathlib.Path(os.path.abspath("."))) + f"/save/meta/{date_today}"
    # meta_path = str(pathlib.Path(os.path.abspath('.')).parent)+f'/save/meta/{date[:8]}'

    if os.path.isdir(meta_path) == False:
        os.makedirs(meta_path)

    sts = ["Incheon", "Janghang", "Tongyeong"]
    for st in sts:
        result = load_features(cfg, st)
        # print(result)
        # print(r)

        # with open(f'{cur_dir.parent}/save/meta/{date[:8]}/{st}.pkl', 'wb') as f:
        with open(f"{cur_dir}/save/meta/{date_today}/{st}.pkl", "wb") as f:
            pickle.dump(result, f)
        # result.to_csv(f"temp_{st}.csv")
        r_astro = load_astro(cfg, st)

        # with open(f'{cur_dir.parent}/save/meta/{date[:8]}/astro_{st}.pkl', 'wb') as f:
        with open(f"{cur_dir}/save/meta/{date_today}/astro_{st}.pkl", "wb") as f:
            pickle.dump(r_astro, f)

    # except KeyError:
    #     print(f'{sys.argv[2]}_failed to load dataframe')
    #     logger(date[:8],f'{sys.argv[2]}_failed to load dataframe')
    # except IndexError:
    #     print(f'{sys.argv[2]}_입력시간 데이터 없음')
    #     logger(date[:8],f'{sys.argv[2]}_입력시간 데이터 없음')


if __name__ == "__main__":
    load_from_db_ML(sys.argv[1])

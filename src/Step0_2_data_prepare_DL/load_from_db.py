import os
import pathlib
import psycopg2
import datetime
import numpy as np
import pandas as pd
import pickle
import joblib

from typing import Union
from functools import reduce
from omegaconf import OmegaConf


def read_kma_asos(
    pgdb: psycopg2.extensions.connection, station: Union[int, str]
) -> pd.DataFrame:
    kma_asos = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_asos' and obs_post_id='{station}'",
        pgdb,
    )
    kma_asos.columns = ["timestamp", "asos_rain"]
    return kma_asos


def read_khoa_tide_and_astro(
    pgdb: psycopg2.extensions.connection, station: str
) -> pd.DataFrame:
    khoa_tide = pd.read_sql(
        f"select timestamp, value from twh_input where source='khoa_tide' and obs_post_id='{station}'",
        pgdb,
    )
    khoa_tide.columns = ["timestamp", "khoa_tide"]

    khoa_tide_astro = pd.read_sql(
        f"select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id='{station}'",
        pgdb,
    )
    khoa_tide_astro.columns = ["timestamp", "khoa_tide_astro"]

    return khoa_tide, khoa_tide_astro


def read_kma_buoy(
    pgdb: psycopg2.extensions.connection, station: str, feature: str, cfg: OmegaConf
) -> pd.DataFrame:
    kma_buoy = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_buoy_{feature}' and obs_post_id='{station}'",
        pgdb,
    )
    kma_buoy.columns = ["timestamp", "kma_buoy"]

    # 수치모델결측대체
    kma_buoy_NM = pd.read_sql(
        f"select timestamp, value from twh_input where source='{cfg.numerical_model[feature]}_{feature}' and obs_post_id='{station}'",
        pgdb,
    )

    # Timestamp 고정
    kma_buoy_replaced = reduce(
        lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
        [kma_buoy, kma_buoy_NM],
    )

    # 결측치 replace to nan
    kma_buoy_replaced = kma_buoy_replaced.replace(-99, np.nan)

    # nan부분 수치모델로 대체
    kma_buoy_replaced["kma_buoy"] = np.where(
        pd.notnull(kma_buoy_replaced["kma_buoy"]) == True,
        kma_buoy_replaced["kma_buoy"],
        kma_buoy_replaced["value"],
    )
    kma_buoy_replaced.drop(labels="value", axis=1, inplace=True)
    return kma_buoy_replaced


def read_khoa_buoy(
    pgdb: psycopg2.extensions.connection, station: str, feature: str, cfg: OmegaConf
) -> pd.DataFrame:
    kma_buoy = pd.read_sql(
        f"select timestamp, value from twh_input where source='khoa_{feature}' and obs_post_id='{station}'",
        pgdb,
    )
    kma_buoy.columns = ["timestamp", "kma_buoy"]

    # 수치모델결측대체
    kma_buoy_NM = pd.read_sql(
        f"select timestamp, value from twh_input where source='{cfg.numerical_model[feature]}_{feature}' and obs_post_id='{station}'",
        pgdb,
    )

    # Timestamp 고정
    khoa_buoy_replaced = reduce(
        lambda left, right: pd.merge(left, right, on=["timestamp"], how="outer"),
        [kma_buoy, kma_buoy_NM],
    )

    # 결측치 replace to nan
    khoa_buoy_replaced = khoa_buoy_replaced.replace(-99, np.nan)

    # nan부분 수치모델로 대체
    khoa_buoy_replaced["kma_buoy"] = np.where(
        pd.notnull(khoa_buoy_replaced["kma_buoy"]) == True,
        khoa_buoy_replaced["kma_buoy"],
        khoa_buoy_replaced["value"],
    )
    khoa_buoy_replaced.drop(labels="value", axis=1, inplace=True)
    return khoa_buoy_replaced


def read_typhoon(pgdb: psycopg2.extensions.connection, station: str) -> pd.DataFrame:
    dfs = []
    for ft in ["ap", "ws"]:
        for t in [0, 12, 24]:
            df_tmp = pd.read_sql(
                f"select timestamp, value from twh_input where source='typhn_{ft}_{t}' and obs_post_id='{station}'",
                pgdb,
            )
            df_tmp.columns = ["timestamp", f"typhoon-{ft.upper()}{t:02d}"]
            dfs.append(df_tmp)

    kma_typhoon = reduce(lambda left, right: pd.merge(left, right, on="timestamp"), dfs)
    return kma_typhoon


def read_river(pgdb: psycopg2.extensions.connection, station: str) -> pd.DataFrame:
    river = pd.read_sql(
        f"select timestamp, value from twh_input where source='hrfco_river' and obs_post_id='{station}'",
        pgdb,
    )
    river.columns = ["timestamp", "river"]
    return river


def load_features_DL(
    cfg: OmegaConf, station: str, pgdb: psycopg2.extensions.connection
):
    """
    1. load_from_db에서 정리한 자료를 불러와서 전처리
    2. 모델 명세 작성 후 모델 불러오고 weight채우기
    3. 추론 후 inverse transform한 뒤 결과저장

    항별로 불러오는 자료 tree구조대로 불러오기
    column순서가 중요하므로, dataloader의 정보를 읽어야함.
    그렇다고 dataloader까지 만들 필요는 없음 그건 학습을 위한 코드였으니까
    dataset에서 사용한 inference에 필요한 코드들만 순서대로 정리함
    """
    dict_features = cfg.data_resources[station]
    ds_tr = joblib.load(f"models/DL/{station}/data_providers_cv1.h5")["dataset_tr"]
    indices_mustHave_future = pd.date_range(
        start=pd.to_datetime(cfg.str_date_ymdh, format="%Y%m%d%H"),
        end=pd.to_datetime(cfg.dates_pred[-1], format="%Y%m%d%H"),
        freq="H",
        inclusive="right",
    )

    # FIXME: removeit !!! HARDCODING 임시로 column 이름 바꿔주는 코드 작성
    if station == "incheon":
        cols = {  # FIXME: removeit
            "ws-buoyKMA1": "KMA-buoy-22101-ws",
            "ap-buoyKMA1": "KMA-buoy-22101-ap",
            "wh-buoyKMA1": "KMA-buoy-22101-wh",
            "ws-buoyKMA2": "KMA-buoy-22108-ws",
            "ap-buoyKMA2": "KMA-buoy-22108-ap",
            "wh-buoyKMA2": "KMA-buoy-22108-wh",
            "rain1": "KMA-asos-201-rain",
            "rain2": "KMA-asos-112-rain",
            "riverHeight": "hrfco-riverObs-3014670-river",
            "riverHeight2": "hrfco-riverObs-3012662-river",
            "typhoonAP-00": "typhoon-AP00",
            "typhoonAP-12": "typhoon-AP12",
            "typhoonAP-24": "typhoon-AP24",
            "typhoonWS-00": "typhoon-WS00",
            "typhoonWS-12": "typhoon-WS12",
            "typhoonWS-24": "typhoon-WS24",
            "residual": "residual",
        }
    elif station == "janghang":
        cols = {  # FIXME: removeit HARDCODING 
            "ws-buoyKMA1": "KMA-buoy-22108-ws",
            "ap-buoyKMA1": "KMA-buoy-22108-ap",
            "wh-buoyKMA1": "KMA-buoy-22108-wh",
            "ws-buoyKMA2": "KMA-buoy-22102-ws",
            "ap-buoyKMA2": "KMA-buoy-22102-ap",
            "wh-buoyKMA2": "KMA-buoy-22102-wh",
            "rain1": "KMA-asos-243-rain",
            "rain2": "KMA-asos-245-rain",
            "riverHeight1": "hrfco-riverObs-3014670-river",
            "riverHeight2": "hrfco-riverObs-3012662-river",
            "typhoonAP-00": "typhoon-AP00",
            "typhoonAP-12": "typhoon-AP12",
            "typhoonAP-24": "typhoon-AP24",
            "typhoonWS-00": "typhoon-WS00",
            "typhoonWS-12": "typhoon-WS12",
            "typhoonWS-24": "typhoon-WS24",
            "residual": "residual",
        }
    elif station == "tongyeong":
        cols = {  # FIXME: removeit HARDCODING
            "ws-buoyKMA1": "KMA-buoy-22104-ws",
            "ap-buoyKMA1": "KMA-buoy-22104-ap",
            "wh-buoyKMA1": "KMA-buoy-22104-wh",
            "ws-buoyKMA2": "KMA-buoy-22103-ws",
            "ap-buoyKMA2": "KMA-buoy-22103-ap",
            "wh-buoyKMA2": "KMA-buoy-22103-wh",
            "rain1": "KMA-asos-294-rain",
            "rain2": "KMA-asos-162-rain",
            "ap-buoyKHOA": "KHOA-buoy-KG_0025-ap",
            "wh-buoyKHOA": "KHOA-buoy-KG_0025-wh",
            "ws-buoyKHOA": "KHOA-buoy-KG_0025-ws",
            "riverHeight": "hrfco-riverObs-3014670-river",
            "typhoonAP-00": "typhoon-AP00",
            "typhoonAP-12": "typhoon-AP12",
            "typhoonAP-24": "typhoon-AP24",
            "typhoonWS-00": "typhoon-WS00",
            "typhoonWS-12": "typhoon-WS12",
            "typhoonWS-24": "typhoon-WS24",
            "residual": "residual",
        }
    # FIXME: removeit ======================== HARDCODING
    if station == "tongyeong":
        ds_tr.df = ds_tr.df[cols.keys()]
        ds_tr.df.rename(columns=cols, inplace=True)
    else:
        # 학습input 수정되면 위에 for문으로 불러온정보 갯수랑 ds_tr.df랑 정확히 같아야함.
        ds_tr.df = ds_tr.df[cols.values()]
    # FIXME: removeit ======================== HARDCODING

    col_name_all = []
    items_input_all = []
    for key in dict_features.keys():
        if key == "khoa_buoyNtide":
            for buoy in dict_features["khoa_buoyNtide"]:
                for ft in cfg.khoa_buoy_features:
                    khoa_buoy = read_khoa_buoy(pgdb, buoy, ft, cfg)
                    if ft == "wh":  # m to cm
                        khoa_buoy["kma_buoy"] = khoa_buoy["kma_buoy"] * 100
                    items_input_all.append(khoa_buoy)
                    col_name_all.append(f"KHOA-buoy-{buoy}-{ft}")

        elif key == "tide_station":
            # tide_station은 하나씩만 있다는 가정
            khoa_tide, khoa_tide_astro = read_khoa_tide_and_astro(
                pgdb, dict_features["tide_station"]
            )
            residual = pd.merge(khoa_tide, khoa_tide_astro, on="timestamp")
            residual["residual"] = residual["khoa_tide"] - residual["khoa_tide_astro"]
            residual.drop(["khoa_tide", "khoa_tide_astro"], axis=1, inplace=True)
            items_input_all.append(residual)
            col_name_all.append(f"residual")

            astro_future = khoa_tide_astro[
                khoa_tide_astro.timestamp.isin(indices_mustHave_future)
            ].reset_index()

        elif key == "kma_buoy":
            for target in dict_features["kma_buoy"]:
                for ft in cfg.kma_buoy_features:
                    kma_buoy_oneFt = read_kma_buoy(pgdb, target, ft, cfg)
                    if ft == "wh":  # m to cm
                        kma_buoy_oneFt["kma_buoy"] = kma_buoy_oneFt["kma_buoy"] * 100
                    items_input_all.append(kma_buoy_oneFt)
                    col_name_all.append(f"KMA-buoy-{target}-{ft}")

        elif key == "kma_asos":
            for asos in dict_features["kma_asos"]:
                kma_asos = read_kma_asos(pgdb, asos)
                items_input_all.append(kma_asos)
                col_name_all.append(f"KMA-asos-{asos}-rain")

        elif key == "river":
            for river in dict_features["river"]:
                df_river = read_river(pgdb, river)
                items_input_all.append(df_river)
                col_name_all.append(f"hrfco-riverObs-{river}-river")

        else:
            raise ValueError(f"Unknown type {key}")

    # ==========================================
    # 각 자료별로 합친 다음에 후처리

    # columns rename
    for item, col_name in zip(items_input_all, col_name_all):
        item.columns = ["timestamp", col_name]
    df_merged = reduce(
        lambda left, right: pd.merge(left, right, on="timestamp"), items_input_all
    )

    # add fake river if needed
    for col in df_merged.columns:
        if "river" in col:
            break
    else:  #FIXME: removeit!!! HARDCODING
        df_merged["hrfco-riverObs-3014670-river"] = 0.0
        if station == "incheon":
            df_merged["hrfco-riverObs-3012662-river"] = 0.0

    # 시간 선택하기
    indices = pd.date_range(
        start=pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H"),
        end=pd.to_datetime(cfg.str_date_ymdh, format="%Y%m%d%H"),
        freq="H",
    )
    df_merged = df_merged[df_merged.timestamp.isin(indices)]

    assert len(df_merged) == len(indices), "there is missing timestamp!!!"
    # for i, item in enumerate(items_input_all):
    #     print(item, col_name_all[i])

    # typhoon
    # 태풍은 기본으로 들어가니깐 하드코딩함. 조위관측소도 마찬가지긴 한데, 코드 구조상 위에 둠
    df_typhoon = read_typhoon(pgdb, dict_features["tide_station"])
    df_merged = pd.merge(df_merged, df_typhoon, on="timestamp")

    df_merged.set_index("timestamp", inplace=True)
    df_merged = df_merged.sort_index()

    # column reorder
    df_merged = df_merged[ds_tr.df.columns]

    # 풍속 0값 제거
    for feat in df_merged.filter(like="ws").columns:
        df_merged.loc[df_merged[feat] == 0, feat] = np.nan

    # wind speed rolling mean 6 hours
    for col_wind in df_merged.filter(like="ws").columns:
        df_merged[col_wind] = df_merged[col_wind].replace(-99, np.NaN)
        df_merged[col_wind] = (
            df_merged[col_wind].rolling(window=6, min_periods=1).mean()
        )

    # ap 튀는 값 제거
    for feat in df_merged.filter(like="ap").columns:
        df_merged.loc[df_merged[feat].diff().abs() >= 20, feat] = np.nan

    # wh 0값 제거
    for feat in df_merged.filter(like="wh").columns:
        df_merged.loc[df_merged[feat] == 0, feat] = np.nan

    # 전후 3시간 선형보간
    df_merged = df_merged.interpolate(
        method="linear", limit_direction="both", axis=0, limit=3
    )

    # ML은 lagging 수동으로 만들어줘서 넣엇으나, DL은 lagging을 모델전처리에서 작업하므로 생략
    return df_merged, astro_future


def load_from_db_DL(cfg: OmegaConf):
    cur_dir = pathlib.Path(os.path.abspath("."))
    meta_path = (
        str(pathlib.Path(os.path.abspath("."))) + f"/save/meta/{cfg.str_date_ymdh}"
    )

    if os.path.isdir(meta_path) == False:
        os.makedirs(meta_path)

    pgdb = psycopg2.connect(
        database=cfg.dbname,
        user=cfg.user,
        password=cfg.password,
        host=cfg.host,
        port=cfg.port,
    )

    for st in cfg.stations:
        result, astro_future = load_features_DL(cfg, st, pgdb)

        with open(f"{cur_dir}/save/meta/{cfg.str_date_ymdh}/{st}_dl.pkl", "wb") as f:
            pickle.dump(result, f)

        with open(
            f"{cur_dir}/save/meta/{cfg.str_date_ymdh}/astro_{st}_dl.pkl", "wb"
        ) as f:
            pickle.dump(astro_future, f)


if __name__ == "__main__":
    ...

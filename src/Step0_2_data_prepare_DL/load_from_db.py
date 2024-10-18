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
        f"select timestamp, value from twh_input where source='kma_asos_rain' and obs_post_id='{station}'",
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

    khoa_tide.sort_values("timestamp", inplace=True)
    khoa_tide_astro.sort_values("timestamp", inplace=True)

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

    # # 결측치 replace to nan : 나중에 모든 자료 일괄처리 함
    # kma_buoy_replaced = kma_buoy_replaced.replace(-np.inf, np.nan)

    # nan부분 수치모델로 대체
    kma_buoy_replaced["kma_buoy"] = np.where(
        pd.notnull(kma_buoy_replaced["kma_buoy"]) == True,
        kma_buoy_replaced["kma_buoy"],
        kma_buoy_replaced["value"],
    )
    kma_buoy_replaced.drop(labels="value", axis=1, inplace=True)

    kma_buoy_replaced.sort_values("timestamp", inplace=True)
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

    # # 결측치 replace to nan : 나중에 모든 자료 일괄처리 함
    # khoa_buoy_replaced = khoa_buoy_replaced.replace(-np.inf, np.nan)

    # nan부분 수치모델로 대체
    khoa_buoy_replaced["kma_buoy"] = np.where(
        pd.notnull(khoa_buoy_replaced["kma_buoy"]) == True,
        khoa_buoy_replaced["kma_buoy"],
        khoa_buoy_replaced["value"],
    )
    khoa_buoy_replaced.drop(labels="value", axis=1, inplace=True)

    khoa_buoy_replaced.sort_values("timestamp", inplace=True)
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

    kma_typhoon.sort_values("timestamp", inplace=True)
    return kma_typhoon


def read_river(pgdb: psycopg2.extensions.connection, station: str) -> pd.DataFrame:
    river = pd.read_sql(
        f"select timestamp, value from twh_input where source='hrfco_river' and obs_post_id='{station}'",
        pgdb,
    )
    river.columns = ["timestamp", "river"]

    river.sort_values("timestamp", inplace=True)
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
        start=pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M"),
        end=pd.to_datetime(cfg.dates_pred[-1], format="%Y%m%d%H%M"),
        freq=cfg.granularity,
        inclusive="right",
    )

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
            khoa_tide = khoa_tide[khoa_tide.timestamp <= cfg.str_date_ymdhm]
            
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

        elif key == "kma_asos_rain":
            # KMA_asos-245-rain에서 자료 끝에 2개가 안나옴. 왜그런지 디버깅 필요함.
            for asos in dict_features["kma_asos_rain"]:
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

    # 시간 선택하기
    indices = pd.date_range(
        start=pd.to_datetime(cfg.dates_lagging[-1], format="%Y%m%d%H%M"),
        end=pd.to_datetime(cfg.str_date_ymdhm, format="%Y%m%d%H%M"),
        freq=cfg.granularity,
    )
    df_merged = df_merged[df_merged.timestamp.isin(indices)]

    assert len(df_merged) == len(indices), "there is missing timestamp!!!"
    # for i, item in enumerate(items_input_all):
    #     print(item, col_name_all[i])

    # convert -np.inf to nan
    df_merged = df_merged.replace(-np.inf, np.nan)
    astro_future = astro_future.replace(-np.inf, np.nan)

    # typhoon
    # 태풍은 기본으로 들어가니깐 하드코딩함. 조위관측소도 마찬가지긴 한데, 코드 구조상 위에 둠
    df_typhoon = read_typhoon(pgdb, dict_features["tide_station"])
    df_merged = pd.merge(df_merged, df_typhoon, on="timestamp")

    df_merged.set_index("timestamp", inplace=True)
    df_merged = df_merged.sort_index()

    # column reorder
    assert set(df_merged.columns) == set(ds_tr.cols_3d), "column mismatch!!!"
    df_merged = df_merged[ds_tr.cols_3d]

    # 풍속 0값 제거
    for feat in df_merged.filter(like="ws").columns:
        df_merged.loc[df_merged[feat] == 0, feat] = np.nan

    # wind speed rolling mean 6 hours
    for col_wind in df_merged.filter(like="ws").columns:
        df_merged[col_wind] = df_merged[col_wind].replace(-np.inf, np.NaN)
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
    err_log = []
    cur_dir = pathlib.Path(os.path.abspath("."))
    meta_path = (
        str(pathlib.Path(os.path.abspath("."))) + f"/save/meta/{cfg.str_date_ymdhm}"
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

        with open(f"{cur_dir}/save/meta/{cfg.str_date_ymdhm}/{st}_dl.pkl", "wb") as f:
            pickle.dump(result, f)

        with open(
            f"{cur_dir}/save/meta/{cfg.str_date_ymdhm}/astro_{st}_dl.pkl", "wb"
        ) as f:
            pickle.dump(astro_future, f)

    return err_log


if __name__ == "__main__":
    ...

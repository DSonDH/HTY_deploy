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
        f"select timestamp, value from twh_input where source='kma_asos' and obs_post_id={station}",
        pgdb,
    )
    kma_asos.columns = ["timestamp", "asos_rain"]
    return kma_asos


def read_khoa_tide_and_astro(
    pgdb: psycopg2.extensions.connection, station: str
) -> pd.DataFrame:
    khoa_tide = pd.read_sql(
        f"select timestamp, value from twh_input where source='khoa_tide' and obs_post_id={station}",
        pgdb,
    )
    khoa_tide.columns = ["timestamp", "khoa_tide"]

    khoa_tide_astro = pd.read_sql(
        f"select timestamp, value from twh_input where source='khoa_tide_astro' and obs_post_id={station}",
        pgdb,
    )
    khoa_tide_astro.columns = ["timestamp", "khoa_tide_astro"]

    return khoa_tide, khoa_tide_astro


def read_kma_buoy(
    pgdb: psycopg2.extensions.connection, station: str, feature: str, cfg: OmegaConf
) -> pd.DataFrame:
    kma_buoy = pd.read_sql(
        f"select timestamp, value from twh_input where source='kma_buoy_{feature}' and obs_post_id={station}",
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
    kma_buoy_replaced["value_x"] = np.where(
        pd.notnull(kma_buoy_replaced["value_x"]) == True,
        kma_buoy_replaced["value_x"],
        kma_buoy_replaced["value_y"],
    )
    kma_buoy_replaced.drop(labels="value_y", axis=1, inplace=True)
    kma_buoy_replaced.columns = ["timestamp", "value"]
    return kma_buoy_replaced


def read_khoa_buoy(
    pgdb: psycopg2.extensions.connection, station: str, feature: str, cfg: OmegaConf
) -> pd.DataFrame:
    kma_buoy = pd.read_sql(
        f"select timestamp, value from twh_input where source='khoa_{feature}' and obs_post_id={station}",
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
    khoa_buoy_replaced["value_x"] = np.where(
        pd.notnull(khoa_buoy_replaced["value_x"]) == True,
        khoa_buoy_replaced["value_x"],
        khoa_buoy_replaced["value_y"],
    )
    khoa_buoy_replaced = khoa_buoy_replaced.replace(np.nan, -99)
    khoa_buoy_replaced.drop(labels="value_y", axis=1, inplace=True)
    khoa_buoy_replaced.columns = ["timestamp", f"khoa_{feature}"]

    return khoa_buoy_replaced


def read_typhoon(pgdb: psycopg2.extensions.connection, station: str) -> pd.DataFrame:
    dfs = []
    for ft in ["ap", "ws"]:
        for t in [0, 12, 24]:
            df_tmp = pd.read_sql(
                f"select timestamp, value from twh_input where source='typhn_{ft}_{t}' and obs_post_id='{station}'",
                pgdb,
            )
            df_tmp.columns = ["timestamp", f"typhoon_{ft}_{t}"]
            dfs.append(df_tmp)

    kma_typhoon = reduce(lambda left, right: pd.merge(left, right, on="timestamp"), dfs)
    return kma_typhoon


def read_river(pgdb: psycopg2.extensions.connection, station: str) -> pd.DataFrame:
    river = pd.read_sql(
        f"select timestamp, value from twh_input where source='hrfco_river' and obs_post_id={station}",
        pgdb,
    )
    river.columns = ["timestamp", "river"]
    return river


def load_features_DL(
    cfg: OmegaConf, station: str, pgdb: psycopg2.extensions.connection
):
    """
    type1   (khoa_tide)
    type2   (khoa_buoy)
    type3   (kma_buoy)
    type4   (kma_asos)
    type5   (hrfco_river)
    type6   (kma_typhoon)
    """

    # FIXME: 항별로 불러오는 자료 tree구조대로 불러오기
    # TODO: column순서가 중요하므로, dataloader의 정보를 읽어야함.

    dict_features = cfg.data_resources[station]
    ds_tr = joblib.load(f"models/DL/{station}/data_providers_cv1.h5")["dataset_tr"]
    
    # FIXME: kma1, kma2가 각각뭔지 알아야함.
    # 학습할 때 이걸 미리 잡아놨으면 좋은데...
    # 2번에서 안끝나고 3번 4번 이렇게 잡히는것도 있을듯
    # 그것 외에도 특징 columns 네이밍 규칙이 다 뒤죽박죽인듯함 나중에 헷갈려서 헬게이트 열릴 것 같음.
    # 
    ds_tr.df.columns



    col_eachStation = []
    for te in dict_features.keys():
        if te == "khoa_bouyNTide":
            list_khoa_buoy = []
            for buoy in dict_features["khoa_bouyNTide"]:
                list_khoa_buoy_oneFt = []
                for ft in cfg.khoa_buoy_features:
                    khoa_buoy = read_khoa_buoy(pgdb, buoy, ft, cfg)
                    list_khoa_buoy_oneFt.append(khoa_buoy)
                khoa_buoy = reduce(
                    lambda left, right: pd.merge(left, right, on="timestamp"),
                    list_khoa_buoy_oneFt,
                )
                list_khoa_buoy.append(khoa_buoy)
                # FIXME: col_eachStation에 어떤 feature가 있는지 저장해야함

        elif te == "tide_station":
            list_tide = []
            list_tide_astro = []
            for tide in dict_features["tide_station"]:
                khoa_tide, khoa_tide_astro = read_khoa_tide_and_astro(pgdb, tide)
                list_tide.append(khoa_tide)
                list_tide_astro.append(khoa_tide_astro)
                # FIXME: col_eachStation에 어떤 feature가 있는지 저장해야함

        elif te == "kma_buoy":
            list_kma_buoy = []
            for target in dict_features["kma_buoy"]:
                list_kma_buoy_oneFt = []
                for ft in cfg.kma_buoy_features:
                    kma_buoy_oneFt = read_kma_buoy(pgdb, ft, target)
                    list_kma_buoy_oneFt.append(kma_buoy_oneFt)
                kma_buoy = reduce(
                    lambda left, right: pd.merge(
                        left, right, on=["timestamp"], how="outer"
                    ),
                    list_kma_buoy_oneFt,
                )
                list_kma_buoy.append(kma_buoy)
                # FIXME: col_eachStation에 어떤 feature가 있는지 저장해야함


        elif te == "kma_asos":
            list_kma_asos = []
            for asos in dict_features["kma_asos"]:
                kma_asos = read_kma_asos(pgdb, asos)
                list_kma_asos.append(kma_asos)
                # FIXME: col_eachStation에 어떤 feature가 있는지 저장해야함


        elif te == "hrfco_river":
            df_rivers = []
            for river in dict_features["hrfco_river"]:
                river = read_river(pgdb, river)
                df_rivers.append(river)
                # FIXME: col_eachStation에 어떤 feature가 있는지 저장해야함

        else:
            raise ValueError(f"Unknown type {te}")

    # ==========================================
    # 각 자료별로 합친 다음에 후처리

    # FIXME: buoy나중에 얼마나 쓸 지 모르는데, 일반화가 필요함
    kma_buoy = kma_buoy.replace(np.nan, -99)
    kma_buoy2 = kma_buoy2.replace(np.nan, -99)
    kma_buoy.columns = ["timestamp", "ws1", "ap1", "wh1"]
    kma_buoy2.columns = ["timestamp", "ws2", "ap2", "wh2"]
    kma_asos.columns = ["timestamp", "rain"]

    # khoa_buoy
    # FIXME:TODO: 파고, 조위를 m -> cm로 변환하는게 여기서 진행되는게 맞지...? 나중에 모델 전처리에서 하는거 아닌거지 ... ?
    # 파고, astro, tide 다 변환해야함
    residual = pd.merge(khoa_tide, khoa_tide_astro, on="timestamp")
    residual["residual"] = (residual["khoa_tide"] - residual["khoa_tide_astro"]) / 100
    residual.drop(["khoa_tide", "khoa_tide_astro"], axis=1, inplace=True)

    # typhoon 
    # 태풍은 기본으로 들어가니깐 하드코딩함. 조위관측소도 마찬가지긴 한데, 코드 구조상 위에 둠
    df_typhoon = read_typhoon(pgdb, dict_features["tide_station"])


    # FIXME: dl에서는 이런 정보가 나중에 취합됨
    # 그리고 시간에 따라서 쭉 2차원으로 준비되어야지 전처리코드 그대로 써먹을 수 있음
    # merge all data
    df = reduce(
        lambda left, right: pd.merge(left, right, on="timestamp"),
        [list_khoa_buoy, list_kma_buoy, list_kma_asos, residual, df_rivers, df_typhoon],
    )

    # FIXME: 위에서 읽은 정보들을 바탕으로 column이름을 구성한다.
    col = ["timestamp"]
    col.extend(col_eachStation)
    col.extend(["residual", 
                "typhoon_ws_0",
                "typhoon_ws_12",
                "typhoon_ws_24",
                "typhoon_ap_0",
                "typhoon_ap_12",
                "typhoon_ap_24"])
    
    df["ws1"] = df["ws1"].replace(-99, np.NaN)
    df["ws1"] = df["ws1"].rolling(window=6, min_periods=1).mean()
    df["ws1"] = df["ws1"].replace(np.NaN, -99)

    df["ws2"] = df["ws2"].replace(-99, np.NaN)
    df["ws2"] = df["ws2"].rolling(window=6, min_periods=1).mean()
    df["ws2"] = df["ws2"].replace(np.NaN, -99)

    df.sort_values("timestamp", inplace=True, ignore_index=True)
    df.dropna(axis=0, inplace=True)

    df = df.replace(-99, np.NaN)
    df.fillna(method="ffill", inplace=True)
    df.fillna(method="bfill", inplace=True)

    # ML은 lagging 수동으로 만들어줘서 넣엇으나, DL은 lagging을 모델전처리에서 작업하므로 생략
    return df


def load_astro_DL(date: str, station: str, pgdb: psycopg2.extensions.connection):
    start_date = datetime.datetime.strptime(date, "%Y%m%d%H") - datetime.timedelta(
        hours=6
    )
    start_date = datetime.datetime.strftime(start_date, "%Y-%m-%d %H:%M:%S")
    end_date = datetime.datetime.strptime(date, "%Y%m%d%H") + datetime.timedelta(days=1)
    end_date = datetime.datetime.strftime(end_date, "%Y-%m-%d %H:%M:%S")
    # 인천
    if station == "incheon":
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
    if station == "janghang":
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
    if station == "tongyeong":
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
        result = load_features_DL(cfg, st, pgdb)

        with open(f"{cur_dir}/save/meta/{cfg.str_date_ymdh}/{st}.pkl", "wb") as f:
            pickle.dump(result, f)

        # astro는 나중에 비교용으로 스니깐 따로 저장
        r_astro = load_astro_DL(cfg.str_date_ymdh, st, pgdb)
        with open(f"{cur_dir}/save/meta/{cfg.str_date_ymdh}/astro_{st}.pkl", "wb") as f:
            pickle.dump(r_astro, f)


if __name__ == "__main__":
    ...

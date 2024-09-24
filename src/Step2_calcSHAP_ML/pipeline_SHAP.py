import os
import numpy as np
import pandas as pd
import joblib

from typing import Union
from omegaconf import OmegaConf

# def pipeline_SHAP() -> any:
#     """
#     calculate SHAP value
#     """
#     print()


import joblib
import pandas as pd
import shap
import numpy as np
from sqlalchemy import create_engine, text, REAL
import datetime
import sys
import pathlib


def shap_to_db_DL(cfg: OmegaConf):
    alchemyEngine = create_engine(
        "postgresql+psycopg2://{user}:{password}@{host}:{port}/{dbname}".format(
            dbname=cfg.dbname,
            user=cfg.user,
            host=cfg.host,
            password=cfg.password,
            port=cfg.port,
            table_nm="twh_outputs",
        )
    )

    dbConnection = alchemyEngine.connect()

    date = cfg.str_date_ymdh

    root_dir = pathlib.Path(os.path.abspath("."))
    # root_dir = pathlib.Path(os.path.abspath(".")).parent
    print("SHAP value extraction start!")

    for station in cfg.stations:
        time_count = 1
        model_path = f"{root_dir}/models/twh/reproduce_{station}_allSite_residual.h5"
        model = joblib.load(model_path)
        with open(f"{root_dir}/save/meta/{date}/{station}_24Hpred.pkl", "rb") as r:
            data = joblib.load(r)
        with open(f"{root_dir}/save/meta/{date}/{station}.pkl", "rb") as r_t:
            data_t = joblib.load(r_t)
        data = list(data.values())
        data_t = data_t[
            [
                "typhoonAP-00",
                "typhoonAP-12",
                "typhoonAP-24",
                "typhoonWS-00",
                "typhoonWS-12",
                "typhoonWS-24",
            ]
        ]
        zero = pd.DataFrame(
            [
                [
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                ]
            ]
        )
        kma_ws1 = data[0]
        kma_ws2 = data[1]
        kma_ap1 = data[2]
        kma_ap2 = data[3]
        kma_wh1 = data[4]
        kma_wh2 = data[5]
        if station == "incheon":
            residual = data[6]
            temp = pd.concat(
                [
                    kma_ws1,
                    kma_ap1,
                    kma_wh1,
                    kma_ws2,
                    kma_ap2,
                    kma_wh2,
                    zero,
                    zero,
                    zero,
                    zero,  # rain,solar  FIXME: rain 추가
                    zero,  # river
                    residual,
                    data_t,
                ],
                axis=1,
            )
        elif station == "janghang":
            river1 = data[6]
            river2 = data[7]
            residual = data[8]
            temp = pd.concat(
                [
                    kma_ws1,
                    kma_ap1,
                    kma_wh1,
                    kma_ws2,
                    kma_ap2,
                    kma_wh2,
                    zero,
                    zero,
                    zero,
                    zero,  # rain,solar FIXME: rain 추가
                    river1,
                    river2,
                    residual,
                    data_t,
                ],
                axis=1,
            )
        elif station == "tongyeong":
            residual = data[6]
            temp = pd.concat(
                [
                    kma_ws1,
                    kma_ap1,
                    kma_wh1,
                    kma_ws2,
                    kma_ap2,
                    kma_wh2,
                    zero,
                    zero,
                    zero,
                    zero,  # rain,solar FIXME: rain 추가
                    zero,
                    zero,
                    zero,  # khoa
                    zero,  # river
                    residual,
                    data_t,
                ],
                axis=1,
            )
        temp = temp.drop(0)
        temp = temp.fillna(0)

        for reg in range(24):
            data_X = pd.DataFrame()
            if station == "incheon":
                for j in range(7):
                    for i in range(11):
                        data_X = pd.concat(
                            [data_X, temp.iloc[:, [reg + i * 31 + j]]], axis=1
                        )
                for j in range(6):
                    data_X = pd.concat([data_X, temp.iloc[:, [reg + 341 + j]]], axis=1)
                for j in range(6):
                    data_X = pd.concat([data_X, temp.iloc[:, [372 + j]]], axis=1)
            elif station == "janghang":
                for j in range(7):
                    for i in range(12):
                        data_X = pd.concat(
                            [data_X, temp.iloc[:, [reg + i * 31 + j]]], axis=1
                        )
                for j in range(6):
                    data_X = pd.concat([data_X, temp.iloc[:, [reg + 372 + j]]], axis=1)
                for j in range(6):
                    data_X = pd.concat([data_X, temp.iloc[:, [403 + j]]], axis=1)
            elif station == "tongyeong":
                for j in range(7):
                    for i in range(14):
                        data_X = pd.concat(
                            [data_X, temp.iloc[:, [reg + i * 31 + j]]], axis=1
                        )
                for j in range(6):
                    data_X = pd.concat([data_X, temp.iloc[:, [reg + 434 + j]]], axis=1)
                for j in range(6):
                    data_X = pd.concat([data_X, temp.iloc[:, [465 + j]]], axis=1)
            # print(data_X)
            data_np = data_X.to_numpy()
            explainer = shap.TreeExplainer(model)
            shap_value = explainer(data_X)
            # print(shap_value.values)

            if station == "incheon":
                temp_shap = np.zeros((len(data_X), 13), dtype=float)
                temp_shap2 = np.zeros((len(data_X), 5), dtype=float)
                for i in range(len(data_X)):
                    for j in range(11):
                        # lag 합친것
                        temp_shap[i, j] = (
                            shap_value.values[i][j]
                            + shap_value.values[i][j + 11]
                            + shap_value.values[i][j + 22]
                            + shap_value.values[i][j + 33]
                            + shap_value.values[i][j + 44]
                            + shap_value.values[i][j + 55]
                            + shap_value.values[i][j + 66]
                        ) / 7
                    # residual
                    temp_shap[i, 11] = (
                        shap_value.values[i, 77]
                        + shap_value.values[i, 78]
                        + shap_value.values[i, 79]
                        + shap_value.values[i, 80]
                        + shap_value.values[i, 81]
                        + shap_value.values[i, 82]
                    ) / 6
                    # typhoon
                    temp_shap[i, 12] = (
                        shap_value.values[i, 83]
                        + shap_value.values[i, 84]
                        + shap_value.values[i, 85]
                        + shap_value.values[i, 86]
                        + shap_value.values[i, 87]
                        + shap_value.values[i, 88]
                    ) / 6

                    temp_shap2[i, 0] = (
                        temp_shap[i, 0] + temp_shap[i, 3]
                    ) / 2  # ws1 + ws2
                    temp_shap2[i, 1] = (
                        temp_shap[i, 1] + temp_shap[i, 4]
                    ) / 2  # ap1 + ap2
                    temp_shap2[i, 2] = (
                        temp_shap[i, 2] + temp_shap[i, 5]
                    ) / 2  # wh1 + wh2
                    temp_shap2[i, 3] = temp_shap[i, 10]  # river height
                    temp_shap2[i, 4] = temp_shap[i, 12]  # Typhoon
            elif station == "janghang":
                temp_shap = np.zeros((len(data_X), 14), dtype=float)
                temp_shap2 = np.zeros((len(data_X), 5), dtype=float)
                for i in range(len(data_X)):
                    for j in range(12):
                        # lag 합친것
                        temp_shap[i, j] = (
                            shap_value.values[i][j]
                            + shap_value.values[i][j + 12]
                            + shap_value.values[i][j + 24]
                            + shap_value.values[i][j + 36]
                            + shap_value.values[i][j + 48]
                            + shap_value.values[i][j + 60]
                            + shap_value.values[i][j + 72]
                        ) / 7
                    # residual
                    temp_shap[i, 12] = (
                        shap_value.values[i, 84]
                        + shap_value.values[i, 85]
                        + shap_value.values[i, 86]
                        + shap_value.values[i, 87]
                        + shap_value.values[i, 88]
                        + shap_value.values[i, 89]
                    ) / 6
                    # typhoon
                    temp_shap[i, 13] = (
                        shap_value.values[i, 90]
                        + shap_value.values[i, 91]
                        + shap_value.values[i, 92]
                        + shap_value.values[i, 93]
                        + shap_value.values[i, 94]
                        + shap_value.values[i, 95]
                    ) / 6

                    temp_shap2[i, 0] = (
                        temp_shap[i, 0] + temp_shap[i, 3]
                    ) / 2  # ws1 + ws2
                    temp_shap2[i, 1] = (
                        temp_shap[i, 1] + temp_shap[i, 4]
                    ) / 2  # ap1 + ap2
                    temp_shap2[i, 2] = (
                        temp_shap[i, 2] + temp_shap[i, 5]
                    ) / 2  # wh1 + wh2
                    temp_shap2[i, 3] = (
                        temp_shap[i, 10] + temp_shap[i, 11]
                    ) / 2  # river height
                    temp_shap2[i, 4] = temp_shap[i, 13]  # Typhoon
            elif station == "tongyeong":
                temp_shap = np.zeros((len(data_X), 16), dtype=float)
                temp_shap2 = np.zeros((len(data_X), 5), dtype=float)
                for i in range(len(data_X)):
                    for j in range(14):
                        # lag 합친것
                        temp_shap[i, j] = (
                            shap_value.values[i][j]
                            + shap_value.values[i][j + 14]
                            + shap_value.values[i][j + 28]
                            + shap_value.values[i][j + 42]
                            + shap_value.values[i][j + 56]
                            + shap_value.values[i][j + 70]
                            + shap_value.values[i][j + 84]
                        ) / 7
                    # residual
                    temp_shap[i, 14] = (
                        shap_value.values[i, 98]
                        + shap_value.values[i, 99]
                        + shap_value.values[i, 100]
                        + shap_value.values[i, 101]
                        + shap_value.values[i, 102]
                        + shap_value.values[i, 103]
                    ) / 6
                    # typhoon
                    temp_shap[i, 15] = (
                        shap_value.values[i, 104]
                        + shap_value.values[i, 105]
                        + shap_value.values[i, 106]
                        + shap_value.values[i, 107]
                        + shap_value.values[i, 108]
                        + shap_value.values[i, 109]
                    ) / 6

                    temp_shap2[i, 0] = (
                        temp_shap[i, 0] + temp_shap[i, 3]
                    ) / 2  # ws1 + ws2
                    temp_shap2[i, 1] = (
                        temp_shap[i, 1] + temp_shap[i, 4]
                    ) / 2  # ap1 + ap2 +KHOA // temp_shap[i][10] khoa 날림
                    temp_shap2[i, 2] = (
                        temp_shap[i, 2] + temp_shap[i, 5]
                    ) / 2  # wh1 + wh2 +KHOA // temp_shap[i][11] khoa 날림
                    temp_shap2[i, 3] = temp_shap[i, 13]  # river height
                    temp_shap2[i, 4] = temp_shap[i, 15]  # Typhoon
            # print(temp_shap2)
            ar = np.abs(temp_shap2[0]).astype("float")
            data_mm = ar / float(np.sum(ar))
            # print(data_mm)

            result = pd.DataFrame()
            result["item_code"] = [
                "SHAP_WIND_SPED",
                "SHAP_AIR_PRES",
                "SHAP_WAVE_HEIGHT",
                "SHAP_RIVER",
                "SHAP_TYPHOON",
            ]
            if station == "incheon":
                result["obs_post_id"] = "DT_0001"
            elif station == "janghang":
                result["obs_post_id"] = "DT_0024"
            elif station == "tongyeong":
                result["obs_post_id"] = "DT_0014"
            result["value"] = data_mm

            result["timestamp"] = datetime.datetime.strptime(
                date, "%Y%m%d%H"
            ) + datetime.timedelta(hours=time_count)
            time_count = time_count + 1

            for index, row in result.iterrows():
                upsert_query = text(
                    f"""
                    INSERT INTO twh_outputs (obs_post_id, item_code, value, timestamp)
                    VALUES (:obs_post_id, :item_code, :value, :timestamp)
                    ON CONFLICT (timestamp, obs_post_id, item_code)
                    DO UPDATE SET value = EXCLUDED.value;
                """
                )

                dbConnection.execute(
                    upsert_query,
                    {
                        "timestamp": row["timestamp"],
                        "obs_post_id": row["obs_post_id"],
                        "item_code": row["item_code"],
                        "value": row["value"],
                    },
                )
            dbConnection.commit()


if __name__ == "__main__":
    shap_to_db_DL(sys.argv[1])

    #
    # for station in stations:
    #     model_path=f'deploy/models/twh/reproduce_{station}_allSite_residual.h5'
    #     model=joblib.load(model_path)

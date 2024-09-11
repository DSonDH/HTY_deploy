import os
import joblib
import pandas as pd
import numpy as np
import pathlib
import datetime

from typing import Union
from omegaconf import DictConfig, OmegaConf
from sqlalchemy import create_engine, text
from .pipeline_inference import pipeline_inference_ML
from .pipeline_preprocess import pipeline_preprocess_ML
from utils import logger, convert_pred_hours


def reproduce_using_prediction_readingLog_ML(cfg: Union[DictConfig, OmegaConf]) -> None:
    """
    한 항에 대해서
    1. 24h predition
    2. 1번 결과를 훑으며 reproduction
    3. 2번 결과 반환, 2번의 입력자료를 meta에 저장
    """
    # =====================================
    # prediction 단계
    print("Each feature 24hour prediciton start!")

    root_dir = pathlib.Path(os.path.abspath(".")).parent

    list_all_models = os.listdir(f"{root_dir}/HTY_deploy/models/twh/")
    cfg.exp_name = "predict_deploy"
    cfg.is_timeseries_forecast = True
    cfg.do_diff_input = True
    X_origin = joblib.load(f"{cfg.meta_path}/{cfg.str_date_ymdh}/{cfg.station}.pkl")

    if (X_origin == -99.0).any().sum() > 0:
        print("There are missing values in the input data!")

    X_predict_dict = {}
    # for all given X's columns
    for col in X_origin.columns:
        if "riverHeight" in col:
            feature = "riverHeight"
        elif "residual" in col:
            feature = "residual"

        else:
            feature = col.split("-")[0]

        cfg.feat_name_with_site = col.split("_")[0]

        if feature == "residual":
            sites = ["allSite"]
            if len(sites) == 0:
                logger(cfg.str_date_ymdh, "residual data do not exist!")

        elif feature == "riverHeight":
            sites = [
                item.split("_")[2]
                for item in list_all_models
                if f"{cfg.station}" in item and feature in item
            ]
            if len(sites) == 0 and cfg.station == "janghang":
                logger(cfg.str_date_ymdh, "riverHeight data do not exist!")

        else:
            # buoyKMA 또는 buoyKHOA
            if "KHOA" in col:
                sites = ["남해동부"]
                cfg.y_keyword = "buoyKHOA"
            else:
                sites = [
                    item.split("_")[2]
                    for item in list_all_models
                    if f"{cfg.station}" in item and feature in item
                ]
                cfg.y_keyword = "buoyKMA"

            if len(sites) == 0:
                if "rain" not in feature:
                    pass
                elif "solar" in feature:
                    pass
                else:
                    logger(cfg.str_date_ymdh, f"Data {feature} do not exist!")

        for idx_site, site in enumerate(sites):
            if cfg.station == "tongyeong" and "KHOA" in col:
                # 이 부분은 모델 안만들었음
                continue

            cfg.site = site
            cfg.pred_feature = feature

            # data load
            X, meta = pipeline_preprocess_ML(cfg, X_origin)

            # get prediction result
            (infer_test, X_obs_one_feature_predict) = pipeline_inference_ML(
                cfg, X, meta
            )

            if feature == "residual":
                X_obs_one_feature_predict_select = X_obs_one_feature_predict.filter(
                    like=feature
                )
            elif cfg.station == "janghang" and feature == "riverHeight":
                X_obs_one_feature_predict_select = X_obs_one_feature_predict.filter(
                    like=feature
                ).filter(like=f"riverHeight{idx_site + 1}")
            elif cfg.station == "tongyeong" and cfg.y_keyword == "buoyKHOA":
                X_obs_one_feature_predict_select = X_obs_one_feature_predict.filter(
                    like=feature
                ).filter(like=f"{cfg.y_keyword}")
            else:
                X_obs_one_feature_predict_select = X_obs_one_feature_predict.filter(
                    like=feature
                ).filter(like=f"{cfg.y_keyword}{idx_site + 1}")

            model_predict_out = infer_test
            df_model_predict_out = pd.DataFrame(
                index=X_obs_one_feature_predict_select.index,
                data=model_predict_out,
                columns=[
                    f"{cfg.feat_name_with_site}_future{item}" for item in range(1, 25)
                ],
            )

            oneFeat_oneSite = pd.concat(
                [X_obs_one_feature_predict_select, df_model_predict_out], axis=1
            )
            X_predict_dict.update({f"{cfg.station}_{site}_{feature}": oneFeat_oneSite})
            if len(oneFeat_oneSite.columns) != 31:
                logger(
                    cfg.str_date_ymdh,
                    "input or inference time has missing informations!",
                )

    joblib.dump(
        X_predict_dict,
        f"{cfg.meta_path}/{cfg.str_date_ymdh}/{cfg.station}_24Hpred.pkl",
    )

    print("24H prediction result merging start!")
    # ==========================================================================
    # merge X_reproduce with y_predicted each feature
    # ==========================================================================
    cfg.exp_name = "reproduce_deploy"
    cfg.is_timeseries_forecast = False
    cfg.do_diff_input = False
    cfg.pred_feature = "residual"
    cfg.pred_hour = 0

    X_origin = joblib.load(f"{cfg.meta_path}/{cfg.str_date_ymdh}/{cfg.station}.pkl")

    # 실제 reproduce 전처리 과정 중 하나 : 불필요한 입력 자료 제거
    column_select = []
    meta_tmp = []
    for col in X_origin.columns:
        if "typhoon" in col:
            meta_tmp.append(col)
            continue
        for item in cfg.input_features:
            if item in col:  # typhoon정보는 여기서 하드코딩으로 추가함
                column_select.append(col)
                break

    X_reproduce = X_origin[column_select]

    # X_dump에 예측자료 함께 쌓을것임
    X_dump = X_reproduce.copy()

    lagging_features = X_dump.filter(like="lag06").columns
    for col in lagging_features:
        if "riverHeight" in col:
            feature = "riverHeight"
        elif "residual" in col:
            feature = "residual"
        else:
            feature = col.split("-")[0]

        sites = [
            item.split("_")[2]
            for item in list_all_models
            if f"{cfg.station}" in item and feature in item
        ]

        if "buoyKMA" in col:
            site_kor = sites[int(col.split("_")[0][-1]) - 1]
            data = X_predict_dict[f"{cfg.station}_{site_kor}_{feature}"].filter(
                like=f"future"
            )

            idx_site = sites.index(site_kor) + 1
            toBeAppended = pd.DataFrame(
                index=data.index,
                data=data.values,
                columns=[
                    f"{feature}-buoyKMA{idx_site}_future{i:02d}" for i in range(1, 25)
                ],
            )
        else:
            if "residual" in col:
                data = X_predict_dict[f"{cfg.station}_allSite_residual"]

                # future inferenced residual값 X_reproduce2에 추가
                data_future = data.filter(like=f"future")  # future 정보 선택
                toBeAppended = pd.DataFrame(
                    index=data_future.index,
                    data=data_future.values,
                    columns=[f"{feature}_future{i:02d}" for i in range(1, 25)],
                )
            elif cfg.station == "janghang" and "riverHeight" in col:
                site_kor = sites[int(col.split("_")[0][-1]) - 1]
                data = X_predict_dict[f"{cfg.station}_{site_kor}_{feature}"].filter(
                    like=f"future"
                )

                idx_site = sites.index(site_kor) + 1
                toBeAppended = pd.DataFrame(
                    index=data.index,
                    data=data.values,
                    columns=[
                        f"riverHeight{idx_site}_future{i:02d}" for i in range(1, 25)
                    ],
                )
            else:
                feature_noSuffix = col.split("_")[0]
                toBeAppended = pd.DataFrame(
                    index=X_dump.index,
                    data=np.zeros((len(X_dump), 24)),
                    columns=[f"{feature_noSuffix}_future{i:02d}" for i in range(1, 25)],
                )

        X_dump = pd.concat([X_dump, toBeAppended], axis=1)

    print("Total Wave Height conversion start! \n")
    # ==========================================================================
    # TODO final reproduction 작업
    # ==========================================================================
    # merging finished!
    # reproduction model do inference !
    columns_lagging = [f"lag{i:02d}" for i in range(5, -1, -1)]
    columns = columns_lagging + [f"future{i:02d}" for i in range(1, 25, 1)]
    columns_reproduce = [f"lag{i:02d}" for i in range(6, -1, -1)]

    # best reproduce model불러와서 결과 확인
    df_residual = pd.DataFrame(index=X_dump.index)
    cfg.feat_name_with_site = "residual"

    for pred_idx in range(0, 24):
        X_reproduce_tmp = pd.DataFrame(index=X_dump.index, columns=X_reproduce.columns)

        columns_tmp = columns[pred_idx : pred_idx + 7]

        for col in X_reproduce_tmp.columns:
            # lag 몇인지 따라서 col_tmp에서 선택
            idx = columns_reproduce.index(col.split("_")[-1])
            col_from = f"{col.split('_')[0]}_{columns_tmp[idx]}"

            X_reproduce_tmp[col] = X_dump[col_from]

        # 해일고 예측 모델은 residual_lag00 없애야 함
        X_reproduce_tmp.drop(columns=["residual_lag00"], inplace=True)
        if X_reproduce_tmp.isna().any(axis=1).sum() != 0:
            logger(cfg.str_date_ymdh, "nan was generated from mysterious source")

        # metric calculation
        # 미래의 재현성능이니까, 현재의 재현정답을 shift시킨다.
        typhoon_meta = X_origin[meta_tmp]
        X_reproduce_tmp_with_typhoon = pd.concat(
            [X_reproduce_tmp, typhoon_meta], axis=1
        )
        X_edit, meta = pipeline_preprocess_ML(cfg, X=X_reproduce_tmp_with_typhoon)
        infer_step4, X_obs_step4 = pipeline_inference_ML(cfg, X_edit, meta)

        infer_step4 *= 100  # cm로 변환. pipeline_inference에서는 인자별 예측도 하므로 거기서 100곱하면 큰일남.

        # df에 column만 지정하고 대입을 pd.Series로 하면
        # 인덱스 알아서 찾고, 빈데는 nan으로 채워서 새로운 칼럼 생성됨!
        df_residual[f"residual_infer{pred_idx + 1:02d}"] = infer_step4

    df_astro = joblib.load(
        f"{cfg.root_dir}/HTY_deploy/save/meta/{cfg.str_date_ymdh}/astro_{cfg.station}.pkl"
    )
    df_astro_val = df_astro.iloc[7:]["value"]

    # 예측 천문조값 합쳐야 함 !!
    df_TWH = df_residual.copy()
    df_TWH.rename(
        columns={old: old.replace("residual", "TWH") for old in df_residual.columns},
        inplace=True,
    )

    df_TWH[:] = df_residual.values + df_astro_val.values

    # save
    df_TWH.reset_index(inplace=True)
    df_TWH.to_csv(
        f"{cfg.root_dir}/HTY_deploy/save/meta/{cfg.str_date_ymdh}/{cfg.station}_24pred_TWH.csv"
    )


def run_step1_allPort_ML(cfg_base: OmegaConf) -> None:
    """
    base configure 설정
    항별로 pred_infer결과 (24시간 총수위 예측값 반환)
    """
    cfg_base.is_step4 = True
    cfg_base.pred_hours = ["range(1_24_1)"]
    cfg_base.pred_hours_decoded = convert_pred_hours(cfg_base.pred_hours)
    # # cfg_base.meta_path = f"{cfg_base.root_dir}/save/meta"
    cfg_base.meta_path = f"{cfg_base.root_dir}/HTY_deploy/save/meta"

    # =================
    for station in cfg_base.stations:
        cfg_base.station = station

        # cfg for eash station
        cfg = cfg_base.copy()
        cfg.pred_hour = cfg.pred_hours[0]  # 어차피 예측시간 1개니깐 하드코딩함
        cfg.pred_hour_decoded = cfg.pred_hours_decoded[0]

        print(
            f"\n================ {station.upper()} AI model inference start! ================"
        )
        reproduce_using_prediction_readingLog_ML(cfg)

        # outputDB에 저장
        # new_connection1 = (
        #     f"dbname={cfg.dbname} user={cfg.user} host={cfg.host} "
        #     + f"password={cfg.password} port={cfg.port}"
        # )
        alchemyEngine = create_engine(
            f"postgresql+psycopg2://{cfg.user}:{cfg.password}@{cfg.host}:{cfg.port}/{cfg.dbname}"
        )
        try:
            dbConnection = alchemyEngine.connect()
        except:
            logger("20240122", "main.py -> output DB connection failed!")

        # 날짜 설정
        now = cfg.str_date_ymdh

        # 분단위 정보가 필요하니깐, main에서 str_date_ymdhM도 설정해야함
        # 매분 업데이트하고싶어도 api업데이트주기가 못따라와서 20분마다 업데이트해야함
        # 20분의 기준은 24분예측보다는 빨리 업데이트해야지 빈 시간이 없기 때문임.
        # 이는 48분 72분 예측을 안해서 생기는 제약.
        if 'T' in cfg.granularity:
            timeDelta = datetime.timedelta(minutes=int(cfg.granularity[:-1]) * 24)
        elif 'H' in cfg.granularity:
            timeDelta = datetime.timedelta(hours=int(cfg.granularity[:-1]) * 24)
        else:
            raise ValueError("granularity must be 'T' or 'H'")
        
        tomorrow = datetime.datetime.strptime(now, "%Y%m%d%H") + timeDelta
        tomorrow = datetime.datetime.strftime(tomorrow, "%Y%m%d%H")

        # dummy data of TWH, SHAP
        index = pd.date_range(
            f"{now[:-2]} {now[8:]}0000",
            f"{tomorrow[:-2]} {tomorrow[8:]}0000",
            freq="1H",
        )
        index = index[:-1]
        index = index + pd.Timedelta(hours=1)
        twh_path = f"{pathlib.Path(os.path.abspath('.'))}/save/meta/{now}/{station}_24pred_TWH.csv"
        # twh_path = f"{cfg.root_dir}/HTY_deploy/save/meta/{cfg.str_date_ymdh}/{cfg.station}_24pred_TWH.csv"

        twh_fromAI = pd.read_csv(twh_path, index_col="timestamp")
        twh_fromAI.drop(columns=["Unnamed: 0"], inplace=True)
        twh = twh_fromAI.values.tolist()[0]

        if station == "incheon":
            st = "DT_0001"
        elif station == "janghang":
            st = "DT_0024"
        elif station == "tongyeong":
            st = "DT_0014"

        data_twh = [[st, "TWH", twh[i], index[i]] for i in range(24)]
        df_twh = pd.DataFrame(
            index=index,
            data=data_twh,
            columns=["obs_post_id", "item_code", "value", "timestamp"],
        )
        # df_twh.to_sql("twh_outputs", dbConnection, if_exists="append", index=False)

        for index, row in df_twh.iterrows():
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

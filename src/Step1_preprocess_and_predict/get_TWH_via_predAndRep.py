from typing import Union

import os
import joblib
import pandas as pd
import numpy as np
import argparse

from pathlib import Path
from omegaconf import DictConfig, OmegaConf
from datetime import datetime

from pipeline_inference import pipeline_inference
from pipeline_preprocess import pipeline_preprocess
from utils import logger, convert_pred_hours, get_singleColName_from_multiCol


def reproduce_using_prediction_readingLog(
    cfg: Union[DictConfig, OmegaConf],
    roc: str,
) -> None:
    """
    한 항에 대해서
    1. 24h predition
    2. 1번 결과를 훑으며 reproduction
    3. 2번 결과 반환, 2번의 입력자료를 meta에 저장
    """
    
    # =====================================
    # prediction 단계

    list_all_models = os.listdir(f"models/twh/")
    cfg.is_timeseries_forecast = True
    cfg.do_diff_input = True

    X_origin = joblib.load(
        f"{cfg.meta_path}/{cfg.str_time_ymd}/{cfg.station}_{cfg.str_time_ymd}.pkl"
    )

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
                logger(cfg.str_time_ymd, "residual data do not exist!")

        elif feature == "riverHeight":
            sites = [
                item.split("_")[2]
                for item in list_all_models
                if f"{cfg.station}" in item and feature in item
            ]
            if len(sites) == 0:
                logger(cfg.str_time_ymd, "riverHeight data do not exist!")

        else:
            sites = [
                item.split("_")[2]
                for item in list_all_models
                if f"{cfg.station}" in item and feature in item
            ]
            cfg.y_keyword = "buoyKMA"
            if len(sites) == 0:
                logger(cfg.str_time_ymd, "buoyKMA data do not exist!")

        for idx_site, site in enumerate(sites):
            cfg.site = site
            cfg.pred_feature = feature

            if feature != "residual":
                idx_site = int(col.split("_")[0][-1]) - 1
                cfg.site_idx = idx_site

            # data load
            X, meta = pipeline_preprocess(cfg, X_origin)

            # get prediction resul
            (infer_test, X_obs_one_feature_predict) = pipeline_inference(cfg, X, meta)

            if feature == "residual":
                X_obs_one_feature_predict_select = X_obs_one_feature_predict.filter(
                    like=feature
                )

            elif cfg.station == "Janghang" and feature == "riverHeight":
                X_obs_one_feature_predict_select = X_obs_one_feature_predict.filter(
                    like=feature
                ).filter(like=f"riverHeight{idx_site + 1}")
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
                    cfg.str_time_ymd,
                    "input or inference time has missing informations!",
                )

    joblib.dump(
        X_predict_dict,
        f"{cfg.meta_path}/{cfg.str_time_ymd}/{cfg.station}_{cfg.str_time_ymd}_24Hpred.pkl",
    )

    # ==========================================================================
    # TODO merge X_reproduce with y_predicted each feature
    # ==========================================================================
    #
    cfg.is_timeseries_forecast = False
    cfg.do_diff_input = False
    cfg.exp_name = cfg.step4.exp_name_reproduce
    cfg.pred_feature = "residual"
    cfg.pred_hour = 0

    X_origin = joblib.load(
        f"{cfg.meta_path}/{cfg.str_time_ymd}/{cfg.station}_{cfg.str_time_ymd}.pkl"
    )

    # 실제 reproduce 전처리 과정 중 하나 : 불필요한 입력 자료 제거
    column_select = []
    for col in X_origin.columns:
        for item in cfg.input_features:
            if item in col:
                column_select.append(col)
                break

    # TODO: typhoon 정보 날라감 ... 이게 맞나?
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

            X_dump = pd.concat([X_dump, toBeAppended], axis=1)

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
                X_dump = pd.concat([X_dump, toBeAppended], axis=1)
            else:
                toBeAppended = pd.DataFrame(
                    index=X_dump.index,
                    data=np.zeros((len(X_dump), 24)),
                    columns=[f"{feature}_future{i:02d}" for i in range(1, 25)],
                )
                X_dump = pd.concat([X_dump, toBeAppended], axis=1)
    #
    # ==========================================================================
    # TODO final reproduction 작업
    # ==========================================================================
    # merging finished!
    # reproduction model do inference !
    columns_lagging = [f"lag{i:02d}" for i in range(5, -1, -1)]
    columns = columns_lagging + [f"future{i:02d}" for i in range(1, 25, 1)]
    columns_reproduce = [f"lag{i:02d}" for i in range(6, -1, -1)]

    # best reproduce model불러와서 결과 확인
    df_final = pd.DataFrame(index=X_dump.index)

    for pred_idx in range(0, 24):
        X_reproduce_tmp = pd.DataFrame(index=X_dump.index, columns=X_reproduce.columns)

        columns_tmp = columns[pred_idx : pred_idx + 7]

        for col in X_reproduce_tmp.columns:
            # lag 몇인지 따라서 col_tmp에서 선택
            idx = columns_reproduce.index(col.split("_")[-1])
            col_from = f"{col.split('_')[0]}_{columns_tmp[idx]}"
            
            # FIXME:TODO: 여기부터 디버깅하면 됨
            # X_dump 칼럼이름이 "rain1_lag06_future24" 가 아니라 
            # "rain_future24"이런 식이 되어야 할거같다.
            X_reproduce_tmp[col] = X_dump[col_from]

        # X index는 유지하고, 모델 infer결과 칼럼을 future??번으로 설정한다.
        assert (
            len(X_reproduce_tmp.filter(like="residual_lag00").columns) == 0
        ), "residual lag00은 고려 안함!"
        assert (
            X_reproduce_tmp.isna().any(axis=1).sum() == 0
        ), "nan was generated from mysterious source ..."

        # metric calculation
        # 미래의 재현성능이니까, 현재의 재현정답을 shift시킨다.
        step4_gt_shifted = y_reproduce_gt.shift(periods=-(pred_idx + 1), freq="60T")
        intersection_y = y_reproduce_gt.index.intersection(step4_gt_shifted.index)
        step4_gt_shifted = step4_gt_shifted.loc[intersection_y]
        gt_TWH_lag_tmp = gt_TWH_lag.loc[intersection_y]

        X_edit, y_edit, cv, meta = pipeline_preprocess(
            cfg,
            X_replace=X_reproduce_tmp.loc[intersection_y],
            y_replace=step4_gt_shifted,
        )
        (
            df_debug,
            scores_step4,
            obs_infer_step4,
            best_model,
            X_obs_step4,
        ) = pipeline_inference(
            cfg,
            0,
            X_edit,
            y_edit,
            None,
            None,
            meta,
            cv,
            pd.DataFrame(),
            trained_model=model_reproduce,
        )
        print(f"pred hour {pred_idx + 1} : {scores_step4}")

        # residual_gt, residual_infer, TWH_gt 저장
        # inference 시간대마다 instance수가 달라질 수 있음 : nan으로 남음

        obs_infer_step4_sorted = obs_infer_step4.sort_index()

        # df에 column만 지정하고 대입을 pd.Series로 하면
        # 인덱스 알아서 찾고, 빈데는 nan으로 채워서 새로운 칼럼 생성됨!
        df_final[f"residual_gt{pred_idx + 1:02d}"] = obs_infer_step4[
            obs_infer_step4.filter(like="obs").columns[0]
        ]

        df_final[f"residual_infer{pred_idx + 1:02d}"] = obs_infer_step4[
            obs_infer_step4.filter(like="infer").columns[0]
        ]

    # TODO:FIXME: 예측 천문조값을 민기씨한테 요청해서 합쳐야 함 !!
    # TODO: save to pkl
    df_final.to_csv(
        f"{cfg.meta_save_path}/df_TWHbyPredAIModel_{cfg.station}.csv",
        encoding="euc-kr",
    )


if __name__ == "__main__":
    """
    base configure 설정
    항별로 pred_infer결과 (24시간 총수위 예측값 반환)
    """
    parser = argparse.ArgumentParser(description="HTY main configure file")
    parser.add_argument(
        "--config_name",
        type=str,
        default=f"config.yaml",
        help="config for an experiment",
    )
    args = parser.parse_args()

    cfg_base = OmegaConf.load(f"./conf/{args.config_name}")
    cfg_base.is_step4 = True
    cfg_base.meta_save_path = f"data/processed/step4_meta/{cfg_base.exp_name}"
    cfg_base.pred_hours = ["range(1_24_1)"]
    cfg_base.pred_hours_decoded = convert_pred_hours(cfg_base.pred_hours)

    roc = "rgrs"
    cfg_base.roc = roc
    cfg_base.best_criteria = cfg_base.best_criteria[roc]
    cfg_base.model_name = "lgb"

    time_now = datetime.now()
    cfg_base.str_time_ymd = datetime.strftime(time_now, "%y%m%d")
    cfg_base.meta_path = "meta"

    # =================
    for station in cfg_base.stations:
        df_record_recored = False
        cfg_base.station = station

        cfg = cfg_base.copy()

        cfg.pred_hour = cfg.pred_hours[0]  # 어차피 예측시간 1개니깐 하드코딩함
        cfg.pred_hour_decoded = cfg.pred_hours_decoded[0]

        if not os.path.exists(
            f"{cfg.meta_save_path}/df_TWHbyPredAIModel_{cfg.station}.csv"
        ):
            reproduce_using_prediction_readingLog(cfg, roc)

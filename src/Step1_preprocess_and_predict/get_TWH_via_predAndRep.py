from typing import Union

import os
import sys
import joblib
import pandas as pd
import numpy as np
import argparse

from pathlib import Path
from omegaconf import DictConfig, OmegaConf

from utils import (
    convert_pred_hours,
    get_singleColName_from_multiCol,
)

sys.path.append("/home/sdh/HTY")
from data.recorded_dates import (
    when_NM_replace_AIpred,
)
from Step2_pre_train_ml import load_obs_data, Custom_kfold_CV
from Step2_kfold_cross_validation import evaluate_kfoldCV_ML
from utils_step4 import (
    replace_yhat_with_NM,
)


def reproduce_using_prediction_readingLog(
    cfg: Union[DictConfig, OmegaConf],
    roc: str,
) -> None:
    """
    reproduce best 모델 불러오기
    TWH 정답자료 가지고 있기

    predict best모델 불러오기
    predict best 입력자료, 출력자료 가지기

    predict_best자료를 reproduce_best에 주입해서
    결과 뽑고
    TWH정답자료랑 성능계산,
    bar-graph 그리기
    """

    # =====================================
    # prediction 결과 뽑는 단계
    if not os.path.exists(cfg.meta_save_path):
        os.makedirs(cfg.meta_save_path)

    if cfg.analyze_trainSet:
        train_or_test = "trainSet"
    else:
        train_or_test = "testSet"

    cfg.is_step4_predictStep = True  # 중요한 변수임. 이걸로 데이터 쓸데없이 날라가지 않게 제어해야함.
    processed_obs_path = cfg.processed_obs_path

    pred_feature_list = ["ap", "wh", "ws", "residual"]
    if cfg.station == "Janghang":
        pred_feature_list.append("riverHeight")

    cfg.is_timeseries_forecast = True
    cfg.processed_obs_path = (
        f"{processed_obs_path}/{cfg.station}_"
        + f"{cfg.data_obs_suffix}_predict_TyphoonV2.pkl"
    )
    cfg.exp_name = cfg.step4.exp_name_predict
    if "obsNMresidual" in cfg.exp_name:
        cfg.do_diff_input = False
        pickle_fileName = f"X_predict_dict_{cfg.station}_{train_or_test}_obsNM.pkl"
    else:
        cfg.do_diff_input = True
        pickle_fileName = f"X_predict_dict_{cfg.station}_{train_or_test}.pkl"

    if not os.path.exists(f"{cfg.meta_save_path}/{pickle_fileName}"):
        X_predict_dict = {}
        for feature in pred_feature_list:
            cfg.pred_feature = feature
            cfg.pred_features = feature

            if feature == "residual":
                sites = ["allSite"]
            else:
                csvs = os.listdir(f"{cfg.data_path}/{cfg.station}/해양기상부이")
                sites = [item.split("_")[-1][:-4] for item in csvs]
                cfg.y_keyword = "buoyKMA"

            if cfg.station == "Janghang" and feature == "riverHeight":
                # 장항 riverHeight 예외처리
                csvs = os.listdir(f"{cfg.data_path}/{cfg.station}/홍수통제소")
                sites = [item.split("_")[-1][:-4] for item in csvs]
                cfg.sites = sites
            else:
                cfg.sites = sites

            for site_idx, site in enumerate(sites):
                cfg.site = site

                target_predict = (
                    f"./outputs/log_{cfg.step4.exp_name_predict}/{cfg.station}/{site}/"
                    + f"{cfg.pred_hour}/{feature}/"
                )
                target_predict += f"{cfg.models[0]}_{roc}"

                # model
                model_predict_path = list(
                    (Path(target_predict)).glob(f"**/model_{site}.h5")
                )[0]
                model_predict = joblib.load(model_predict_path)

                # scaler
                scaler_predict_path = list(
                    (Path(target_predict)).glob("**/scaler_X_cv1.h5")
                )[0]
                cfg.scaler_save_path = scaler_predict_path.parent

                # data load
                X_obs, y_obs, cv, meta = load_obs_data(cfg)
                (
                    df_debug,
                    scores_dict,
                    obs_pred_allCV,
                    best_model,
                    X_obs_one_feature_predict,
                ) = evaluate_kfoldCV_ML(
                    cfg,
                    0,
                    X_obs,
                    y_obs,
                    None,
                    None,
                    meta,
                    cv,
                    pd.DataFrame(),
                    trained_model=model_predict,
                )

                if feature == "residual":
                    X_obs_one_feature_predict_select = X_obs_one_feature_predict.filter(
                        like=feature
                    ).loc[obs_pred_allCV.index]

                elif cfg.station == "Janghang" and feature == "riverHeight":
                    X_obs_one_feature_predict_select = (
                        X_obs_one_feature_predict.filter(like=feature)
                        .filter(like=f"riverHeight{site_idx + 1}")
                        .loc[obs_pred_allCV.index]
                    )
                else:
                    X_obs_one_feature_predict_select = (
                        X_obs_one_feature_predict.filter(like=feature)
                        .filter(like=f"{cfg.y_keyword}{site_idx + 1}")
                        .loc[obs_pred_allCV.index]
                    )
                model_predict_out = obs_pred_allCV.filter(like="infer")

                oneFeat_oneSite = pd.concat(
                    [X_obs_one_feature_predict_select, model_predict_out], axis=1
                )
                X_predict_dict.update(
                    {f"{cfg.station}_{site}_{feature}": oneFeat_oneSite}
                )
                assert (
                    len(oneFeat_oneSite.columns) == 31
                ), "input or inference time has missing informations!"

        joblib.dump(X_predict_dict, f"{cfg.meta_save_path}/{pickle_fileName}")
    else:
        X_predict_dict = joblib.load(f"{cfg.meta_save_path}/{pickle_fileName}")

    #
    # ==========================================================================
    # TODO merge X_reproduce with y_predicted each feature
    # ==========================================================================
    #
    cfg.is_step4_predictStep = False  # 중요한 변수임. 이걸로 데이터 쓸데없이 날라가지 않게 제어해야함.
    cfg.is_timeseries_forecast = False
    cfg.do_diff_input = False
    cfg.exp_name = cfg.step4.exp_name_reproduce
    cfg.processed_obs_path = (
        f"{processed_obs_path}/{cfg.station}_"
        + f"{cfg.data_obs_suffix}_reproduce_TyphoonV2.pkl"
    )
    sites = ["allSite"]
    cfg.sites = sites
    cfg.site = sites[0]
    cfg.pred_feature = "residual"
    cfg.pred_hour = 0

    target_predict = (
        f"./outputs/log_{cfg.step4.exp_name_reproduce}/{cfg.station}/{cfg.site}/"
        + f"{cfg.pred_hour}/{cfg.pred_feature}/"
    )
    target_predict += f"{cfg.models[0]}_{roc}"

    # model
    model_predict_path = list((Path(target_predict)).glob(f"**/model_{cfg.site}.h5"))[0]
    model_predict = joblib.load(model_predict_path)

    # scaler
    scaler_predict_path = list((Path(target_predict)).glob("**/scaler_X_cv1.h5"))[0]
    cfg.scaler_save_path = scaler_predict_path.parent

    # 요소 인덱스가 조금씩 달라서 맞추는 작업
    itsct = None
    for key in X_predict_dict.keys():
        if itsct is None:
            itsct = X_predict_dict[key].index
        else:
            itsct = itsct.intersection(X_predict_dict[key].index)

    for key in X_predict_dict.keys():
        X_predict_dict[key] = X_predict_dict[key].loc[itsct]

    csvs = os.listdir(f"{cfg.data_path}/{cfg.station}/해양기상부이")
    sites = [item.split("_")[-1][:-4] for item in csvs]

    # =====================================
    # laod reproduce data
    Xy_reproduce = joblib.load(
        f"{processed_obs_path}/{cfg.station}_{cfg.data_obs_suffix}_reproduce_TyphoonV2.pkl"
    )

    y_reproduce_gt = Xy_reproduce["y_residual"]

    gt_TWH = Xy_reproduce["y_TWH"].reset_index().set_index("Time")
    idx_original = gt_TWH.index.copy()
    gt_TWH_lag = pd.concat(
        [
            gt_TWH.shift(periods=-pred, freq="60T").add_suffix(f"_future{pred:02d}")
            for pred in range(1, 25)
        ],
        axis=1,  # column이 늘어남
    )
    gt_TWH_lag.loc[idx_original[-1]] = np.nan
    gt_TWH_lag = gt_TWH_lag.loc[idx_original]

    X_reproduce = Xy_reproduce["x"]
    names = get_singleColName_from_multiCol(X_reproduce.columns)
    X_reproduce = X_reproduce.set_axis(names, axis=1)

    # 실제 reproduce 전처리 과정 중 하나 : 불필요한 입력 자료 제거
    column_select = []
    for col in X_reproduce.columns:
        for item in cfg.input_features:
            if item in col:
                column_select.append(col)
                break
    X_reproduce = X_reproduce[column_select]

    # X_dump에 예측자료 함께 쌓을것임
    intersect = X_reproduce.index.intersection(
        X_predict_dict[list(X_predict_dict.keys())[0]].index
    )
    X_dump = X_reproduce.copy().loc[intersect]
    lagging_features = X_dump.filter(like="lag06").columns
    for feat in lagging_features:
        if "buoyKMA" in feat:
            site_kor = sites[int(feat.split("_")[0][-1]) - 1]
            feature = feat.split("_")[0].split("-")[0]
            data = X_predict_dict[f"{cfg.station}_{site_kor}_{feature}"].loc[intersect]

            # 수치모델로 덮어쓰는 옵션이면 원하는 예측 시간대 선택해서 덮어씌우기
            if "replaceObs2NM" in cfg.exp_name_step4:
                data = replace_yhat_with_NM(cfg, data.copy(), when_NM_replace_AIpred)

            data = data.filter(like=f"future")  # future 정보 선택

            site_idx = sites.index(site_kor) + 1
            toBeAppended = pd.DataFrame(
                index=data.index,
                data=data.values.squeeze(),
                columns=[
                    f"{feature}-buoyKMA{site_idx}_future{i:02d}" for i in range(1, 25)
                ],
            )

            X_dump = pd.concat([X_dump, toBeAppended], axis=1)

        else:
            feature = feat.split("_")[0]

            if "residual" in feat:
                data = X_predict_dict[f"{cfg.station}_allSite_residual"].loc[intersect]

                # lag00에 해당하는 residual값 X_reproduce2에 추가
                data_lag00 = data.filter(like=f"lag00")  # future 정보 선택
                toBeAppended = pd.DataFrame(
                    index=data_lag00.index,
                    data=data_lag00.values.squeeze(),
                    columns=[f"{feature}_lag00"],
                )
                X_dump = pd.concat([X_dump, toBeAppended], axis=1)

                # future inferenced residual값 X_reproduce2에 추가
                data_future = data.filter(like=f"future")  # future 정보 선택
                toBeAppended = pd.DataFrame(
                    index=data_future.index,
                    data=data_future.values.squeeze(),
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

    # idx of X_dump == y_reproduce_gt == gt_TWH
    y_reproduce_gt = y_reproduce_gt.loc[X_dump.index]
    gt_TWH_lag = gt_TWH_lag.loc[X_dump.index]

    # remove nan
    mask = np.flatnonzero(~y_reproduce_gt.isna())
    y_reproduce_gt = y_reproduce_gt.iloc[mask]
    X_dump = X_dump.iloc[mask]
    gt_TWH_lag = gt_TWH_lag.iloc[mask]

    # best reproduce model불러와서 결과 확인
    target_reproduce = (
        f"./outputs/log_{cfg.step4.exp_name_reproduce}/{cfg.station}/allSite/0/"
        + f"residual/{cfg.models[0]}_{roc}"
    )
    model_reproduce_path = list((Path(target_reproduce)).glob("**/model_allSite.h5"))[0]
    model_reproduce = joblib.load(model_reproduce_path)

    df_final = pd.DataFrame(index=y_reproduce_gt.index)
    print(f"\n {cfg.station} {train_or_test} step4 final prediction score !!!!")
    for pred_idx in range(0, 24):
        X_reproduce_tmp = pd.DataFrame(index=X_dump.index, columns=X_reproduce.columns)

        columns_tmp = columns[pred_idx : pred_idx + 7]

        for col in X_reproduce_tmp.columns:
            # lag 몇인지 따라서 col_tmp에서 선택
            idx = columns_reproduce.index(col.split("_")[-1])
            col_from = f"{col.split('_')[0]}_{columns_tmp[idx]}"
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

        X_edit, y_edit, cv, meta = load_obs_data(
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
        ) = evaluate_kfoldCV_ML(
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

        df_final[f"TWH_gt{pred_idx + 1:02d}"] = gt_TWH_lag_tmp[
            gt_TWH_lag_tmp.filter(like=f"_future{pred_idx + 1:02d}").columns[0]
        ]

        assert (
            sum(df_final.sort_index().index != df_final.index) == 0
        ), "time index become distorted somewhere !!"
        # print(f"pred hour {pred_idx + 1} : {scores}")

    df_final.to_csv(
        f"{cfg.meta_save_path}/df_TWHbyPredAIModel_{cfg.station}_{train_or_test}.csv",
        encoding="euc-kr",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="HTY reproduce by using model prediction output"
    )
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

    assert (
        # "step4" in cfg_base.exp_name
        cfg_base.step4.exp_name_predict is not None
        and cfg_base.step4.exp_name_reproduce is not None
    ), "this code is only for step4: reproduce TWH with predicted features"
    cfg_base.pred_hours = ["range(1_24_1)"]
    cfg_base.pred_hours_decoded = convert_pred_hours(cfg_base.pred_hours)

    roc = "rgrs"
    cfg_base.roc = roc
    cfg_base.best_criteria = cfg_base.best_criteria[roc]
    cfg_base.model_name = "lgb"
    base_exp_name = cfg_base.exp_name
    cfg_base.exp_name_step4 = base_exp_name

    if not os.path.exists(cfg_base.save_dir):
        os.makedirs(cfg_base.save_dir)

    # =================
    for dataSet in [
        "trainSet",
        "testSet",
    ]:
        if dataSet == "trainSet":
            cfg_base.analyze_trainSet = True
        else:
            cfg_base.analyze_trainSet = False

        for station in cfg_base.stations:
            df_record_recored = False
            # for station in ["Janghang"]:
            cfg_base.station = station

            cfg = cfg_base.copy()
            # 어차피 예측시간 1개니깐 하드코딩함
            cfg.pred_hour = cfg.pred_hours[0]
            cfg.pred_hour_decoded = cfg.pred_hours_decoded[0]

            if not os.path.exists(
                f"{cfg.meta_save_path}/df_TWHbyPredAIModel_{cfg.station}_{dataSet}.csv"
            ):
                reproduce_using_prediction_readingLog(cfg, roc)

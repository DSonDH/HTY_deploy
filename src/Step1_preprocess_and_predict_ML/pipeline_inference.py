import os
import numpy as np
import pandas as pd
import joblib

from omegaconf import OmegaConf
from utils import (
    logger,
    apply_dataTransformer,
    apply_fn_each_feature_inverse,
)


def pipeline_inference_ML(cfg: OmegaConf, X_obs: pd.DataFrame, meta: dict) -> any:
    """
    kfold evaluation 방식이므로, k개 연도를 돌아가면서 평가함

    """
    # error check
    if cfg.is_timeseries_forecast:
        if cfg.station == "incheon" and len(X_obs.columns) != 84:
            logger(
                cfg.str_date_ymdh,
                "pipeline_inference: 인천 predict할때 X칼럼갯수 84개가 아님!",
            )
        elif cfg.station == "janghang" and len(X_obs.columns) != 91:
            # meta갯수 일단 따로 뺀 갯수임1
            logger(
                cfg.str_date_ymdh,
                "pipeline_inference: 장항 predict할때 X칼럼갯수 91개가 아님!",
            )
        elif cfg.station == "tongyeong" and len(X_obs.columns) != 105:
            logger(
                cfg.str_date_ymdh,
                "pipeline_inference: 통영 predict할때 X칼럼갯수 개가 아님!",
            )
    else:
        if cfg.station == "incheon" and len(X_obs.columns) != 83:
            logger(
                cfg.str_date_ymdh,
                "pipeline_inference: 인천 predict할때 X칼럼갯수 83개가 아님!",
            )
        elif cfg.station == "janghang" and len(X_obs.columns) != 90:
            # meta갯수 일단 따로 뺀 갯수임1
            logger(
                cfg.str_date_ymdh,
                "pipeline_inference: 장항 predict할때 X칼럼갯수 90개가 아님!",
            )
        elif cfg.station == "tongyeong" and len(X_obs.columns) != 104:
            logger(
                cfg.str_date_ymdh,
                "pipeline_inference: 통영 predict할때 X칼럼갯수 개가 아님!",
            )

    if X_obs.ndim != 2:
        logger(cfg.str_date_ymdh, "pipeline_inference: X_obs is not 2d data!")

    # filter X_obs
    column_select = []
    for col in X_obs.columns:
        for item in cfg.input_features:
            if item in col:
                column_select.append(col)
                break
    X_obs = X_obs[column_select]
    X_te = X_obs.values

    # aaply_transformer : scaler or distribution-transformer
    transformer_stack = []
    if cfg.do_scaling:
        transformer_path = f"./models/dataTransformer/scaler_X_{cfg.station}.h5"

        is_dataTransformer_exist = os.path.exists(transformer_path)
        if is_dataTransformer_exist:
            fn_scale = joblib.load(transformer_path)
        (
            _,
            _,
            _,
            X_te,
            _,
            _,
            _,
        ) = apply_dataTransformer(
            cfg,
            "scaling" if cfg.do_scaling else "transformer",
            X_obs,
            None,
            X_te=X_te,
            given_transformers=fn_scale if is_dataTransformer_exist else None,
        )
        transformer_stack.append(fn_scale)

    # 전 step과의 차이를 입력/출력값으로 설정
    if cfg.do_diff_input:
        assert "reproduce" not in cfg.exp_name, "Non sensical experiment setting!"
        idx = [
            i
            for i, item in enumerate(X_obs.filter(like="lag00").columns)
            if cfg.pred_feature in item
        ][0]

        base_te = np.expand_dims(X_te[:, idx], axis=1)

    # typhoon 정보 나중에 합침. 시계열 처리 편할려고 빼놨으니
    # 이 정보는 scaler적용이 안되야 하므로 scaler 작업 이후에 여기서 추가함.
    typhoon_cols = [item for item in meta.keys() if "typhoon" in item]
    for typhoon_col in typhoon_cols:
        X_te = np.append(
            X_te,
            np.expand_dims(meta[typhoon_col].values, axis=1),
            axis=1,
        )

        typhoon_info = pd.Series(
            index=X_obs.index,
            data=meta[typhoon_col].copy().values,
            name=typhoon_col,
        )  # returning-a-view-versus-a-copy warining없애려고 이짓 함...
        X_obs = pd.concat([X_obs, typhoon_info], axis=1)

    if cfg.is_timeseries_forecast:
        model = joblib.load(
            f"./models/twh/predict_{cfg.station}_{cfg.site}_{cfg.pred_feature}.h5"
        )
    else:
        model = joblib.load(
            f"./models/twh/reproduce_{cfg.station}_{cfg.site}_{cfg.pred_feature}.h5"
        )

    infer_test = model.predict(X_te)

    if cfg.do_diff_input:
        infer_test_dummy = infer_test
        infer_test_cumsum = np.cumsum(infer_test_dummy, axis=1)
        infer_test = infer_test_cumsum + base_te
    cfg.is_timeseries_forecast
    for _ in range(len(transformer_stack)):
        # y 가 single feature이고, X안에 있는 특징이라는 가정.
        # FIXME y_obs라는 dataFrame을 가지고 있어서 망정이지,
        # 원래는 y_te를 inverse_scaling해서 써야함.
        # 그리고, 현재 y_te는 스케일링된 상태임. 다시 돌려놔야함
        infer_test = apply_fn_each_feature_inverse(
            cfg, transformer_stack.pop(-1), infer_test
        )

    if "predict" in cfg.exp_name and (
        "obsNMresidual" in cfg.exp_name and cfg.pred_feature in ["ap", "ws", "wh"]
    ):
        nm_data_future = meta["nm_data_future"]
        infer_test = infer_test + nm_data_future.values
        obs = obs + nm_data_future.values

    return infer_test, X_obs

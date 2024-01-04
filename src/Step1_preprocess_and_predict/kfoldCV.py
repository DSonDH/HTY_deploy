from typing import Union
import os
import numpy as np
import pandas as pd
import joblib
import optuna

from omegaconf import OmegaConf
from lightgbm import log_evaluation

from utils import (
    edit_params_to_optuna_style,
    apply_dataTransformer,
    apply_fn_each_feature_inverse,
    is_df_column_sorted_in_timeOrder,
)


def evaluate_kfoldCV_ML(
    cfg: OmegaConf,
    X_obs: pd.DataFrame,
    meta: dict,
    model: object = None,
) -> any:
    """
    kfold evaluation 방식이므로, k개 연도를 돌아가면서 평가함
    """
    if X_obs is not None:
        assert X_obs.dtypes.value_counts().size > 0, "No any feature is remained !"

    # add month onehot
    df_month_onehot = pd.DataFrame(
        data=pd.get_dummies(X_obs.index.month),
        index=X_obs.index,
    )
    df_month_onehot = df_month_onehot.rename(
        columns={item: f"month{item}" for item in df_month_onehot.columns}
    )

    X_obs = pd.concat([X_obs, df_month_onehot], axis=1)

    # lagging 순서가 중요한 특히 iter, chain 모드에서는
    # lagging끝이 맨 왼쪽, lagging00이 맨 오른쪽에 있어야함.
    for in_feat in cfg.input_features:
        # 특징별로 시간순서 정렬이 다르다면, 그 특징만 재정렬해서 합치면 되는데
        # 귀찮아서 일단 전처리 코드 탓으로 돌림. 일단 내 코드에서는 문제 안생김
        X_obs_tmp = X_obs.filter(like=in_feat)
        if cfg.merging_each_site_fashion == "column":
            assert cfg.head_mechanism not in [
                "iterative",
                "chain",
            ], "this experiment only supports 'once' head mechanism"

    # filter X_obs
    column_select = []
    for col in X_obs.columns:
        for item in cfg.input_features:
            if item in col:
                column_select.append(col)
                break
    X_obs = X_obs[column_select]

    X_te = X_obs.values

    assert X_tr.ndim == 2, "only 2d obs data is considered for ml"

    # aaply_transformer : scaler or distribution-transformer
    transformer_stack = []
    if cfg.do_scaling or cfg.do_distribution_convert:
        if cfg.do_scaling:
            transformer_path = f"{cfg.scaler_save_path}/scaler_X_{cfg.station}.h5"
        elif cfg.do_distribution_convert:
            transformer_path = (
                f"{cfg.scaler_save_path}/distTransformer_X_{cfg.station}.h5"
            )

        is_dataTransformer_exist = os.path.exists(transformer_path)
        if is_dataTransformer_exist:
            fn_scale = joblib.load(transformer_path)
        (
            fn_scale,
            X_tr,
            X_val,
            X_te,
            y_tr,
            y_val,
            y_te,
        ) = apply_dataTransformer(
            cfg,
            "scaling" if cfg.do_scaling else "transformer",
            X_obs,
            y_obs,  # FIXME: y_obs없이 돌아가도록 해야함...
            X_tr,
            X_val,
            X_te,
            y_tr,
            y_val,
            y_te,
            given_transformers=fn_scale if is_dataTransformer_exist else None,
        )
        transformer_stack.append(fn_scale)

        if not is_dataTransformer_exist:
            joblib.dump(fn_scale, transformer_path)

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

    # TODO utils 함수로 치우기
    infer_test = model.predict(X_te)

    # test result sanity check
    try:
        assert ~np.isnan(y_te).any(), "nan wasn't removed !"
    except:
        assert ~pd.isnull(y_te).any(), "nan wasn't removed !"

    if cfg.do_diff_input:
        infer_test_dummy = infer_test
        infer_test_cumsum = np.cumsum(infer_test_dummy, axis=1)
        infer_test = infer_test_cumsum + base_te

    for _ in range(len(transformer_stack)):
        # y 가 single feature이고, X안에 있는 특징이라는 가정.
        # FIXME y_obs라는 dataFrame을 가지고 있어서 망정이지,
        # 원래는 y_te를 inverse_scaling해서 써야함.
        # 그리고, 현재 y_te는 스케일링된 상태임. 다시 돌려놔야함
        infer_test = apply_fn_each_feature_inverse(
            cfg, transformer_stack.pop(-1), infer_test, y_obs.columns
        )

    if "predict" in cfg.exp_name and (
        "obsNMresidual" in cfg.exp_name and cfg.pred_feature in ["ap", "ws", "wh"]
    ):
        nm_data_future = meta["nm_data_future"]
        infer_test = infer_test + nm_data_future.values
        obs = obs + nm_data_future.values

    return infer_test

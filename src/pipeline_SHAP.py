import os
import numpy as np
import pandas as pd
import joblib

from typing import Union
from omegaconf import OmegaConf
from utils import (
    logger,
    apply_dataTransformer,
    apply_fn_each_feature_inverse,
)


def pipeline_preprocess(cfg: OmegaConf, X: pd.DataFrame) -> Union[pd.DataFrame, dict]:
    """
    X에서 특징 하나하나 빼내서 전처리 하기
    X에서 메타 빼내기
    """
    meta = {}  # accessory informations for miscellaneous processing.

    # datetime, is_typhoon
    for item in cfg.meta_types:
        # if not "reproduce" in cfg.exp_name:
        #     meta[item] = X_tmp[item]
        # else:
        if "typhoon" in item:
            for item_tmp in X.filter(like=item).columns:
                meta[item_tmp] = X[item_tmp]
        elif not cfg.is_step4:
            meta[item] = X[item]

    X = X.drop(columns=list(meta.keys()))

    # TODO: 수치모델 자료가 있고, X에 결측값이 있으면 수치모델로 덮어쓰는 로직.
    # 일단은 수치모델 db예시가 없으므로 나중에 하기
    if X is not None and X.dtypes.value_counts().size <= 0:
        logger(
            cfg,
            "utils_deploy.py->pipeline_process_deploy: No features are remained!\n",
        )

    # filter X_obs
    column_select = []
    for col in X.columns:
        for item in cfg.input_features:
            if item in col:
                column_select.append(col)
                break
    X = X[column_select]

    # 연구에 사용한 전처리 방법들 적용할거 적용

    # 기압을 이전시간이랑 비교해서 튀는거 제거해야함
    # for feat in X.filter(like="ap").columns:
    #     X.loc[X[feat].diff().abs() >= 20, feat] = np.nan

    # 풍속 0값 제거...를 연구할때는 nan으로 했는데
    # 현업에서는 다시 0으로 채우면, 그냥 냅두는거랑 똑같음
    # for feat in X.filter(like="ws").columns:
    #     X.loc[X[feat] == 0, feat] = np.nan

    # wh 0값 도 마찬가지
    # for feat in X.filter(like="wh").columns:
    #     X.loc[X[feat] == 0, feat] = np.nan

    # ws 6시간 평균처리: 현업화에서는 이미 처리된걸 받기로 약속함

    # tide residual outlier check
    # 이것도 엄밀하게는 이전 시간 자료를 가지고 있어야 edge case 깔끔하게 비교가능함
    residual = X.filter(like="residual")
    residual_col_idx = [i for i, name in enumerate(X.columns) if "residual" in name]
    mask = []
    for i, val in enumerate(residual.diff(axis=1).values[0]):
        if val == np.nan:
            continue

        if np.abs(val) > 1:
            mask.append(residual_col_idx[i])
    for mask_idx in mask:
        X[X.columns[mask_idx]] = 0.0

    # 전처리 끝 !
    return X, meta

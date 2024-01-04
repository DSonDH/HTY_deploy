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

def replace_kma_outlier(X: pd.DataFrame, feature: str) -> pd.DataFrame:
    feat_site1 = X.filter(like=f"{feature}-buoyKMA1")
    feat_site2 = X.filter(like=f"{feature}-buoyKMA2")

    if feature == "ap":
        feat_mask_site1 = feat_site1.diff(axis=1) >= 20
        feat_mask_site2 = feat_site2.diff(axis=1) >= 20
    elif feature == "ws":
        feat_mask_site1 = feat_site1 == 0
        feat_mask_site2 = feat_site2 == 0
    elif feature == "wh":
        feat_mask_site1 = feat_site1 == 0
        feat_mask_site2 = feat_site2 == 0
    
    for i, bool in enumerate(feat_mask_site1.values[0]):
        if bool and i > 0:
            feat_site1[i] = feat_site1[i - 1]

    for i, bool in enumerate(feat_mask_site2.values[0]):
        if bool and i > 0:
            feat_site2[i] = feat_site2[i - 1]

    X[feat_site1.columns] = feat_site1
    X[feat_site2.columns] = feat_site2

    return X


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

    # TODO 수치모델 자료가 있고, X에 결측값이 있으면 수치모델로 덮어쓰는 로직.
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

    # 기압 튀는거 제거할순 없고 (현업화니까) 이전 값으러 덮어쓰기
    X = replace_kma_outlier(X, "ap")
    X = replace_kma_outlier(X, "ws")
    X = replace_kma_outlier(X, "wh")

    # replace residual if residual diff > 1
    feat_res = X.filter(like=f"residual")
    feat_mask_res = feat_res.diff(axis=1) > 1
    for i, bool in enumerate(feat_mask_res.values[0]):
        if bool and i > 0:
            feat_res[i] = feat_res[i - 1]
    X[feat_res.columns] = feat_res

    # ws 6시간 평균처리: 현업화에서는 이미 처리된걸 받기로 약속했으니 여기서 할거 없음
    
    return X, meta
